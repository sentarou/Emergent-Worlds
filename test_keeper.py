"""Exercise both browser surfaces and the write boundary using a disposable world."""
from contextlib import closing
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import archive
import gifts
import keeper
import observer
import simulate
import society
import verify


class KeeperTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(archive,'DB',Path(temp.name).resolve()/'alder.sqlite3'))
        self.db = self.enterContext(closing(archive.connect()))
        archive.initialize(self.db,society.genesis)
        self.key = secrets.token_urlsafe(32)
        self.owner = self.start(keeper.server(0, self.key))
        self.public = self.start(observer.ThreadingHTTPServer(('127.0.0.1',0),observer.Handler))
        self.gift = dict(request_id='grant-id-private',resource='food',amount=50,pid=None)

    def start(self,http):
        self.enterContext(http)
        Thread(target=http.serve_forever,kwargs={'poll_interval':.05},daemon=True).start()
        self.addCleanup(http.shutdown)
        return 'http://127.0.0.1:'+str(http.server_port)

    def request(self, url, body=None, auth=True, **headers):
        if auth:
            headers['Authorization']='Bearer '+self.key
        data = json.dumps(body).encode() if body is not None else None
        if data:
            headers.setdefault('Content-Type','application/json')
        try:
            with urlopen(Request(url,data,headers),timeout=5) as reply:
                return reply.status, reply.read().decode()
        except HTTPError as exc:
            exc.close()
            return exc.code, ''

    def test_private_surface_and_readonly_observer(self):
        path=self.owner+'/api/gifts'
        for url,body,key,headers,code in [
            (self.public+'/keeper.html',None,True,{},404),
            (self.public+'/api/gifts',self.gift,True,{},501),
            (self.owner+'/api/status',None,False,{},401),
            (path,self.gift,False,{},401),
            (path,self.gift,False,{'Authorization':'Bearer incorrect'},401),
            (path,self.gift,True,{'Origin':self.public},403),
            (path,self.gift,True,{'Host':'other.invalid:8000'},403),
            (path,self.gift,True,{'Content-Type':'text/plain'},415),
            (path,dict(self.gift,amount=-100),True,{},400),
            (path,dict(self.gift,resource="wood",pid=3),True,{},400),
            (path,dict(self.gift,token='unexpected'),True,{},400),
        ]:
            with self.subTest(url=url, code=code):
                self.assertEqual(self.request(url,body,key,**headers)[0],code)
        self.assertEqual(gifts.history(self.db),[])
        for url in [self.public+'/',self.owner+'/',self.public+'/api/world',self.owner+'/api/status']:
            code,text = self.request(url)
            self.assertEqual(code,200)
            self.assertNotIn(self.key,text)
        self.assertEqual(len(json.loads(self.request(self.owner+'/api/status')[1])['people']),100)

    def test_gifts_replay_prompt_and_provenance(self):
        path=self.owner+'/api/gifts'
        pending=self.request(path,self.gift,Origin=self.owner)
        self.assertEqual(pending[0],200)
        self.assertEqual(self.request(path,self.gift),pending)
        self.assertEqual(self.request(path,dict(self.gift,amount=20))[0],400)
        self.assertEqual(self.request(path,dict(self.gift,request_id='b',amount=7,pid=3))[0],200)
        listed=self.request(self.public+'/api/gifts',auth=False)[1]
        self.assertNotIn('grant-id-private',listed)
        self.assertEqual(len(json.loads(listed)['rows']),2)
        self.assertEqual(archive.latest(self.db)['tick'],0)
        act=dict(action="rest",reason="Sleep",speech="",belief="",motivation="")
        answer=dict(choices=[dict(message=dict(content=json.dumps(act)))])
        with simulate.futures.ThreadPoolExecutor(2) as pool, patch('simulate.infer',return_value=(answer,act,None)):
            self.assertTrue(simulate.turn(self.db,pool))
            public=observer.query(self.db,'/api/turn',dict(pid=['1'],tick=['1']))
            private=observer.query(self.db,'/api/turn',dict(pid=['3'],tick=['1']))
            self.assertEqual(len(public['gifts']),1)
            self.assertEqual(len(private['gifts']),2)
            self.assertIn('Los regalos del propietario',private['after']['memory'])
            self.assertEqual(public['gifts'][0]['applied'],50)
            self.assertEqual(private['after']['person']['food'],7)
            self.assertTrue(simulate.turn(self.db,pool))
        ask=observer.query(self.db,'/api/turn',dict(pid=['3'],tick=['2']))['attempts'][0]['request']
        prompt=ask['body']['messages'][-1]['content']
        self.assertIn("50 comida",prompt)
        self.assertIn("Los regalos del propietario",prompt)
        self.assertEqual(gifts.at_turn(self.db,2),[])
        verify.verify(self.db)
        self.assertEqual(json.loads(self.request(path,self.gift)[1])['gift']['status'],'applied')
        self.assertEqual(len(gifts.history(self.db)),2)
