import json
import tempfile
import unittest

import numpy as np

from . import hia


class F32Installation(unittest.TestCase):
    def test_domain(self):
        self.assertEqual(hia.scaled(-.5,25),-(1<<24))
        self.assertEqual(hia.scaled(2.**-42,42),1)
        with self.assertRaises(ValueError):
            hia.scaled(2.**-43,42)
        with self.assertRaises(ValueError):
            hia.scaled(1.,67)
        empty = np.zeros((4,1024),dtype="<f4")
        parent = np.zeros(8194,dtype="<f4")
        parent[0] = np.float32(2.**-50)
        with self.assertRaises(ValueError):
            hia.inputs(parent.tobytes(),empty,empty,[0.,0.])

    def test_native(self):
        try:
            from hepta.hia_agent_assembly import assemble_program
        except ImportError:
            self.skipTest("pinned HIA compiler not on PYTHONPATH")
        with tempfile.TemporaryDirectory() as tmp:
            core = hia.Physical(tmp)
            self.assertEqual(hia.qualify(core),703)
            a = np.array([1,-1,1<<55,1<<45,1<<45],dtype="<i8")
            self.assertEqual(core.run(a),np.array([2.**-12],dtype="<f4").tobytes())

    def test_result(self):
        results = json.loads((hia.ROOT/"results.json").read_bytes())
        native = json.loads((hia.ROOT/"hia.json").read_bytes())
        self.assertEqual(native["words"],4*8192)
        self.assertEqual(native["active"],results["final"]["committed"])
        for row,receipt in zip(results["generations"],native["rows"],strict=True):
            self.assertEqual(row["proposal"],receipt["checkpoint"])
            self.assertEqual(row["committed"],receipt["committed"])
