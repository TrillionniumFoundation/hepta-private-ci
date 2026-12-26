from collections import Counter,defaultdict
from contextlib import ExitStack,closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from ..student_teacher_suffix.test_delta import synthetic
from .control import Hub
from . import transport as io


class Coordinator(TestCase):
    def test_positions_across_versions(self):
        with ExitStack() as stack:
            tmp = Path(stack.enter_context(TemporaryDirectory()))
            trial = [io.pack(f) for f in synthetic(4)]
            io.write_fixture(tmp/"viewer",[trial])
            io.write_fixture(tmp/"device",[["gpt",0,0,True,trial]])
            traffic = defaultdict(Counter)
            consumer = stack.enter_context(closing(io.Pipe(traffic,"consumer",tmp/"viewer")))
            self.assertEqual(consumer.exchange("control",["approve",True]),["approved"])
            hub = Hub(consumer)
            for epoch,(op,i) in enumerate((("add",0),("add",1),("drop",1),("drop",0)),1):
                hub.pause()
                before = dict(hub.records)
                with self.assertRaises(ValueError):
                    hub.publish()
                if op=="add":
                    child = stack.enter_context(closing(io.Pipe(traffic,"device",tmp/"device",i)))
                    hub.enroll(i,child)
                else:
                    hub.withdraw(i)
                hub.refresh(op)
                hub.audit()
                hub.compare_traffic(before)
                hub.publish()
                self.assertEqual(consumer.exchange("check",["predict",epoch])[0],"scored")
                with self.assertRaises(ValueError):
                    hub.publish()
            self.assertFalse(hub.links or hub.records or hub.bank.active)
            measured = traffic["calibration"]
            self.assertEqual(hub.traffic["incremental"],measured["sent"]+measured["received"])
            self.assertEqual(consumer.exchange("control",["revoke"]),["closed"])
