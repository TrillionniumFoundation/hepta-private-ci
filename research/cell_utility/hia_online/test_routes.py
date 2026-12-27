import json
from pathlib import Path
import struct
import unittest

import numpy as np

from .emit_gate import function
from .routes import perturb,wire
from .supports import simplify,canonical,evaluate


class Supports(unittest.TestCase):
    def test_history_is_needed(self):
        eye = np.eye(65,dtype=np.int64)
        parent = np.c_[eye[:,23]-eye[:,64],eye[:,55],eye[:,63]]
        warm = np.c_[eye[:,23]-eye[:,64],eye[:,3]]
        cold = eye[:,23:24]
        c,w,counts = simplify(parent,warm,cold,warm)
        self.assertLess(counts["individual"][0],counts["combined"])
        x = np.zeros((6,65),dtype=np.int64)
        x[:,64] = 1
        x[1:,23] = 1
        x[2,55] = x[3,63] = 1
        x[4:,55] = x[4:,63] = 1
        x[5,3] = 1
        self.assertEqual(evaluate(x,c,w).tolist(),[1,0,2,2,2,0])
        with self.assertRaises(ValueError):
            simplify(np.c_[parent,eye[:,9]],warm,cold,warm)
        with self.assertRaises(ValueError):
            simplify(eye[:,[55,63]],warm,cold,warm)

    def test_frame(self):
        x = np.zeros((1,65),dtype=np.int64)
        x[:,[0,23,55,63,64]] = 1
        self.assertEqual(wire(x),struct.pack("<4sIQ",b"HSG1",1,2**63+2**55+2**23+1))
        self.assertEqual(len(np.unique(perturb(x[0]),axis=0)),2081)
        for bad in (x[:0],x[:,:64],x*2,x*0):
            with self.assertRaises(ValueError):
                wire(bad)

    def test_basis(self):
        b = np.eye(65,dtype=np.int64)
        m = b[:,[0,63]]
        self.assertTrue(np.array_equal(canonical(np.c_[m,-m,m[:,0]-m[:,1]]),m))
        with self.assertRaises(ValueError):
            canonical((b[:,0:1]+2*b[:,1:2]))
        with self.assertRaises(ValueError):
            function("invalid",m)

    def test_diagnostics(self):
        r = json.loads(Path(__file__).with_name("switch_results.json").read_bytes())
        self.assertEqual(r["rank"]["individual"],[34,34])
        self.assertEqual(r["rank"]["combined"],35)
        self.assertEqual(r["native"]["rejected"],8)
        self.assertEqual(r["counts"]["evaluation"],[20058,8738,3931])
        self.assertEqual(r["counts"]["source"],[7725,0,0])
        self.assertEqual(sum(r["counts"]["near"]),2081)
        self.assertEqual(sum(r["counts"]["random"]),65536)
        self.assertEqual(r["summary"]["history"]["different_route"],0)
        self.assertGreater(r["summary"]["last"]["different_route"],0)
        self.assertEqual(r["summary"]["exact"]["pass16"],16)
        self.assertEqual(sum(len(row["exact"]["task_deltas"]) for row in r["panels"].values()),566)
