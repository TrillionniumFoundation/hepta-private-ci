from collections import Counter,defaultdict
from contextlib import ExitStack
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from prefix import root
from ..student_teacher_dynamic.transport import pack,write_fixture
from ..student_teacher_suffix.test_delta import synthetic
from . import codec as c,channel


def model(rule):
    return [{k:{"1001":rule,"0000":"none"} if int(k)%2 else {} for k in c.MASKS},
            dict(groups=0,accepted={})]


class Wire(TestCase):
    def test_all_states_roundtrip(self):
        rng = Random(155)
        previous = model("none")
        for epoch in range(2,8):
            tables = {k:{s:rng.choice(c.OPTIONS) for s in c.KEYS if rng.randrange(6)==0}
                      for k in c.MASKS}
            fresh = [tables,dict(groups=0,accepted={})]
            messages = c.candidates(epoch,fresh,previous)
            channel.compare(messages,previous,fresh)
            previous = fresh
        empty = [{k:{} for k in c.MASKS},dict(groups=0,accepted={})]
        channel.compare(c.candidates(8,empty,previous),previous,empty)

    def test_bad_messages(self):
        old,new = model("none"),model("first")
        options = c.candidates(3,new,old)
        bad = [options["zip"][:-1]+["bad"],options["delta"][:2]+[1]+options["delta"][3:],
               options["plain"][:-1]+[old],options["table"][:-1]+[[[-1],new[1]]]]
        for msg in bad:
            with self.assertRaises(ValueError):
                c.decode(*msg[1:],old)
        with self.assertRaises(ValueError):
            c.decode(*options["delta"][1:],None)

    def test_local_recovery(self):
        with ExitStack() as stack:
            path = Path(stack.enter_context(TemporaryDirectory()))/"events"
            write_fixture(path,[[pack(f) for f in synthetic(3)]])
            tally = defaultdict(Counter)
            feed = channel.Feed(stack,tally,path)
            old = model("none")
            feed.pause("join")
            feed.offer(old)
            feed.pause("join")
            feed.offer(model("first"),lose_receipt=True)
            self.assertEqual(feed.client.exchange("checks",["predict",2])[2]["totals"]["proposed"],2)
            feed.pause("withdraw")
            stale = c.candidates(3,old,model("first"))["delta"]
            self.assertEqual(feed.client.exchange("checks",stale),["denied"])
            feed.restart()
            self.assertEqual(feed.client.exchange("checks",stale),["denied"])
            self.assertEqual(feed.client.exchange("checks",["commit",3,root(old)]),["denied"])
            feed.offer(old,drop=True)
            self.assertEqual(feed.client.exchange("checks",["predict",3])[2]["totals"]["proposed"],0)
            feed.close()
