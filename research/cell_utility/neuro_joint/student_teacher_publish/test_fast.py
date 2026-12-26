from collections import Counter,defaultdict
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from ..student_teacher_suffix.test_delta import synthetic
from . import fast,channel


class Pipeline(TestCase):
    def test_dynamic(self):
        with ExitStack() as stack:
            tmp = Path(stack.enter_context(TemporaryDirectory()))
            trial = [fast.transport.pack(f) for f in synthetic(3)]
            fast.transport.write_fixture(tmp/"eval",[trial])
            tally,clock = defaultdict(Counter),fast.Clock()
            hub = fast.Fast(stack,tally,tmp/"eval")
            for step,(op,i) in enumerate((("join",0),("join",1),("withdraw",0),("withdraw",1)),1):
                path = tmp/str(i)
                if op=="join":
                    fast.transport.write_fixture(path,[["gpt",0,0,True,trial]])
                hub.change(op,i,path,clock)
                with self.assertRaises(ValueError):
                    hub.publish(clock)
                hub.refresh(op,clock)
                (_,fit),value,(code,_,choices,previous),fault = hub.publish(clock)
                channel.compare(choices,previous,value)
                if op=="withdraw":
                    self.assertIsNone(previous)
                self.assertEqual(hub.predict()["totals"]["turns"],3)
                hub.audit()
                self.assertIsNone(fault)
            self.assertFalse(hub.bank.totals or hub.bank.by_owner or hub.records or hub.links)
            self.assertEqual(hub.bank.denominator,1)
            self.assertEqual(hub.feed.costs["sent"],tally["publication"]["sent"])
            hub.feed.close()
