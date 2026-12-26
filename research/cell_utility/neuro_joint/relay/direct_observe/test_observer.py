from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from host import Controller,LEARN,SHADOW
from host.adapter.receiver import Endpoint
from prefix import root
from .observer import Observation,Unregistered,compact


USER = dict(kind="user")
REPLY = dict(kind="assistant",calls=())
CALL = dict(kind="assistant",calls=(("get_flight_status","a"),))
OUT = dict(kind="tool",ident="a")


def forbidden():
    raise AssertionError("unapproved pull")


class ObserverTests(TestCase):
    def setUp(self):
        work = self.enterContext(TemporaryDirectory())
        self.now = 1
        self.host = self.enterContext(closing(Controller(Path(work)/"private.sqlite","airline",
                                                       create=True,clock=lambda:self.now)))
        self.endpoint = Endpoint(self.host,{"get_flight_status":"get_flight_status"})
        self.source = root(["test"])
        self.learn = self.endpoint.grant(self.source,LEARN,approved=True,until=10)
        self.view = self.endpoint.grant(self.source,SHADOW,approved=True,until=10)
        self.base = self.state()

    def state(self):
        v = self.host._store._read()
        n = self.host._store.db.execute("SELECT count(*) FROM seen").fetchone()[0]
        return (v[-1],n,v[2].sum())

    def start(self,trial=0,shadow=False):
        mode = dict(shadow=self.view) if shadow else dict(learn=self.learn)
        return Observation(self.endpoint.start(self.source,root(["group"]),trial,**mode))

    def feed(self,sequence,success=True,trial=0):
        obs = self.start(trial)
        try:
            for i,item in enumerate(sequence):
                self.assertIsNone(obs.push(i,lambda:item,accepted=True))
            return obs.finish(len(sequence),lambda:success,accepted=True)
        finally:
            obs.abort()

    def test_retries_failure_and_withdrawal(self):
        sequence = [USER,CALL,OUT,REPLY]
        self.assertEqual(self.feed(sequence,False,1),"failed")
        self.assertEqual(self.state(),(self.base[0],1,0))
        self.assertEqual(self.feed(sequence),"learned")
        trained = self.state()
        self.assertGreater(trained[2],0)
        self.assertEqual(self.feed(sequence),"duplicate")
        self.assertEqual(self.state(),trained)
        for reply in (CALL,REPLY):
            obs = self.start(2,True)
            self.assertEqual(obs.push(0,lambda:USER,accepted=True),4)
            obs.push(1,lambda:reply,accepted=True)
            obs.abort()
            self.assertEqual(self.state(),trained)
        self.assertEqual(self.host.withdraw(self.source),2)
        self.assertEqual(self.state()[2],0)

    def test_alias_siblings_and_partial_output(self):
        known = ("get_flight_status","a")
        other = ("unmapped","b")
        for calls in ((other,),(known,other),(other,known)):
            with self.assertRaises(Unregistered):
                self.feed([USER,dict(kind="assistant",calls=calls)])
        second = ("get_flight_status","b")
        both = dict(kind="assistant",calls=(known,second))
        for seq in ([USER,CALL],[USER,CALL,REPLY],[USER,both,OUT],[USER,OUT],[USER,CALL,OUT,OUT],
                    [USER,CALL,OUT,CALL],[USER,dict(kind="assistant",calls=(known,known)),OUT]):
            with self.assertRaises(ValueError):
                self.feed(seq)
        self.assertEqual(self.state(),self.base)
        self.assertEqual(self.feed([USER,both,dict(kind="tool",ident="b"),OUT,REPLY]),"learned")

    def test_approval_before_pull(self):
        for i,approved in ((0,False),(0,1),(1,True),(False,True)):
            obs = self.start()
            with self.assertRaises(ValueError):
                obs.push(i,forbidden,accepted=approved)
            self.assertTrue(obs.done)
        obs = self.start()
        obs.push(0,lambda:USER,accepted=True)
        with self.assertRaises(ValueError):
            obs.push(0,forbidden,accepted=True)
        obs = self.start()
        obs.push(0,lambda:USER,accepted=True)
        obs.push(1,lambda:REPLY,accepted=True)
        with self.assertRaises(ValueError):
            obs.finish(2,forbidden)
        with self.assertRaises(ValueError):
            self.feed([USER,REPLY],1)
        with self.assertRaises(ValueError):
            self.endpoint.start(self.source,root([]),0)
        self.assertEqual(self.state(),self.base)

    def test_revocation_and_expiry(self):
        obs = self.start(0,True)
        obs.push(0,lambda:USER,accepted=True)
        self.assertTrue(self.host.revoke(self.view))
        with self.assertRaises(PermissionError):
            obs.push(1,forbidden,accepted=True)
        obs = self.start()
        obs.push(0,lambda:USER,accepted=True)
        self.now = 10
        with self.assertRaises(PermissionError):
            obs.push(1,forbidden,accepted=True)
        self.assertEqual(self.state()[1:],(0,0))

    def test_compact_shape(self):
        for item in (dict(kind="other"),dict(kind="user",x=1),dict(kind="assistant",calls=[]),
                     dict(kind="assistant"),dict(kind="assistant",calls=((4,1),)),
                     dict(kind="tool",ident=1),dict(kind="assistant",calls=CALL["calls"]*17)):
            with self.assertRaises(ValueError):
                self.feed([item])
        for message in (dict(role="system"),dict(role="user",tool_calls=[{}]),
                        dict(role="tool",requestor="user",id="hidden"),
                        dict(role="assistant",tool_calls=[dict(requestor="user")])):
            with self.assertRaises(ValueError):
                self.start().push(0,lambda:compact(message),accepted=True)
        self.assertEqual(self.state(),self.base)
        self.assertEqual(compact(dict(role="user",content=forbidden)),USER)
        self.assertEqual(compact(dict(role="tool",id="a",requestor="assistant",output=forbidden)),OUT)
        self.assertEqual(compact(dict(role="assistant",tool_calls=[dict(
             requestor="assistant",id="a",name="get_flight_status",arguments=forbidden)])),CALL)
