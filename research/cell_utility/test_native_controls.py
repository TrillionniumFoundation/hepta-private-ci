"""Integration checks for the actual research binaries."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from moments import shard
from prefix import Q, encoded, root
from route_study import packet
from test_transfer import fixtures


@unittest.skipUnless(os.getenv("CELL_BIN"), "set CELL_BIN to the research build")
class NativeControls(unittest.TestCase):
    def call_binary(self, name, payload, *args, reject=False):
        exe = Path(os.environ["CELL_BIN"]) / name
        out = subprocess.run([exe, *args], capture_output=True, input=encoded(payload), timeout=10)
        if reject:
            self.assertNotEqual(out.returncode, 0)
            self.assertFalse(out.stdout)
            return None
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_merged_contract_and_count(self):
        x, y = [shard("airline", data) for data in (fixtures()[:4], fixtures()[4:])]
        name = "head_contract_merge"
        result = self.call_binary(name, [x, y])
        self.assertEqual(result["sample_count"], 8)
        for bad in ([x, x], [dict(x, source_indices=list(range(64)))], [dict(x, unrecognized=True)],
                    [x, dict(y, source_indices=[0]*64)]):
            self.call_binary(name, bad, reject=True)
        for k in x["contract"]:
            change = deepcopy(y)
            before = change["contract"][k]
            change["contract"][k] = (before[::-1] if isinstance(before, list) else
                                     before + 1 if isinstance(before, int) else root(k))
            self.call_binary(name, [x, change], reject=True)

    def test_native_shape_and_bounds(self):
        p = dict(encoder=root("test"), rows=[[Q, 0], [-Q, 0]], features=[[Q], [0]])
        self.assertEqual(self.call_binary("replay", p)["logits"], [[Q, -Q], [0, 0]])
        for q in (dict(p, rows=[[Q], [Q, 0]]), dict(p, features=[[Q, Q]]),
                  dict(p, rows=[[1000*Q, 0], [Q, Q]]), dict(p, features=[[True]]),
                  dict(p, encoder="!"), dict(p, other=True)):
            self.call_binary("replay", q, reject=True)

    def test_logged_before_child_and_log_reuse(self):
        child = [[0]*64+[Q]] + [[0]*65 for _ in range(14)]
        p = packet("airline", {"gates": [[0, 0]], "weights": [child, [child[1], child[0], *child[2:]]]}, fixtures()[:2])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "new"
            out = self.call_binary("native_route", p, path)
            self.assertEqual(out["results"], [["edge-0", 0], ["edge-1", 1]])
            before = path.read_bytes()
            self.assertEqual(len(before), 64)
            self.call_binary("native_route", p, path, reject=True)
            self.assertEqual(path.read_bytes(), before)
            p["leaves"][0] = [[0]*65]*15
            path = Path(tmp) / "child-tie"
            self.call_binary("native_route", p, path, reject=True)
            self.assertEqual(path.stat().st_size, 32)

    def test_invalid_routes(self):
        child = [[0]*64+[Q]] + [[0]*65 for _ in range(14)]
        p = packet("airline", {"gates": [[0, 0]], "weights": [child, child]}, fixtures()[:2])
        with tempfile.TemporaryDirectory() as tmp:
            for i, bad in enumerate((dict(p, router=[[0]*65]*2), dict(p, features=[[2]*64]),
                                     dict(p, outputs="bad"), dict(p, leaves=[child]))):
                self.call_binary("native_route", bad, Path(tmp) / str(i), reject=True)
