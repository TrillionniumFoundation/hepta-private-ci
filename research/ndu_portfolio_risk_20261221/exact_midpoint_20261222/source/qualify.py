"""Frozen finite component qualification; no RNG, model, Torch or old helper."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback

FILES = ("THEORY_ZH.md", "exact_midpoint.py", "qualify.py", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json")
GRIDS = (1, 2, 4, 8, 16, 256, 1 << 52)
PLAN = {"vectors": 17, "profiles": 119, "nodes": 329, "small_cells": 4879,
        "large_boundary_queries": 128, "cell_queries": 5007,
        "compile_rejections": 17, "cell_rejections": 4, "checks": 6337,
        "compile_calls": 136, "selector_calls": 5011, "binary_counts": 47,
        "binary_iterations_upper_bound": 2491, "reference_comparisons_upper_bound": 50070,
        "model_calls": 0, "random_draws": 0}
WORK = dict(compile_calls=0, selector_calls=0, binary_counts=0, binary_iterations=0,
            reference_comparisons=0, profiles=0, nodes=0, cells=0, rejections=0)

def ident(path):
    a = path.lstat()
    if not stat.S_ISREG(a.st_mode):
        raise ValueError("ordinary file required: "+str(path))
    raw = path.read_bytes(); b = path.lstat()
    assert all(getattr(a, k) == getattr(b, k)
               for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_nlink"))
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def observe(source, freeze):
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and sys.flags.optimize == 0 and __debug__):
        raise RuntimeError("require -I -S -B and optimize=0")
    if "sitecustomize" in sys.modules or "usercustomize" in sys.modules:
        raise RuntimeError("unexpected customize import")
    assert sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
    assert sys.float_info.max_exp == 1024 and sys.float_info.min_exp == -1021
    assert sorted(p.name for p in source.iterdir()) == sorted((*FILES, "SOURCE_FREEZE.json"))
    assert freeze["schema"] == "hepta.exact-midpoint.component-freeze.v1"
    assert set(freeze["files"]) == set(FILES) and freeze["plan"] == PLAN
    assert tuple(freeze["runtime"]["version"]) == sys.version_info[:3]
    executable = str(Path(sys.executable).resolve())
    assert freeze["runtime"]["executable"] == executable
    assert executable in freeze["runtime"]["files"] and len(freeze["runtime"]["files"]) >= 2
    actual = {"source": {n: ident(source/n) for n in FILES},
              "runtime": {p: ident(Path(p)) for p in freeze["runtime"]["files"]}}
    assert actual["source"] == freeze["files"] and actual["runtime"] == freeze["runtime"]["files"]
    return actual

def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, default=str, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())

def show(value):
    if type(value) is float:
        return {"type": "float", "hex": value.hex()}
    if type(value) in (tuple, list):
        return {"type": type(value).__name__, "items": [show(x) for x in value]}
    return {"type": type(value).__name__, "value": value}

def vectors():
    tiny, sub = float.fromhex("0x1p-80"), float.fromhex("0x0.0000000000001p-1022")
    step = float.fromhex("0x1p-44")
    assert F.from_float(tiny) == F(1, 1 << 80)
    assert F.from_float(sub) == F(1, 1 << 1074)
    assert F.from_float(step) == F(1, 1 << 44)
    return (
        ("unit", (1.0,)), ("leading_zero", (0.0, 1.0)), ("trailing_zero", (1.0, 0.0)),
        ("halves", (0.5, 0.5)), ("float_thirds", (float.fromhex("0x1.5555555555555p-2"),)*3),
        ("float_tenths", (float.fromhex("0x1.999999999999ap-4"),)*10),
        ("tiny_last", (1.0, tiny)), ("tiny_first", (tiny, 1.0)),
        ("subnormal_last", (1.0, sub)), ("subnormal_first", (sub, 1.0)),
        ("internal_zeros", (0.0, 0.25, 0.0, 0.75)), ("tiny_middle", (0.5, tiny, 0.5)),
        ("boundary_tie", (0.125, 0.375, 0.5)), ("mass_low", (0.5, 0.5-step)),
        ("mass_high", (0.5, 0.5+step)),
        ("mixed_extremes", (float.fromhex("0x1p-1022"), sub, 1.0)),
        ("complement", (float.fromhex("0x1.fffffffffffffp-1"), float.fromhex("0x1p-53"))))

def ref_choose(cdf, cell, grid):
    u = F(2*cell+1, 2*grid)
    for i, upper in enumerate(cdf):
        WORK["reference_comparisons"] += 1
        if u < upper:
            return i
    raise AssertionError("normalized reference has no category")

def ref_boundary(cdf, grid):
    WORK["binary_counts"] += 1
    lo, hi = 0, grid
    while lo < hi:
        WORK["binary_iterations"] += 1
        middle = (lo+hi)//2
        if F(2*middle+1, 2*grid) < cdf:
            lo = middle+1
        else:
            hi = middle
    return lo

class Recorder:
    def __init__(self, streams):
        self.streams, self.checks, self.names = streams, 0, set()

    def emit(self, group, value):
        stream = self.streams[group]
        stream.write(json.dumps(value, sort_keys=True, default=str, allow_nan=False)+"\n")
        stream.flush()

    def check(self, name, actual, expected):
        assert name not in self.names
        self.names.add(name); self.checks += 1
        passed = actual == expected
        self.emit("checks", dict(name=name, actual=actual, expected=expected, passed=passed))
        assert passed, name

def outcome(function):
    try:
        return ("returned", function()), None
    except Exception as exc:
        return ("raised", type(exc).__name__, str(exc)), traceback.format_exc()

def check_cell(module, compiled, cell, expected, record, tag, profile):
    WORK["selector_calls"] += 1; WORK["cells"] += 1
    actual, trace = outcome(lambda: module.select_cell(compiled, cell))
    record.emit("cells", dict(profile=profile, tag=tag, cell=show(cell),
                             actual=actual, expected=expected, exception_traceback=trace))
    record.check(profile+"/cell/"+tag, actual, expected)

def accepted_profiles(module, record):
    fixture = None
    for name, probabilities in vectors():
        raw = tuple(F.from_float(x) for x in probabilities)
        total = sum(raw); normalized = tuple(x/total for x in raw)
        cdf, partial = [], F(0)
        for p in normalized:
            partial += p; cdf.append(partial)
        for grid in GRIDS:
            WORK["compile_calls"] += 1
            compiled = module.compile_midpoint(probabilities, grid)
            WORK["profiles"] += 1
            profile = name+"/"+str(grid)
            if grid <= 256:
                choices = [ref_choose(cdf, cell, grid) for cell in range(grid)]
                expected_counts = tuple(choices.count(i) for i in range(len(raw)))
                boundaries, subtotal = [], 0
                for count in expected_counts:
                    subtotal += count; boundaries.append(subtotal)
            else:
                boundaries = [ref_boundary(x, grid) for x in cdf]
                expected_counts = tuple(b-a for a, b in zip((0, *boundaries[:-1]), boundaries))
                choices = None
            counts = compiled["counts"]; exponent = compiled["common_denominator_exponent"]
            errors = tuple(F(b, grid)-p for b, p in zip(compiled["boundaries"], cdf))
            tv = sum(abs(F(n, grid)-p) for n, p in zip(counts, normalized))/2
            saved = dict(compiled); saved["mass"] = tuple(x.hex() for x in compiled["mass"])
            record.emit("profiles", dict(profile=profile, input=show(probabilities), compiled=saved,
                exact_input_total=total, expected_counts=expected_counts, expected_boundaries=boundaries,
                cdf_errors=errors, tv=tv, tv_bound=F(len(raw)-1, 2*grid)))
            for i, p in enumerate(normalized):
                WORK["nodes"] += 1
                record.emit("nodes", dict(profile=profile, index=i, raw_probability=raw[i],
                    normalized_probability=p, normalized_cdf=cdf[i], weight=compiled["weights"][i],
                    count=counts[i], reference_count=expected_counts[i],
                    boundary=compiled["boundaries"][i], reference_boundary=boundaries[i],
                    q=F(counts[i], grid), probability_error=F(counts[i], grid)-p,
                    cdf_error=errors[i], mass_hex=compiled["mass"][i].hex(),
                    positive_p_zero_q=compiled["positive_p_zero_q"][i]))
            record.check(profile+"/schema_grid", (compiled["schema"], compiled["grid_size"]),
                         ("hepta.exact-midpoint.binary64-ratio.v1", grid))
            record.check(profile+"/counts", counts, expected_counts)
            record.check(profile+"/total_cells", sum(counts), grid)
            record.check(profile+"/boundaries", compiled["boundaries"], tuple(boundaries))
            record.check(profile+"/decode", (compiled["input_hex"], tuple(F(w, 1 << exponent) for w in compiled["weights"])),
                         (tuple(x.hex() for x in probabilities), raw))
            record.check(profile+"/input_mass", F(compiled["total_weight"], 1 << exponent), total)
            record.check(profile+"/zero_support", all(p != 0 or n == 0 for p, n in zip(raw, counts)), True)
            record.check(profile+"/zero_q_flags", compiled["positive_p_zero_q"],
                         tuple(p > 0 and n == 0 for p, n in zip(raw, expected_counts)))
            record.check(profile+"/float_mass", tuple(F.from_float(x) for x in compiled["mass"]),
                         tuple(F(n, grid) for n in expected_counts))
            record.check(profile+"/cdf_bound", all(abs(x) <= F(1, 2*grid) for x in errors), True)
            record.check(profile+"/tv_bound", tv <= F(len(raw)-1, 2*grid), True)
            if choices is not None:
                for cell, expected in enumerate(choices):
                    check_cell(module, compiled, cell, ("returned", expected), record, str(cell), profile)
            else:
                queries = [("zero", 0), ("last", grid-1)]
                for i, boundary in enumerate(boundaries):
                    queries += [(str(i)+"/left", boundary-1), (str(i)+"/right", boundary)]
                for tag, cell in queries:
                    expected = (("returned", ref_choose(cdf, cell, grid)) if 0 <= cell < grid else
                                ("raised", "ValueError", "cell_range"))
                    check_cell(module, compiled, cell, expected, record, tag, profile)
            if name == "halves" and grid == 4:
                fixture = compiled
    return fixture

def rejected_inputs(module, fixture, record):
    bad = (
        ("empty", (), 16, "probability_layout"),
        ("eleven_classes", (1.0,)+(0.0,)*10, 16, "probability_layout"),
        ("scalar_container", 1.0, 16, "probability_layout"),
        ("integer_probability", (1,), 16, "probability_value"),
        ("boolean_probability", (True,), 16, "probability_value"),
        ("nan", (float("nan"),), 16, "probability_value"),
        ("infinity", (float("inf"),), 16, "probability_value"),
        ("negative", (-0.25, 1.0), 16, "probability_value"),
        ("above_one", (1.25,), 16, "probability_value"),
        ("zero_mass", (0.0, 0.0), 16, "zero_mass"),
        ("total_low", (0.4, 0.4), 16, "probability_total"),
        ("total_high", (0.6, 0.6), 16, "probability_total"),
        ("grid_zero", (1.0,), 0, "grid_size"),
        ("grid_three", (1.0,), 3, "grid_size"),
        ("grid_too_large", (1.0,), 1 << 53, "grid_size"),
        ("grid_boolean", (1.0,), True, "grid_size"),
        ("grid_float", (1.0,), 4.0, "grid_size"))
    for name, probabilities, grid, code in bad:
        WORK["compile_calls"] += 1; WORK["rejections"] += 1
        actual, trace = outcome(lambda: module.compile_midpoint(probabilities, grid))
        if actual[0] == "returned":
            actual = ("returned", repr(actual[1]))
        expected = ("raised", "ValueError", code)
        record.emit("rejections", dict(name=name, probability=show(probabilities), grid=show(grid),
                                      actual=actual, expected=expected, exception_traceback=trace))
        record.check("compile_rejection/"+name, actual, expected)
    assert fixture is not None and fixture["grid_size"] == 4
    for name, cell in (("negative", -1), ("upper_bound", 4), ("boolean", True), ("float", 0.0)):
        WORK["selector_calls"] += 1; WORK["rejections"] += 1
        actual, trace = outcome(lambda: module.select_cell(fixture, cell))
        expected = ("raised", "ValueError", "cell_range")
        record.emit("rejections", dict(name="cell/"+name, cell=show(cell), actual=actual,
                                      expected=expected, exception_traceback=trace))
        record.check("cell_rejection/"+name, actual, expected)

def main():
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True); parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    source, out = Path(__file__).resolve().parent, Path(args.output).resolve()
    assert re.fullmatch("[0-9a-f]{40}", args.publication)
    assert not (out == source or out in source.parents or source in out.parents)
    out.mkdir(parents=True, exist_ok=False)
    streams, before, after, record, failure = {}, None, None, None, None
    try:
        freeze_identity = ident(source/"SOURCE_FREEZE.json")
        freeze = json.loads((source/"SOURCE_FREEZE.json").read_text())
        before = observe(source, freeze)
        write(out/"START.json", dict(publication=args.publication, freeze=freeze_identity,
                                     plan=PLAN, identity_before=before))
        sys.path.insert(0, str(source))
        import exact_midpoint
        for name in ("profiles", "nodes", "cells", "rejections", "checks"):
            streams[name] = (out/(name+".jsonl")).open("x", encoding="utf-8")
        record = Recorder(streams)
        fixture = accepted_profiles(exact_midpoint, record)
        rejected_inputs(exact_midpoint, fixture, record)
        assert record.checks == PLAN["checks"]
        for key in ("profiles", "nodes", "compile_calls", "selector_calls", "binary_counts"):
            assert WORK[key] == PLAN[key], key
        assert WORK["cells"] == PLAN["cell_queries"] and WORK["rejections"] == 21
        assert WORK["binary_iterations"] <= PLAN["binary_iterations_upper_bound"]
        assert WORK["reference_comparisons"] <= PLAN["reference_comparisons_upper_bound"]
    except BaseException:
        failure = traceback.format_exc()
    if before is not None:
        try:
            after = observe(source, freeze)
            assert before == after and ident(source/"SOURCE_FREEZE.json") == freeze_identity
        except BaseException:
            failure = (failure or "")+traceback.format_exc()
    for stream in streams.values():
        try:
            stream.flush(); os.fsync(stream.fileno()); stream.close()
        except BaseException:
            failure = (failure or "")+traceback.format_exc()
    result = dict(passed=failure is None, plan=PLAN, observed=WORK,
        checks=0 if record is None else record.checks, identity_after=after,
        identity_before_after_equal=before is not None and before == after,
        main_to_result_ns=time.perf_counter_ns()-start, cpu_to_result_ns=time.process_time_ns()-cpu,
        timing_scope="gates, component, exact reference and IO; excludes final RESULT/MANIFEST and interpreter startup",
        model_calls=0, random_draws=0, torch_imported="torch" in sys.modules,
        process_scope="direct supervisor-owned process; no Popen, Owner or ECHILD claim")
    if failure is not None:
        write(out/"FAILED.json", {"traceback": failure})
        sys.stderr.write(failure); sys.stderr.flush()
    write(out/"RESULT.json", result)
    write(out/"MANIFEST.json", {p.name: ident(p) for p in sorted(out.iterdir()) if p.is_file()})
    print(json.dumps({"passed": result["passed"], "profiles": WORK["profiles"],
                      "checks": result["checks"]}), flush=True)
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
