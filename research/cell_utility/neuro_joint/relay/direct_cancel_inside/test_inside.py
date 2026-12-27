from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from .bench import ARMS,Recording,compile_loop,Panel,trial
from ..direct_cancel_delta.native import build


class Test(TestCase):
    def test_traversal(self):
        with TemporaryDirectory() as d:
            fns,_,_ = build(Path(d))
            lib,_,_ = compile_loop(Path(d))
            inputs = [((3,2,1),b"", (3,2,1)),((3,2,1),bytes([0,1,2,1]),(4,4,2))]
            test = Panel(inputs)
            for arm in ARMS:
                wall,cpu = test.measure(lib,fns,arm,7)
                self.assertGreater(wall,0)
            bad = Panel([((3,2,1),bytes([1]),(2,2,2))])
            for arm in ARMS[:-1]:
                with self.assertRaises(ValueError):
                    bad.measure(lib,fns,arm,1)

    def test_recorder(self):
        with TemporaryDirectory() as d:
            fns,_,_ = build(Path(d))
            lib,_,_ = compile_loop(Path(d))
            rec = Recording(fns)
            rec.run("single",(3,1,1),[0],(4,1,1))
            rec.run("single",(4,1,1),[1],(4,2,1))
            rec.run("batch",(3,1,1),[0,1],(4,2,1))
            values,_ = trial(lib,rec,False)
            self.assertEqual(values["batch"]["events"],values["single"]["events"])
