"""Integration tests use isolated SQLite files and a simulated transport."""
import json
from pathlib import Path
from queue import SimpleQueue
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import io
import archive
import observer
import simulate
import society
import verify


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        filename = patch.object(archive, "DB", Path(temp.name)/'test.db')
        filename.start()
        self.addCleanup(filename.stop)
        self.db = archive.connect()
        self.addCleanup(self.db.close)
        archive.initialize(self.db, society.genesis)
        self.w = archive.latest(self.db)
        self.people = archive.residents(self.db, 0)

    def test_readonly(self):
        db = archive.connect(True)
        self.addCleanup(db.close)
        with self.assertRaises(sqlite3.OperationalError):
            db.execute("DELETE FROM frames")
        data = observer.query(db, '/api/world', {})
        self.assertEqual(len(data['people']), 100)
        self.assertEqual(data['progress'], 0)
        with self.assertRaises(ValueError):
            observer.query(db,'/api/person',{'pid':['not an id']})

    def test_stream(self):
        p = self.people[0]
        req = simulate.prepare(self.w,self.people,p,archive.recall(self.db,1,1),0)
        d = dict(action="rest", reason="Sleep", speech="", belief="", motivation="")
        encoded = json.dumps(d)
        chunks = [dict(content=part,stop=False) for part in (encoded[:5],encoded[5:])]
        chunks.append(dict(content="",stop=True,stop_type="eos",tokens_evaluated=77,
                           tokens_predicted=5,model="test",timings={}))
        data = ''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)
        with patch('urllib.request.urlopen',return_value=io.BytesIO(data.encode())):
            q = SimpleQueue()
            result, decision, error = simulate.infer(req, 123, q)
        self.assertIsNone(error)
        self.assertEqual((123,encoded[:5]), q.get_nowait())
        self.assertEqual(len(result['chunks']),3)
        self.assertEqual(d,decision)
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'')):
            result, decision, error = simulate.infer(req, 124, q)
        self.assertIsNone(decision)
        self.assertTrue(error)

    def test_ollama_ndjson_stream(self):
        p = self.people[0]
        req = simulate.prepare(self.w, self.people, p, archive.recall(self.db, 1, 1), 0)
        self.assertIn("messages", req["body"])
        self.assertIn("format", req["body"])
        self.assertNotIn("prompt", req["body"])
        self.assertNotIn("json_schema", req["body"])
        d = dict(action="rest", reason="Descansar", speech="", belief="", motivation="")
        encoded = json.dumps(d)
        chunks = [
            dict(message=dict(role="assistant", content=encoded[:5]), done=False),
            dict(message=dict(role="assistant", content=encoded[5:]), done=False),
            dict(message=dict(role="assistant", content=""), done=True, done_reason="stop",
                 model="test", prompt_eval_count=77, eval_count=5, total_duration=1, eval_duration=1),
        ]
        data = "".join(json.dumps(c) + "\n" for c in chunks)
        with patch("urllib.request.urlopen", return_value=io.BytesIO(data.encode())) as urlopen:
            q = SimpleQueue()
            result, decision, error = simulate.infer(req, 123, q)
        self.assertIsNone(error)
        self.assertEqual(d, decision)
        self.assertEqual(q.get_nowait(), (123, encoded[:5]))
        self.assertEqual(q.get_nowait(), (123, encoded[5:]))
        self.assertEqual(len(result["chunks"]), 3)
        self.assertEqual(result["usage"], {"prompt_tokens": 77, "completion_tokens": 5})
        self.assertEqual(result["model"], "test")
        self.assertEqual(result["choices"][0]["finish_reason"], "stop")
        body = json.loads(urlopen.call_args.args[0].data)
        self.assertIn("messages", body)
        self.assertIn("format", body)
        self.assertNotIn("prompt", body)
        self.assertNotIn("json_schema", body)

    def test_interruption_and_replay(self):
        db=self.db
        act=dict(action="rest",reason="Sleep",speech="",belief="",motivation="")
        response=dict(choices=[dict(message=dict(content=json.dumps(act)))])
        with db:
            db.execute("INSERT INTO attempts(tick,pid,status,request) VALUES(1,1,'running',?)",(archive.pack({'memories':[]}),))
            simulate.broadcast(db,1,{1:{'id':1,'text':'pending'}},{})
            for i in range(2,101):
                db.execute("""INSERT INTO attempts(tick,pid,status,request,response,decision)
                        VALUES(1,?,'accepted',?,?,?)""",(i,archive.pack({'memories':[]}),
                        archive.pack(response),archive.pack(act)))
        archive.initialize(db,society.genesis)
        row=db.execute('SELECT * FROM attempts WHERE id=1').fetchone()
        self.assertEqual(row['status'],'interrupted')
        self.assertEqual(archive.unpack(row['response'])['partial'],'pending')
        with simulate.futures.ThreadPoolExecutor(1) as pool:
            with patch('simulate.infer', return_value=(response,act,None)) as model:
                self.assertTrue(simulate.turn(db,pool))
                self.assertEqual(model.call_count,1)
        verify.verify(db)
        self.assertNotIn('employment', archive.latest(db))
        t=observer.query(db,'/api/turn',{'pid':['1'],'tick':['1']})
        self.assertEqual([a['status'] for a in t['attempts']],['interrupted','accepted'])
        self.assertEqual(t['before']['person']['id'],1)
        self.assertEqual(t['after']['person']['energy'],min(100,self.people[0]['energy']+42))
        self.assertIn('rank', t['ledger'])
        self.assertEqual(len(observer.query(db,'/api/log',{})['rows']),40)
        for i in range(1,101):
            records=observer.query(db,'/api/person',{'pid':[str(i)]})
            self.assertEqual([r['pid'] for r in records['rows']], [i,i])
            self.assertEqual(archive.recall(db,2,i)[0]['tick'],1)

    def test_production_feedback_reaches_the_model_and_replays(self):
        def stream(act):
            packet = dict(content=json.dumps(act), stop=True, stop_type="eos",
                          tokens_evaluated=77, tokens_predicted=5, model="test", timings={})
            return io.BytesIO(('data: '+json.dumps(packet)+'\n\n').encode())

        db = self.db
        rest = dict(action="rest", reason="Sleep", speech="", belief="", motivation="")
        produce = dict(rest, action="tend", reason="Want work", fallback="vote")
        with simulate.futures.ThreadPoolExecutor(2) as pool:
            for action in (rest, produce):
                with patch("urllib.request.urlopen", side_effect=[stream(action) for _ in self.people]):
                    self.assertTrue(simulate.turn(db, pool))
                self.assertIn("employment", archive.latest(db))
        verify.verify(db)
        w, people = archive.latest(db), archive.residents(db, 2)
        self.assertEqual(w["employment"]["Alderfall"]["jobs"], 99)
        pid = int(next(iter(w["ballots"])))
        detail = observer.query(db, '/api/turn', dict(tick=['2'], pid=[str(pid)]))
        self.assertTrue(detail["ledger"]["fallback_used"])
        memory = archive.recall(db, 3, pid)
        self.assertIn("empleos", memory[0]["memory"])
        self.assertIn("Votó", memory[0]["memory"])
        p = people[pid-1]
        req = simulate.prepare(w, people, p, memory, 0)
        prompt = req["body"]["messages"][-1]["content"]
        self.assertIn("100 solicitudes", prompt)
        self.assertIn("99", prompt)
        self.assertIn(memory[0]["memory"], prompt)
        opts = req["body"]["format"]["properties"]["fallback"]["enum"]
        self.assertIn("", opts)
        self.assertIn("rest", opts)
        self.assertNotIn("tend", opts)
        self.assertNotIn("vote", opts)
        with patch("urllib.request.urlopen", return_value=stream(produce)):
            _, choice, error = simulate.infer(req, 1, SimpleQueue())
        self.assertIsNone(choice)
        self.assertTrue(error)
        p["energy"] = 0
        exhausted = simulate.prepare(w, people, p, memory, 0)
        self.assertIn("100 solicitudes", exhausted["body"]["messages"][-1]["content"])
        self.assertNotIn("fallback", exhausted["body"]["format"]["properties"])

        with simulate.futures.ThreadPoolExecutor(2) as pool:
            study = dict(produce, fallback="study")
            with patch("urllib.request.urlopen", side_effect=[stream(study) for _ in self.people]):
                self.assertTrue(simulate.turn(db, pool))
        history = [row for key in ("canals", "bronze", "script")
                   for row in observer.query(db, "/api/invention", {"key": [key]})["rows"]]
        self.assertEqual(len(history), 99)
        self.assertTrue(all(r["action"] == "study" for r in history))
        verify.verify(db, start=3)

    def test_lone_surrogate_handling(self):
        packed = archive.pack({"text": "hola \ud83c mundo"})
        self.assertEqual(archive.unpack(packed)["text"], "hola \ufffd mundo")
        p = self.people[0]
        req = simulate.prepare(self.w, self.people, p, archive.recall(self.db, 1, 1), 0)
        bad = '{"action":"rest","reason":"Descansar \\ud83c","speech":"","belief":"","motivation":""}'
        packet = dict(message=dict(role="assistant", content=bad), done=True, done_reason="stop",
                      prompt_eval_count=10, eval_count=5, model="test")
        with patch('urllib.request.urlopen', return_value=io.BytesIO((json.dumps(packet) + '\n').encode())):
            raw, decision, error = simulate.infer(req, 125, SimpleQueue())
        self.assertIsNone(decision)
        self.assertIn("surrogate", error)
        self.assertTrue(archive.pack(raw))


if __name__=='__main__':
    unittest.main()
