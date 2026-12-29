"""Synthetic QRS1 tests. Pass --qr FILE to exercise a real mergeable_readout.py."""
from collections import namedtuple
import importlib.util
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np


def load(name, source):
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


wire = load("portable_qwire", Path(__file__).with_name("qwire.py"))
Summary = namedtuple("Summary", "r rhs residual_squared row_ids coordinate_id")
stub = SimpleNamespace(Summary=Summary)


def person_ids(person):
    return tuple(480*category+60*(person-1)+index for category in range(19)
                 for index in range(60))


def example(person):
    generator = np.random.default_rng(103+person)
    r = np.triu(generator.normal(size=(145,145)))
    r[1::2] *= -1
    values = generator.normal(size=(145,19))
    values -= values.mean(axis=1,keepdims=True)
    tag = "example/α/" + "w"*64
    return Summary(r,values,0.375,person_ids(person),tag)


class WireTest(unittest.TestCase):
    def test_full_precision_and_centered(self):
        for person in (2,3,4):
            before = example(person)
            a = wire.encode(before)
            b = wire.encode(before,centered=True)
            # First run gap is 60, 120 or 180. Every subsequent gap is 420.
            span_bytes = (3 if person == 4 else 2) + 18*3
            self.assertEqual(len(a),27 + len(before.coordinate_id.encode()) + span_bytes +
                             18 + 8*(145*146//2 + 145*19))
            self.assertEqual(len(a)-len(b),145*8)
            for blob in (a,b):
                after = wire.decode(blob,stub)
                self.assertEqual(after.r.tobytes(),before.r.tobytes())
                self.assertEqual(after.residual_squared,before.residual_squared)
                self.assertEqual(after.row_ids,before.row_ids)
                self.assertEqual(after.coordinate_id,before.coordinate_id)
                self.assertFalse(after.r.flags.writeable)
                self.assertFalse(after.rhs.flags.writeable)
                self.assertEqual(after.rhs[:,:18].tobytes(),before.rhs[:,:18].tobytes())
            self.assertEqual(wire.decode(a,stub).rhs.tobytes(),before.rhs.tobytes())
            rebuilt = wire.decode(b,stub)
            self.assertEqual(wire.encode(rebuilt,centered=True),b)
            self.assertLess(np.max(np.abs(rebuilt.rhs[:,-1]-before.rhs[:,-1])),1e-12)
            for row in rebuilt.rhs:
                self.assertEqual(row[-1],-math.fsum(row[:-1]))

    def test_rectangular_and_mixed_signs(self):
        for m in (1,4):
            r = np.triu(np.arange(6*m,dtype=float).reshape(m,6))
            r[-1,:m-1:2] = -0.0
            rhs = np.arange(m*3,dtype=float).reshape(m,3)
            ids = (0,128,129,2**63-1)[:m]
            data = Summary(r,rhs,1.25,ids,"arbitrary response")
            restored = wire.decode(wire.encode(data),stub)
            self.assertEqual(restored.row_ids,ids)
            self.assertEqual(restored.r.tobytes(),r.tobytes())
            self.assertEqual(restored.rhs.tobytes(),rhs.tobytes())


def run_with_module(path):
    """Three independent leaves and one merged root using only synthetic values."""
    module = load("qwire_readout",path)
    rng = np.random.default_rng(14519)
    leaves = []
    for person in (2,3,4):
        ids = person_ids(person)
        hidden = rng.standard_normal((len(ids),145))
        hidden[:,-1] = 1.0
        target = np.eye(19)[np.arange(len(ids))//60]-1.0/19
        leaves.append(module.leaf(hidden,target,ids,"QRS1-example/"+("c"*64)+"/ridge"))

    def combine(rows):
        return module.merge(module.merge(rows[0],rows[1]),rows[2])

    original = combine(leaves)
    ref,base = module.recover(original)
    report = []
    for mode in (False, True):
        data = [wire.encode(leaf,centered=mode) for leaf in leaves]
        decoded = [wire.decode(b,module) for b in data]
        error = 0
        for a,b in zip(leaves,decoded):
            if (a.r.tobytes() != b.r.tobytes() or a.row_ids != b.row_ids or
                    a.coordinate_id != b.coordinate_id or a.residual_squared != b.residual_squared
                    or a.rhs[:,:18].tobytes() != b.rhs[:,:18].tobytes()):
                raise ValueError("wire identity")
            error = max(error,float(np.max(np.abs(a.rhs[:,-1]-b.rhs[:,-1]))))
        root = combine(decoded)
        fit,info = module.recover(root)
        if not mode and any(a.rhs.tobytes()!=b.rhs.tobytes() for a,b in zip(leaves,decoded)):
            raise ValueError("default precision")
        if len(root.row_ids)!=3420 or root.row_ids!=original.row_ids or info["rank"]!=145:
            raise ValueError("merged shape")
        fit_error = float(np.max(np.abs(fit-ref)))
        loss_error = abs(base["squared_objective"]-info["squared_objective"])
        if error>1e-10 or fit_error>1e-10 or loss_error>1e-8:
            raise ValueError("synthetic numerical comparison")
        report.append(dict(centered=mode, bytes=list(map(len,data)), row_ids=len(root.row_ids),
                           rank=info["rank"], max_tail_error=error, max_fit_delta=fit_error,
                           objective_delta=loss_error))
    print(json.dumps(report,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--qr":
        run_with_module(Path(sys.argv[2]))
    else:
        unittest.main()
