"""The deterministic part of the three-way check is independent of the native build."""
import json
import unittest
from .bench import LOC,HERE,digest,inputs,reference,OUTPUT,cases,OBS
from ..protocol import GROUPS


class Native(unittest.TestCase):
    def test_replay(self):
        report=json.loads((LOC/"parity.json").read_bytes())
        data=(HERE/"history.json").read_bytes()
        frames=inputs(json.loads(data))
        self.assertEqual(len(frames),80)
        self.assertEqual(digest(data),report["history"])
        self.assertEqual(digest(b"".join(frames)),report["packed"])
        self.assertEqual(digest(b"".join(map(reference,frames))),report["outputs"])
        for f,d in report["programs"].items():
            self.assertEqual(digest((LOC/f).read_bytes()),d)
        self.assertEqual(report["examples"],sum(1 for p in cases()))
        self.assertEqual((report["accepted"],report["rejected"]),(2312,11405))

    def test_erased(self):
        info=json.loads((HERE/"history.json").read_bytes())
        f=inputs(info)
        for j in range(15):
            raw=bytearray(f[16+j])
            self.assertEqual(OUTPUT.unpack(reference(raw))[4],1)
            for offset in (8+j*8,128+j*8):
                raw[offset]=1
                with self.assertRaises(ValueError):
                    reference(raw)
                raw[offset]=0
        for n in (0,15,32,47,64,79):
            self.assertEqual(OUTPUT.unpack(reference(f[n]))[4],0)
