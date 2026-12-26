from contextlib import ExitStack,closing
from dataclasses import replace
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from unittest import TestCase

from host import Controller,SHADOW,LEARN
from .session import Local,Frame,View,Outcome,ACTIONS_R,Permit

ALIAS = "local_sample"
READ = ACTIONS_R.index("get_order_details")
FIRST = Frame(0,"user",View(3,scope="known"))
CALL = Frame(1,"assistant",calls=(READ,READ),observed=Outcome((0,1)))
RETURN = Frame(2,"tool",View(3,(0,),scope="known"),slot=0)
LAST = Frame(3,"tool",View(3,(0,1),scope="known"),slot=1)


def fixture(test):
    stack = ExitStack()
    test.addCleanup(stack.close)
    test.now = 10
    path = Path(stack.enter_context(TemporaryDirectory()))/"sample.sqlite"
    test.host = stack.enter_context(closing(Controller(path,"retail",create=True,clock=lambda:test.now)))
    rules = {"1001":"first_unread","1101":"first_unread"}
    test.models = {k:dict(rules) for k in (1,2,4,7)}
    test.fit = {"calibrated":{"accepted":{}}}
    test.owner = Local(test.host,{ALIAS:ACTIONS_R[READ]},test.models,test.fit)
    test.source = token_hex(32)
    test.permit = test.owner.grant(test.source,until=60,approved=True,approve_slots=True)


class Sessions(TestCase):
    def setUp(self):
        fixture(self)

    def begin(self):
        return self.owner.start(self.permit,token_hex(32),0)

    def test_scope(self):
        another = token_hex(32)
        with self.assertRaises(ValueError):
            self.owner.grant(another,until=50,approved=True)
        raw = self.owner.endpoint.grant(another,SHADOW,until=50,approved=True)
        for attempt in (raw,Permit(another,raw)):
            with self.assertRaises(ValueError):
                self.owner.start(attempt,token_hex(32),1)

    def test_interleaved_and_retries(self):
        version = self.host.version(self.source,self.permit.shadow)
        left,right = self.begin(),self.begin()
        for data in (FIRST,CALL,RETURN,LAST,Frame(4,"assistant",observed=Outcome())):
            for episode in (left,right):
                result = episode.push(lambda:data,accepted=True)
                self.assertEqual(result,episode.push(lambda:data,accepted=True))
                if data in (FIRST,LAST):
                    self.assertEqual(result.indices,(0,) if data==FIRST else (2,))
                else:
                    self.assertIsNone(result)
        for episode in (right,left):
            self.assertEqual(episode.finish(success=True,accepted=True),"observed")
            self.assertIsNone(episode.actor)
        self.assertEqual(self.host.version(self.source,self.permit.shadow),version)
        self.assertEqual(self.host._store.db.execute("SELECT COUNT(*) FROM seen").fetchone()[0],0)

    def test_invalid_outcome(self):
        for obs in (Outcome((0,4)),Outcome((0,0)),Outcome((True,)),Outcome()):
            session = self.begin()
            session.push(lambda:FIRST,accepted=True)
            with self.assertRaises(ValueError):
                session.push(lambda:replace(CALL,observed=obs),accepted=True)
            self.assertIsNone(session.actor)

    def test_changed_duplicate(self):
        session = self.begin()
        for item in (FIRST,CALL):
            session.push(lambda:item,accepted=True)
        with self.assertRaises(ValueError):
            session.push(lambda:replace(CALL,observed=Outcome((0,2))),accepted=True)
        self.assertIsNone(session.actor)

    def test_gap_and_partial_end(self):
        first = self.begin()
        with self.assertRaises(ValueError):
            first.push(lambda:CALL,accepted=True)
        second = self.begin()
        for item in (FIRST,CALL,RETURN):
            second.push(lambda:item,accepted=True)
        with self.assertRaises(ValueError):
            second.finish(success=True,accepted=True)
        self.assertIsNone(second.actor)

    def test_decline_and_revoke(self):
        session = self.begin()
        with self.assertRaises(ValueError):
            session.push(lambda:self.fail("read declined projection"))
        session = self.begin()
        session.push(lambda:FIRST,accepted=True)
        self.assertEqual(self.owner.revoke(self.permit),1)
        with self.assertRaises(PermissionError):
            session.push(lambda:self.fail("read revoked projection"),accepted=True)
        self.assertIsNone(session.actor)

    def test_expiry(self):
        session = self.begin()
        self.now = 60
        with self.assertRaises(PermissionError):
            session.push(lambda:self.fail("read expired projection"),accepted=True)

    def test_local_model_change(self):
        session = self.begin()
        self.models[7].clear()
        with self.assertRaises(ValueError):
            session.push(lambda:self.fail("old local policy"),accepted=True)

    def test_host_model_change(self):
        session = self.begin()
        learn = self.host.grant(self.source,LEARN,until=60,approved=True)
        separate = self.host.start(self.source,token_hex(32),0,learn=learn)
        separate.push(dict(seq=0,kind="user",cues=[]))
        separate.push(dict(seq=1,kind="assistant",action="reply",parallel=False))
        separate.finish(success=True)
        with self.assertRaises(ValueError):
            session.push(lambda:self.fail("stale host version"),accepted=True)

    def test_revoke_inside_provider(self):
        session = self.begin()
        def supply():
            self.host.withdraw(self.source)
            return FIRST
        with self.assertRaises(PermissionError):
            session.push(supply,accepted=True)
        self.assertIsNone(session.actor)

    def test_local_change_during_provider(self):
        session = self.begin()
        def supply():
            self.models[7].clear()
            return FIRST
        with self.assertRaises(ValueError):
            session.push(supply,accepted=True)
        self.assertIsNone(session.actor)
