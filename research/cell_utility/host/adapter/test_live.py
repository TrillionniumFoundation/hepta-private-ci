from contextlib import closing
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
from unittest import TestCase

from host import Controller,LEARN,SHADOW
from .demo import fixture
from .live import VisibleRun
from .projection import Exporter
from .receiver import Endpoint


class Forbidden:
    def __getattribute__(self,name):
        raise AssertionError("private field accessed")


class ObserverTests(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.host = self.enterContext(closing(Controller(Path(folder)/"private.sqlite","airline",
                                                        create=True,clock=lambda:10)))
        self.endpoint = Endpoint(self.host,{"check":"get_flight_status","user":"get_user_details"})
        self.source,self.agent = token_hex(32),object()
        self.learn = self.endpoint.grant(self.source,LEARN,approved=True,until=50)
        self.view = self.endpoint.grant(self.source,SHADOW,approved=True,until=50)

    def transcript(self,shadow=False):
        a = self.agent
        calls = [fixture(a,"tool_called","slot"+str(j),k) for j,k in enumerate(("check","user","check"))]
        for c in calls:
            c.item.raw_item.arguments = Forbidden()
        outputs = [fixture(a,"tool_output","slot"+str(j)) for j in (1,0,2)]
        for r in outputs:
            r.item.raw_item["output"] = Forbidden()
        msg = fixture(a,"message_output_created")
        msg.item.raw_item.id = "final"
        msg.item.raw_item.content = Forbidden()
        events = [*calls[:2],*outputs[:2],calls[2],outputs[2],msg]
        result = Obj(is_complete=True,interruptions=[],last_agent=a,new_items=[e.item for e in events],
                     raw_responses=[Obj(output=[e.item.raw_item for e in group])
                                    for group in [calls[:2],calls[2:],[msg]]])
        grants = dict(shadow=self.view) if shadow else dict(learn=self.learn)
        c = self.endpoint.start(self.source,token_hex(32),0,**grants)
        return VisibleRun(Exporter(c,a)),events,result

    def play(self,obs,events):
        out = [obs.begin(accepted=True)]
        for e in events:
            out.append(obs.push(lambda:e,accepted=True))
        return out

    def assert_empty(self):
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(),(0,))

    def test_parallel_reverse_order(self):
        obs,events,result = self.transcript()
        self.assertEqual(self.play(obs,events),[None]*8)
        self.assert_empty()
        self.assertEqual(obs.finish(lambda:result,accepted=True,success=True),"learned")
        self.assertEqual(obs.items,[])
        obs,events,result = self.transcript(shadow=True)
        outputs = self.play(obs,events)
        self.assertEqual([j for j,v in enumerate(outputs) if v is not None],[0,4,6])
        self.assertEqual(obs.finish(lambda:result,accepted=True,success=True),"observed")

    def test_bad_terminal(self):
        for case in ("inventory","turn","interrupt","agent","cancel","approval","id","reversal"):
            with self.subTest(case=case):
                obs,events,result = self.transcript()
                self.play(obs,events)
                if case=="inventory": result.new_items.pop()
                if case=="turn": result.raw_responses[0].output.pop()
                if case=="interrupt": result.interruptions = [1]
                if case=="agent": result.last_agent = object()
                if case=="cancel": result.is_complete = False
                if case=="id": result.new_items[0].raw_item.call_id = "substitute"
                if case=="reversal": result.raw_responses[0].output.reverse()
                with self.assertRaises(ValueError):
                    obs.finish(lambda:result,accepted=case!="approval",success=True)
                self.assert_empty()
                self.assertIsNone(obs.sink._agent)

    def test_omitted_approval(self):
        obs,events,result = self.transcript()
        obs.begin(accepted=True)
        with self.assertRaises(ValueError):
            obs.push(lambda:self.fail("no permission"))
        self.assert_empty()

    def test_revocation_pending_call(self):
        obs,events,result = self.transcript()
        self.play(obs,events[:1])
        self.host.withdraw(self.source)
        with self.assertRaises(PermissionError):
            obs.push(lambda:self.fail("no longer permitted"),accepted=True)
        self.assertEqual(obs.pending,[])
        self.assert_empty()

    def test_rejection_and_order(self):
        for indices in ([0,1,2,4],[0,0,2],[1,6],[0,1,2,2],[6,6],[3]):
            obs,events,result = self.transcript()
            with self.assertRaises(ValueError):
                self.play(obs,[events[i] for i in indices])
            self.assert_empty()
            self.assertEqual(obs.pending,[])

    def test_forbidden_background(self):
        obs,events,result = self.transcript()
        events[0].item.agent = object()
        with self.assertRaises(ValueError):
            self.play(obs,events)
        self.assert_empty()
        obs,events,result = self.transcript()
        self.play(obs,events[:2])
        obs.abort()
        with self.assertRaises(ValueError):
            obs.finish(lambda:self.fail("cancelled"),accepted=True,success=True)
        self.assert_empty()
