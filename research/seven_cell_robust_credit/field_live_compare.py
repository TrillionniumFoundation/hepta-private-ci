"""Paired timings on one declared numerical task. No execution or learning rights."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

from artifact_set import sealed_load
from field_duo import Duo, Checked
from field_live import prepare
from field_compact import Compact, Dot, Q, REJECT, encode, require


class TimedDot:
    def __init__(self, function):
        self.function = function

    def __call__(self, weights, values):
        packed = [encode(round(w*Q),v) for w,v in zip(weights,values,strict=True)]
        if len(packed) == 2:
            packed.extend((encode(0,0),)*2)
        y = self.function(*packed)
        require(y != REJECT)
        return y-16*Q


def trial(root, native, duo, folder):
    here = Path(__file__).resolve().parent
    pin = json.loads((here/"compact_pin.json").read_bytes())
    for name, digest in pin["inputs"].items():
        require(sha256((root/name).read_bytes()).hexdigest() == digest)
    sys.path.insert(0,str(root.resolve()))
    from tools.hcsn.foundation_20261227.compact import CompactProgrammableStem, write_compact_model
    from tools.hcsn.foundation_20261227.benchmark_reference import analytic_field, FAMILY_NAMES
    from tools.hcsn.foundation_20261227.benchmarks import field_probes, evaluate_fields
    from tools.hcsn.foundation_20261227.program import FAMILIES
    require(FAMILIES == FAMILY_NAMES)
    manifest = (native/"manifest.json").read_bytes()
    require(manifest == (here/"fieldblend.json").read_bytes())
    lib = json.loads(manifest)["artifacts"]["fieldblend_cells"]
    fds = []
    kernel = sealed_load(native/"fieldblend_cells.so",lib,fds,{"field_blend":4})["field_blend"]
    timed = TimedDot(kernel)
    other = (duo/"manifest.json").read_bytes()
    require(other == (here/"fieldduo.json").read_bytes())
    block = json.loads(other)["artifacts"]["fieldduo_cells"]
    active = sealed_load(duo/"fieldduo_cells.so",block,fds,{"field_duo":4})["field_duo"]
    t = time.monotonic_ns()
    md = write_compact_model(folder)
    stored = CompactProgrammableStem(folder)
    setup = time.monotonic_ns()-t
    require(md["counts"]["parameter_scalars"] == 1438)
    cases = field_probes()
    inputs = [(row.role,np.array(row.coordinates,dtype=np.float64)) for row in cases]
    reference = np.stack([analytic_field(i,x) for i,x in inputs])
    spec = json.loads((root/"research/hcsn_foundation_20261227/independent_benchmark_protocol.json").read_bytes())
    require(evaluate_fields(analytic_field,analytic_field)["input_sha256"] == spec["field_input_sha256"])
    functions = [lambda i,x: stored.field(FAMILIES[i],x)]
    baseline = Compact("0.1B",timed)
    functions.append(baseline.field)
    def apply(which):
        def call(i,x):
            result = stored.heads[i].astype(np.float64) @ np.asarray(which.field(i,x))
            require(np.isfinite(result).all())
            return result
        return call
    for scale in ("0.1B","1B"):
        fast = Duo(scale,active)
        checked = Duo(scale,Checked(active))
        edited = apply(fast)
        for i,x in inputs:
            value = fast.field(i,x)
            require(value == checked.field(i,x))
            require(np.array_equal(value,edited(i,x)))
        functions.extend([fast.field,edited])
    scalar,headed = prepare(stored)
    for i,x in inputs:
        require(np.array_equal(headed(i,x),functions[0](i,x)))
    functions.extend([scalar,headed])
    labels = ["persisted","hia32","duo32","head32","duo57","head57","scalar","scalar_head"]
    summary = {k:dict(wall=[],cpu=[]) for k in labels}
    orders = []
    def one(j, measure):
        dst = np.empty_like(reference)
        work = functions[j]
        t0 = time.monotonic_ns()
        c0 = time.process_time_ns()
        for k,(i,x) in enumerate(inputs):
            dst[k] = work(i,x)
        cpu = time.process_time_ns()-c0
        wall = time.monotonic_ns()-t0
        data = summary[labels[j]]
        delta = np.abs(dst-reference)
        require(bool(np.all(delta <= .002+.002*np.abs(reference))))
        stamp = sha256(dst.astype("<f8").tobytes()).hexdigest()
        require(data.setdefault("outputs",stamp)==stamp)
        data["maximum"] = float(np.max(delta))
        if measure:
            data["wall"].append(wall)
            data["cpu"].append(cpu)
    for j in range(8):
        one(j,False)
    for a in (0,1,2,3,4,5,6,7,7,6,5,4,3,2,1,0):
        order = [(a+j)%8 for j in (0,1,7,2,6,3,5,4)]
        orders.append(order)
        for j in order:
            one(j,True)
    stored.reader.close()
    for row in summary.values():
        row["median_wall_ns_per_input"] = statistics.median(row["wall"])/len(cases)
        row["median_cpu_ns_per_input"] = statistics.median(row["cpu"])/len(cases)
    return dict(revision=pin["revision"], orders=orders, labels=labels, setup_ns=setup,
                cases=len(cases), model=stored.model_digest, data=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("native",type=Path)
    parser.add_argument("duo",type=Path)
    args = parser.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with TemporaryDirectory() as temp:
        result = trial(args.root, args.native, args.duo, Path(temp)/"weights")
    print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))
