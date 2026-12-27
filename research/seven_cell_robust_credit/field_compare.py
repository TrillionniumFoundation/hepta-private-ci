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


def trial(root, native, folder):
    here = Path(__file__).resolve().parent
    pin = json.loads((here/"compact_pin.json").read_bytes())
    for name, digest in pin["inputs"].items():
        require(sha256((root/name).read_bytes()).hexdigest() == digest)
    sys.path.insert(0,str(root.resolve()))
    from tools.hcsn.foundation_20261227.compact import CompactProgrammableStem, write_compact_model
    from tools.hcsn.foundation_20261227.benchmark_reference import analytic_field, FAMILY_NAMES
    from tools.hcsn.foundation_20261227.benchmarks import field_probes, evaluate_fields
    from tools.hcsn.foundation_20261227.model import AnalyticStem
    from tools.hcsn.foundation_20261227.program import FAMILIES
    require(FAMILIES == FAMILY_NAMES)
    manifest = (native/"manifest.json").read_bytes()
    require(manifest == (here/"fieldblend.json").read_bytes())
    lib = json.loads(manifest)["artifacts"]["fieldblend_cells"]
    fds = []
    kernel = sealed_load(native/"fieldblend_cells.so",lib,fds,{"field_blend":4})["field_blend"]
    timed = TimedDot(kernel)
    t = time.monotonic_ns()
    md = write_compact_model(folder)
    stored = CompactProgrammableStem(folder)
    setup = time.monotonic_ns()-t
    require(md["counts"]["parameter_scalars"] == 1438)
    analytic = AnalyticStem()
    cases = field_probes()
    inputs = [(row.role,np.array(row.coordinates,dtype=np.float64)) for row in cases]
    reference = np.stack([analytic_field(i,x) for i,x in inputs])
    spec = json.loads((root/"research/hcsn_foundation_20261227/independent_benchmark_protocol.json").read_bytes())
    require(evaluate_fields(analytic_field,analytic_field)["input_sha256"] == spec["field_input_sha256"])
    functions = [lambda i,x: analytic.field(FAMILIES[i],x),
                 lambda i,x: stored.field(FAMILIES[i],x)]
    for scale in ("0.1B","1B"):
        fast = Compact(scale,timed)
        checked = Compact(scale,Dot(kernel))
        for i,x in inputs:
            require(fast.field(i,x) == checked.field(i,x))
        functions.append(fast.field)
    labels = ["direct","persisted","hia32","hia57"]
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
    for j in range(4):
        one(j,False)
    for a in (0,1,2,3,3,2,1,0):
        order = [(a+j)%4 for j in (0,1,3,2)]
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
    args = parser.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with TemporaryDirectory() as temp:
        result = trial(args.root, args.native, Path(temp)/"weights")
    print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))
