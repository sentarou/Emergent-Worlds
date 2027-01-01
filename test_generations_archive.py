"""The archive must follow IDs across changes of generation and population."""
from contextlib import redirect_stdout
from io import StringIO
import json
import sqlite3
import unittest
from unittest.mock import patch

import archive
import gifts
import observer
import simulate
import society
import verify


def founders():
    w, people = society.genesis()
    elder, adult = people[1], people[7]
    elder.update(age=101, relationships={})
    adult.update(id=114, age=30, place=elder["place"], relationships={})
    return w, [elder, adult]


class GenerationsArchiveTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        archive.initialize(self.db, founders)

    def advance(self):
        tick = archive.latest(self.db)["tick"] + 1
        action = {2: "talk", 3: "raise"}.get(tick, "rest")
        decision = dict(action=action, reason="Fixture.", speech="", belief="", motivation="")
        response = {"choices": [{"message": {"content": json.dumps(decision)}}]}
        with (simulate.futures.ThreadPoolExecutor(1) as pool, redirect_stdout(StringIO()),
              patch.object(simulate, "infer", return_value=(response, decision, None))):
            self.assertTrue(simulate.turn(self.db, pool))

    def replay(self):
        with redirect_stdout(StringIO()):
            verify.verify(self.db)

    def test_archive_observer_and_replay_across_generations(self):
        db = self.db
        self.assertEqual(observer.overview(db)["deceased"], [])
        with db:
            gifts.enqueue(db, "gods.emergency.food.fixture.test", "food", 30)
        self.advance()
        self.assertIn("30", archive.latest(db)["life"]["aid"])
        self.advance()
        self.assertEqual([p["id"] for p in archive.residents(db, 2)], [114])
        self.assertEqual([p["id"] for p in archive.residents(db, 2, include_dead=True)], [2, 114])
        self.assertEqual([p["id"] for p in observer.overview(db)["people"]], [114])
        self.advance()
        self.advance()
        self.replay()

        data = observer.query(db, "/api/world", {})
        self.assertEqual([p["id"] for p in data["people"]], [114, 115])
        self.assertEqual([p["id"] for p in data["deceased"]], [2])
        self.assertEqual(data["deceased"][0]["cause"], "old age")
        self.assertEqual(data["deceased"][0]["died"], 2)
        birth = observer.query(db, "/api/turn", {"pid": ["115"], "tick": ["3"]})
        self.assertIsNone(birth["before"])
        self.assertEqual(birth["after"]["action"], "birth")
        self.assertIn("nació", birth["after"]["memory"])
        self.assertEqual(birth["after"]["person"]["parent"], 114)
        self.assertEqual(birth["attempts"], [])
        self.assertIsNone(birth["ledger"])
        self.assertEqual(birth["recalled"], [4])
        final = observer.query(db, "/api/turn", {"pid": ["2"], "tick": ["2"]})
        self.assertIn(114, [link["target"] for link in final["after"]["links"]])
        self.assertEqual(final["after"]["person"]["died"], 2)
        self.assertIsNotNone(final["ledger"])
        self.assertIsNone(observer.query(db, "/api/turn", {"pid": ["2"], "tick": ["3"]}))
        history = observer.query(db, "/api/person", {"pid": ["115"]})
        self.assertEqual([r["tick"] for r in history["rows"]], [4, 3])
        calls = observer.query(db, "/api/log", {"pid": ["115"]})
        self.assertEqual([r["tick"] for r in calls["rows"]], [4])

    def test_replay_rejects_tampered_outcomes_and_missing_calls(self):
        for _ in range(4):
            self.advance()
        self.replay()
        for sql, value in [
            ("UPDATE frames SET state=? WHERE tick=2 AND pid=2", archive.pack({"id": 2})),
            ("UPDATE frames SET memory=? WHERE tick=3 AND pid=115", "Changed"),
            ("UPDATE frames SET effect=? WHERE tick=2 AND pid=2", "Changed"),
            ("UPDATE frames SET links=? WHERE tick=2 AND pid=114", archive.pack([])),
            ("UPDATE frames SET action=? WHERE tick=3 AND pid=115", "rest"),
            ("UPDATE worlds SET events=? WHERE tick=3", "[]"),
            ("DELETE FROM attempts WHERE tick=4 AND pid=?", 115),
            ("DELETE FROM ledger WHERE tick=?", 2),
        ]:
            with self.subTest(sql=sql), self.assertRaises(ValueError), self.db:
                self.db.execute(sql, (value,))
                self.replay()

    def test_recall_uses_age_of_the_personal_archive(self):
        db = self.db
        pid = 304
        self.assertEqual(archive.recall(db, 500, pid), [])
        for tick in range(500, 570):
            db.execute("""INSERT INTO frames(tick,pid,action,memory,links) VALUES(?,?,?,?,?)""",
                       (tick, pid, "birth" if tick == 500 else "rest", str(tick), archive.pack([])))
            memories = archive.recall(db, tick + 1, pid)
            times = [m["tick"] for m in memories]
            self.assertEqual(times[0], tick)
            self.assertGreaterEqual(min(times), 500)
            self.assertEqual(len(set(times)), len(times))
            if tick >= 548:
                self.assertEqual(len(times), 5)
                self.assertLessEqual(times[-1], tick - 48)


if __name__ == "__main__":
    unittest.main()
