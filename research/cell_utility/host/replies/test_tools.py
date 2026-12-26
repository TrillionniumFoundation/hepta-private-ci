from contextlib import closing
from math import log2
from pathlib import Path
from secrets import token_hex,token_bytes
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace as O
from unittest import TestCase,mock

from host import Controller,LEARN,SHADOW
from host.adapter.demo import fixture,Endpoint,Exporter
from host.adapter.live import VisibleRun
from . import Answers,LEARN_ANSWER,SCORE_ANSWER
from .tools import answer_source,finish


class Secret:
    def __getattribute__(self,key):
        raise AssertionError("nonterminal content accessed")


class Joined(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory()))/'test.sqlite'
        self.open(True)
        self.source,self.group = token_hex(32),token_hex(32)
        self.key = answer_source(self.source)
        self.fit = self.e.grant(self.source,LEARN,approved=True,until=60)
        self.read = self.e.grant(self.source,SHADOW,approved=True,until=60)
        self.tick = 0
        self.memory = Answers(clock=lambda:self.tick)
        self.write = self.memory.grant(self.key,LEARN_ANSWER,approved=True,ttl_seconds=60)
        self.score = self.memory.grant(self.key,SCORE_ANSWER,approved=True,ttl_seconds=60)
        self.version = self.enterContext(mock.patch('host.replies.tools.version',return_value="0.28.0"))
        self.canary = 'fixture_opaque_487652794'
        self.loads = 0

    def open(self,new):
        self.h = self.enterContext(closing(Controller(self.path,'airline',create=new,clock=lambda:10)))
        self.e = Endpoint(self.h,{'check':'get_flight_status'})

    def make(self,shadow=False,secret=False):
        grants = dict(shadow=self.read) if shadow else dict(learn=self.fit)
        c = self.e.start(self.source,self.group,0,**grants)
        a = object()
        obs = VisibleRun(Exporter(c,a))
        user = fixture(a,'tool_called','x','check')
        result = fixture(a,'tool_output','x')
        msg = fixture(a,'message_output_created')
        msg.item.raw_item.id = 'local_id'
        msg.item.raw_item.content = Secret() if secret else [O(type='output_text',text=self.canary,annotations=[])]
        user.item.raw_item.arguments = Secret()
        result.item.raw_item['output'] = Secret()
        events = [user,result,msg]
        obs.begin(accepted=True)
        for e in events:
            obs.push(lambda:e,accepted=True)
        run = O(last_agent=a,new_items=[e.item for e in events],
                raw_responses=[O(output=[e.item.raw_item]) for e in [user,msg]],
                final_output=self.canary,is_complete=True,interruptions=[])
        return obs,run

    def display(self):
        self.loads += 1
        return self.canary

    def commit(self,obs,r,**kw):
        base = dict(structure_approved=True,answer_approved=True,learn=self.write,
                    success=True,displayed=self.display)
        return finish(obs,lambda:r,self.memory,**(base|kw))

    def test_success(self):
        r = self.commit(*self.make(),score=self.score)
        self.assertEqual((r.structure,r.answer,self.loads),('learned','learned',1))
        self.assertAlmostEqual(r.receipt.bits_per_symbol,log2(257))
        self.assertNotIn(self.canary,str(r))
        self.assertEqual(self.memory._tables[self.key][0][511],len(self.canary)+1)
        self.assertTrue(self.h._store._read()[2].any())
        self.assertEqual(self.commit(*self.make(secret=True)).structure,'duplicate')
        self.assertEqual(self.loads,1)
        self.h.close()
        for file in self.path.parent.iterdir():
            self.assertNotIn(self.canary.encode(),file.read_bytes())
        self.open(False)
        self.memory = Answers()
        self.write = self.memory.grant(self.key,LEARN_ANSWER,approved=True,ttl_seconds=60)
        r = self.commit(*self.make(secret=True))
        self.assertEqual((r.structure,r.answer,self.loads),('duplicate','skipped',1))
        self.assertFalse(self.memory._tables)

    def test_shadow_and_failure(self):
        r = self.commit(*self.make(shadow=True,secret=True))
        self.assertEqual((r.structure,r.answer),('observed','skipped'))
        r = self.commit(*self.make(secret=True),success=False)
        self.assertEqual((r.structure,r.answer),('failed','skipped'))
        self.assertFalse(self.h._store._read()[2].any())
        self.assertFalse(self.memory._tables)
        self.assertEqual(self.loads,0)

    def test_term_mismatch(self):
        obs,r = self.make()
        r.new_items[-1].raw_item.id = 'changed'
        with self.assertRaises(ValueError):
            self.commit(obs,r)
        self.assertFalse(self.h._store._read()[2].any())
        self.assertEqual(self.loads,0)

    def test_grants(self):
        other = self.memory.grant(token_bytes(32),LEARN_ANSWER,approved=True,ttl_seconds=60)
        for kw in (dict(answer_approved=False),dict(learn=self.fit),dict(learn=None),
                   dict(learn=other),dict(learn=self.score)):
            self.group = token_hex(32)
            r = self.commit(*self.make(secret=True),**kw)
            self.assertEqual(r.structure,'learned')
            self.assertIn(r.answer,('withheld','skipped'))
        self.assertEqual(self.loads,0)
        self.assertFalse(self.memory._tables)

    def test_nonterminal_cleanup(self):
        obs,r = self.make()
        with self.assertRaises(ValueError):
            self.commit(obs,r,structure_approved=False)
        self.assertEqual(self.loads,0)
        self.assertFalse(self.h._store._read()[2].any())

    def test_private_failures(self):
        def fault():
            raise RuntimeError(self.canary)
        def expire():
            self.tick = 60*10**9
            return self.canary
        for cb,outcome in ((lambda:'different','withheld'),(fault,'unknown'),(expire,'withheld')):
            self.group = token_hex(32)
            receipt = self.commit(*self.make(),displayed=cb)
            self.assertNotIn(self.canary,str(receipt))
            self.assertEqual((receipt.structure,receipt.answer),('learned',outcome))
        self.assertFalse(self.memory._tables)

    def test_withdraw(self):
        self.commit(*self.make())
        self.assertEqual(self.memory.withdraw(self.key),2)
        self.assertTrue(self.h._store._read()[2].any())
        self.assertFalse(self.memory._tables)
        self.assertEqual(self.h.withdraw(self.source),2)
        self.assertFalse(self.h._store._read()[2].any())

    def test_score_alone_and_stop(self):
        r = self.commit(*self.make(),learn=None,score=self.score)
        self.assertEqual(r.answer,'observed')
        self.assertFalse(self.memory._tables)
        self.group = token_hex(32)
        c = Event()
        c.set()
        r = self.commit(*self.make(secret=True),cancelled=c)
        self.assertEqual((r.structure,r.answer,self.loads),('learned','withheld',1))

    def test_version_mismatch(self):
        self.version.return_value = 'another'
        self.assertEqual(self.commit(*self.make(secret=True)).answer,'withheld')
        self.assertEqual(self.loads,0)
