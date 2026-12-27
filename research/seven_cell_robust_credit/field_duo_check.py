"""Replay a pinned, typed field and trajectory protocol on a native HIA library."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from artifact_set import sealed_load
from field_compact import SIZES, require
from field_duo import Checked, Duo


def run(root, native):
    here = Path(__file__).resolve().parent
    pin = json.loads((here/"field_pin.json").read_bytes())
    for name, digest in pin["inputs"].items():
        require(sha256((root/name).read_bytes()).hexdigest() == digest)
    spec = json.loads((root/"research/hcsn_foundation_20261227/independent_benchmark_protocol.json").read_bytes())
    sys.path.insert(0,str(root.resolve()))
    from tools.hcsn.foundation_20261227.benchmarks import (
        evaluate_fields, evaluate_invalid_field_inputs, evaluate_trajectories)
    from tools.hcsn.foundation_20261227.benchmark_reference import AnalyticRuleOracle
    from tools.hcsn.foundation_20261227.hcsn_adapter import HCSNCell, HCSNState
    from tools.hcsn.foundation_20261227.program import specification
    manifest = (native/"manifest.json").read_bytes()
    require(manifest == (here/"fieldduo.json").read_bytes())
    lib = json.loads(manifest)["artifacts"]["fieldduo_cells"]
    require(sha256((here/"fieldduo_cells.hepta").read_bytes()).hexdigest() == lib["source_sha256"])
    keep = []
    dot = Checked(sealed_load(native/"fieldduo_cells.so",lib,keep,{"field_duo":4})["field_duo"])
    checks = dot.test()
    rows = {}
    for name in SIZES:
        start = dot.calls
        compact = Duo(name, dot)
        ref = AnalyticRuleOracle()
        cell = HCSNCell(dt=0.10000000149011612, risk_weight=1.)
        def step(i, values, state):
            before = cell.initial_state() if state is None else HCSNState(**state)
            output = compact.field(i, values)
            result = cell.step(before, output[0], output[1]).to_dict()
            result["outputs"] = list(output)
            return result

        inv = evaluate_invalid_field_inputs(compact.field)
        require(inv["all_passed"] and dot.calls == start)
        a = evaluate_fields(compact.field, ref.field)
        b = evaluate_trajectories(step, ref.step)
        for t, key in [(a,"field"),(b,"trajectory")]:
            for k in ("input_sha256","absolute_tolerance","relative_tolerance"):
                require(t[k] == spec[key+"_"+k])
        require(a["total"] == spec["field_cases"])
        require(b["total_trajectories"] == spec["trajectory_cases"])
        require(b["observed_steps"] == b["scheduled_steps"] == spec["trajectory_steps"])
        calls = dot.calls - start
        require(calls == 3*(a["total"] + b["observed_steps"]))
        rows[name] = dict(packed_words=compact.words, table_entries=compact.count, original=specification(name)["field_parameter_count"],
                          calls=calls, rejected=inv["rejected"], fields=a["passed"],
                          trajectories=b["passed_trajectories"], steps=b["observed_steps"],
                          fields_max=[v["maximum"] for v in a["channel_absolute_errors"].values()],
                          state_max=b["state_absolute_error"]["maximum"],
                          output_max=b["output_absolute_error"]["maximum"])
        if name != "smoke":
            require(a["all_passed"] and b["all_passed"])
    return dict(revision=pin["revision"], tests=checks, rows=rows, calls=dot.calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pinned_root",type=Path)
    parser.add_argument("native",type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.pinned_root,args.native),sort_keys=True,indent=2,allow_nan=False))
