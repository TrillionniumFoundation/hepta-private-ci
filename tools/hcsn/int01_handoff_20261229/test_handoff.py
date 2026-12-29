import os
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import check,gate,ref
from capture import fixture,plan,evidence
from provider import vm,staging


class Handoff(unittest.TestCase):
    repo=Path(os.environ['REPO_ROOT'])
    source=Path(os.environ['SOURCE_ROOT'])

    def test_rust_transcript(self):
        self.assertEqual(check(self.repo,self.source)['additional_rust_rejections'],4692)

    def test_actual_state(self):
        frames=fixture(self.repo)
        self.assertEqual(len(frames),12)
        for req,reply in frames.values():
            self.assertEqual(gate(reply,0),tuple(ref(req[j:j+40]) for j in range(0,320,40)))

    def test_output_boundary(self):
        reply=bytes([165])*192
        for i in range(384):
            if i!=192:
                self.assertIsNone(gate(bytes(i),0))
        for rc in (-9,1,10,20,21,22):
            self.assertIsNone(gate(reply,rc))

    def test_wrong_prior_and_status(self):
        req,reply=fixture(self.repo)[0,1,3]
        with self.assertRaises(ValueError):
            ref(req[:32]+bytes(8))
        changed=bytearray(req[:40])
        changed[8]^=64
        self.assertNotEqual(ref(changed),gate(reply,0)[0])

    def test_fault_count(self):
        self.assertEqual(len(list(plan(fixture(self.repo)))),27)
        self.assertEqual(len(evidence(self.repo)),11379)

    def test_actual_stage(self):
        v=vm(self.repo,Path(os.environ['HEPTA_ROOT']))
        req,reply=fixture(self.repo)[0,1,3]
        self.assertIsNone(staging(v,req,'tick-9804',7))
        self.assertEqual(staging(v,req),reply)


if __name__=='__main__':
    unittest.main()
