from contextlib import ExitStack,closing
from dataclasses import replace
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
from host import Controller,LEARN,SHADOW
import stream_owner
from ..student_teacher_shadow.test_session import ALIAS,READ,FIRST,CALL,RETURN,LAST
from . import session as s

REPLY = s.slot.Frame(4,"assistant",observed=s.slot.Outcome())
FRAMES = (FIRST,CALL,RETURN,LAST,REPLY)
BOTH = dict(learning=True,shadow=True)
TRAIN = dict(learning=True)
VIEW = dict(shadow=True)


def setup(obj):
    stack = ExitStack()
    obj.addCleanup(stack.close)
    path = Path(stack.enter_context(TemporaryDirectory()))/"sample.sqlite"
    obj.now = 10
    obj.host = stack.enter_context(closing(Controller(path,"retail",create=True,clock=lambda:obj.now)))
    obj.source = token_hex(32)
    obj.owner = s.Local(obj.host,{ALIAS:s.slot.ACTIONS_R[READ]})
    obj.learn = obj.owner.learn(obj.source,until=60,approved=True)
    obj.permit = obj.owner.slots.grant(obj.source,until=90,approved=True,approve_slots=True)


def play(obj,purposes,group=None,success=True,visible=None):
    episode = obj.owner.start(obj.source,group or token_hex(32),0,
                              learn=obj.learn if "learning" in purposes else None,
                              permit=obj.permit if "shadow" in purposes else None)
    if visible is None:
        visible = "shadow" in purposes
    results = []
    try:
        for frame in FRAMES:
            project = (lambda:frame) if visible else (lambda:obj.fail("position read"))
            def submit():
                return episode.push(lambda:s.Structure.of(frame),make_frame=project,**purposes)
            answer = submit()
            obj.assertEqual(answer,submit())
            results.append(answer)
        return episode.finish(success=success,**purposes),results
    finally:
        episode.abort()


class Sessions(TestCase):
    def setUp(self):
        setup(self)

    def test_matrix(self):
        with self.assertRaises(ValueError):
            self.owner.start(self.source,token_hex(32),0)
        status,before = play(self,VIEW)
        self.assertEqual(status,"observed")
        self.assertIsNone(before[0].structural)
        self.assertEqual(before[3].positions.indices,(2,))
        self.assertFalse(self.host._store._read()[2].any())
        status,out = play(self,TRAIN)
        self.assertEqual((status,out),("learned",[None]*5))
        old = self.host._store._read()
        status,after = play(self,VIEW)
        self.assertEqual(status,"observed")
        self.assertEqual([v.structural.label for v in after if v],["get_order_details","reply"])
        self.assertEqual(self.host._store._read()[-1],old[-1])
        status,out = play(self,BOTH)
        self.assertEqual(status,"learned")
        self.assertEqual(after,out)
        exact = [dict(kind="user",seq=0,cues=[]),
                 dict(kind="assistant",seq=1,action="get_order_details",parallel=True),
                 dict(kind="tool",seq=2),dict(kind="tool",seq=3),
                 dict(kind="assistant",seq=4,action="reply",parallel=False),
                 dict(kind="end",seq=5,success=True)]
        delta = stream_owner.accumulate("retail",exact)[1]
        np.testing.assert_array_equal(2*delta,self.host._store._read()[2])

    def test_replay(self):
        group = token_hex(32)
        self.assertEqual(play(self,BOTH,group)[0],"learned")
        old = self.host._store._read()[-1]
        self.assertEqual(play(self,BOTH,group,visible=False),("duplicate",[None]*5))
        with self.assertRaises(ValueError):
            play(self,BOTH,group,success=False,visible=False)
        self.assertEqual(self.host._store._read()[-1],old)
        self.assertTrue(self.host.revoke(self.learn))
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(play(self,VIEW)[0],"observed")
        self.assertEqual(self.host._store.db.execute(
            "SELECT COUNT(*) FROM seen WHERE owner IS NULL AND fingerprint IS NULL").fetchone(),(1,))

    def test_failed(self):
        group = token_hex(32)
        version = self.host._store._read()[-1]
        self.assertEqual(play(self,BOTH,group,success=False)[0],"failed")
        self.assertEqual(play(self,TRAIN,group,success=False)[0],"duplicate")
        self.assertEqual(self.host._store._read()[-1],version)
        self.assertFalse(self.host._store._read()[2].any())

    def dual(self):
        return self.owner.start(self.source,token_hex(32),0,permit=self.permit,learn=self.learn)

    def test_abort_and_declined_terminal(self):
        episode = self.dual()
        episode.push(lambda:s.Structure.of(FIRST),make_frame=lambda:FIRST,**BOTH)
        with self.assertRaises(ValueError):
            episode.finish(success=True,**VIEW)
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(),(0,))
        with self.assertRaises(ValueError):
            self.dual().push(lambda:self.fail("unapproved item"),**TRAIN)
        self.assertFalse(self.host._store._read()[2].any())

    def test_revoke_shadow(self):
        episode = self.dual()
        self.owner.slots.revoke(self.permit)
        with self.assertRaises(PermissionError):
            episode.push(lambda:self.fail("revoked shadow"),**BOTH)
        self.assertEqual(play(self,TRAIN)[0],"learned")

    def test_revoke_learning(self):
        episode = self.dual()
        self.host.revoke(self.learn)
        with self.assertRaises(PermissionError):
            episode.push(lambda:self.fail("revoked learning"),**BOTH)
        self.assertEqual(play(self,VIEW)[0],"observed")

    def test_expiry_and_model_version(self):
        stale = self.dual()
        self.assertEqual(play(self,TRAIN)[0],"learned")
        with self.assertRaises(ValueError):
            stale.push(lambda:self.fail("stale"),**BOTH)
        episode = self.dual()
        self.now = 60
        with self.assertRaises(PermissionError):
            episode.push(lambda:self.fail("expired learning"),**BOTH)
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(play(self,VIEW)[0],"observed")

    def test_mixed_scope(self):
        other = token_hex(32)
        token = self.host.grant(other,LEARN,until=70,approved=True)
        with self.assertRaises(PermissionError):
            self.owner.start(other,token_hex(32),0,learn=token)
        with self.assertRaises(ValueError):
            self.owner.start(other,token_hex(32),0,permit=self.permit)
        approved = self.owner.learn(token_hex(32),until=50,approved=True)
        with self.assertRaises(PermissionError):
            self.owner.start(self.source,token_hex(32),0,learn=approved,permit=self.permit)
        with self.assertRaises(PermissionError):
            self.owner.start(self.source,token_hex(32),0,learn=self.permit.shadow)

    def test_frame_mismatch(self):
        with self.assertRaises(ValueError):
            self.dual().push(lambda:s.Structure.of(FIRST),make_frame=lambda:CALL,**BOTH)
        self.assertFalse(self.host._store._read()[2].any())

    def test_teacher_action_instead_of_hint(self):
        self.assertEqual(play(self,TRAIN)[0],"learned")
        before = self.host._store._read()[2]
        episode = self.dual()
        suggestion = episode.push(lambda:s.Structure.of(FIRST),make_frame=lambda:FIRST,**BOTH)
        self.assertEqual(suggestion.structural.label,"get_order_details")
        answer = replace(REPLY,seq=1)
        episode.push(lambda:s.Structure.of(answer),make_frame=lambda:answer,**BOTH)
        self.assertEqual(episode.finish(success=True,**BOTH),"learned")
        events = [dict(kind="user",seq=0,cues=[]),dict(kind="assistant",seq=1,action="reply",parallel=False),
                  dict(kind="end",seq=2,success=True)]
        delta = stream_owner.accumulate("retail",events)[1]
        np.testing.assert_array_equal(self.host._store._read()[2],before+delta)
