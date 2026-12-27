"""One preregistered exact qualification; fresh output only, failure retained."""
import argparse
import dataclasses
import gzip
import hashlib
import json
import platform
from pathlib import Path
import sys
import time
import traceback
from datetime import datetime, timezone
from fractions import Fraction as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bounds as tested
import cases
import reference

SOURCES = ("bounds.py", "reference.py", "cases.py", "qualify.py",
           "PROTOCOL.json", "THEORY_ZH.md", "REFERENCE_PINS.json")


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def encode(value):
    if type(value) is F:
        return str(value)
    if dataclasses.is_dataclass(value):
        return encode(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def hashes(root):
    return {name: {"bytes": (root / name).stat().st_size,
                   "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()}
            for name in SOURCES}


def rejected(function, args, expected="ValueError"):
    try:
        function(*args)
    except Exception as error:
        require(type(error).__name__ == expected, "wrong rejection class")
        return {"type": type(error).__name__, "message": str(error)}
    raise AssertionError("invalid request returned a result")

def qualify(record, counters, progress):
    for coefficient, ratio, args in cases.grid():
        cap, error, tv, gamma, horizon = args
        progress["active"] = {"kind": "grid", "args": args}
        finite = tested.finite_error(*args)
        witness, good, bad, weight, steps = reference.good_bad(*args)
        require(finite.error == witness, "closed bound != literal good/bad recurrence")
        geometric = sum((row[3] for row in steps), F(0))
        weighted = sum((row[0] * row[3] for row in steps), F(0))
        require(0 <= finite.error <= cap * geometric, "finite range")
        require(finite.error <= finite.tighter_linear_upper <= finite.linear_upper,
                "linear comparison")
        require(finite.linear_upper == error * geometric + cap * tv * weighted,
                "independent linear sum")
        if horizon == 0 or gamma == 0:
            require(finite.error == error, "current-stage degeneration")
        if tv == 0:
            require(finite.error == error * geometric, "no transition mismatch")
        delta, floor = cap / 100, 2 * coefficient / 5
        if gamma == 1:
            infinite = rejected(tested.infinite_error, args)
            action = rejected(tested.action_bounds, (*args, delta, floor))
            counters["infinite_discount_rejections"] += 1
            counters["recurring_discount_rejections"] += 1
            oracle_infinite = None
        else:
            infinite = tested.infinite_error(*args)
            oracle_infinite = reference.good_bad_infinite(
                cap, error, tv, gamma, good, bad, weight)
            require((infinite.error, infinite.remaining_error) == oracle_infinite,
                    "closed infinite/remainder != independent Bellman witness")
            require(infinite.error == finite.error + infinite.remaining_error,
                    "finite plus remainder")
            require(0 <= infinite.remaining_error <= infinite.maximum_tail,
                    "model-error remainder range")
            require(infinite.error <= infinite.linear_upper, "infinite linear bound")
            action = tested.action_bounds(*args, delta, floor)
            require(action.finite_regret == delta + 2 * finite.error, "two model errors")
            require(action.tail_width == (cap - floor) * gamma ** (horizon + 1) / (1 - gamma),
                    "true value tail width")
            require(action.infinite_regret == action.finite_regret + action.tail_width,
                    "finite versus infinite action")
            require(action.recurring_regret == action.infinite_regret / (1 - gamma),
                    "one action versus recurring policy")
            counters["infinite_cases"] += 1
            counters["action_compositions"] += 1
        record({"kind": "grid", "lambda": coefficient, "error_ratio": ratio,
                "args": args, "finite": finite, "literal_value": witness,
                "literal_steps": steps, "literal_next": (good, bad, weight),
                "infinite": infinite, "oracle_infinite": oracle_infinite,
                "nominal_regret": delta, "true_stage_floor": floor, "action": action})
        counters["grid_cases"] += 1
        counters["literal_stage_updates"] += len(steps)

    for coefficient in cases.LAMBDA:
        cap = F(4, 5) + coefficient
        for ratio in cases.ACTION_RATIOS:
            error = cap * ratio
            progress["active"] = {"kind": "two_error", "cap": cap, "error": error}
            nominal, actual, choice, differences, regret = reference.two_error_actions(cap, error)
            bound = tested.finite_error(cap, error, F(0), F(0), 0)
            require(choice == 0 and max(differences) == error, "literal action assumptions")
            require(regret == 2 * bound.error and regret > bound.error,
                    "one model-error copy is insufficient")
            record({"kind": "two_error", "cap": cap, "error": error,
                    "nominal": nominal, "actual": actual, "choice": choice,
                    "differences": differences, "regret": regret, "bound": bound})
            counters["two_error_counterexamples"] += 1
    for gamma in (F(0), F(1, 2)):
        args = (F(0), F(0), F(1), gamma, 64)
        progress["active"] = {"kind": "zero_cap", "args": args}
        values = (tested.finite_error(*args), tested.infinite_error(*args),
                  tested.action_bounds(*args, F(0), F(0)))
        require(all(v == 0 for value in values
                    for v in dataclasses.asdict(value).values()), "zero cap")
        record({"kind": "zero_cap", "args": args, "values": values})
        counters["zero_cap_cases"] += 1
    for name, function, args, expected in cases.rejections():
        progress["active"] = {"kind": "rejection", "name": name, "args": args}
        outcome = rejected(getattr(tested, function), args, expected)
        record({"kind": "rejection", "name": name, "function": function,
                "args": args, "outcome": outcome})
        counters["input_or_resource_rejections"] += 1
    progress["active"] = None

def run(output):
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    start_wall, start_cpu = time.perf_counter_ns(), time.process_time_ns()
    result = {"schema": "hepta.model-error.qualification.v1", "status": "FAIL",
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "platform": platform.platform(),
              "D_E_reads": 0, "new_training": 0, "native_calls": 0, "owner_calls": 0}
    (output / "START.json").write_text(json.dumps(result, indent=2) + "\n")
    progress, counters = {}, {}
    before = None
    try:
        protocol_bytes = (root / "PROTOCOL.json").read_bytes()
        protocol = json.loads(protocol_bytes)
        manifest_bytes = (root / "SOURCE_MANIFEST_V1.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        before = hashes(root)
        require(set(manifest["source_files"]) == set(SOURCES), "exact scientific source set")
        require(before == manifest["source_files"], "frozen source identity")
        require(protocol["grid"] == {
            "lambda": list(map(str, cases.LAMBDA)),
            "cost_error_over_cap": list(map(str, cases.ERROR_RATIOS)),
            "transition_error": list(map(str, cases.TV)),
            "discount": list(map(str, cases.DISCOUNTS)),
            "horizon": list(cases.HORIZONS)}, "frozen grid identity")
        counters = {key: 0 for key in protocol["expected_completed_counts"]}
        (output / "PROTOCOL_AT_START.json").write_bytes(protocol_bytes)
        (output / "SOURCE_MANIFEST_AT_START.json").write_bytes(manifest_bytes)
        (output / "SOURCE_AT_START.json").write_text(json.dumps(before, indent=2) + "\n")
        result["protocol_sha256"] = hashlib.sha256(protocol_bytes).hexdigest()
        result["source_manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
        with gzip.GzipFile(filename=str(output / "CASE_RECORDS.jsonl.gz"),
                           mode="wb", mtime=0) as log:
            def record(value):
                log.write((json.dumps(encode(value), sort_keys=True,
                                      separators=(",", ":")) + "\n").encode())
                counters["record_rows"] += 1
            qualify(record, counters, progress)
        require(counters == protocol["expected_completed_counts"], "frozen case counts")
        result["status"] = "PASS"
    except BaseException as error:
        result["status"] = "FAIL"
        result["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc(), "progress": encode(progress)}
    finally:
        try:
            after = hashes(root)
            (output / "SOURCE_AT_END.json").write_text(json.dumps(after, indent=2) + "\n")
            result["sources_unchanged"] = before is not None and before == after
            result["source_manifest_sha256_at_end"] = hashlib.sha256(
                (root / "SOURCE_MANIFEST_V1.json").read_bytes()).hexdigest()
            result["manifest_unchanged"] = result["source_manifest_sha256_at_end"] == result.get("source_manifest_sha256")
            if not result["sources_unchanged"] or not result["manifest_unchanged"]:
                result["status"] = "FAIL"
                result["source_failure"] = "source identity unavailable or changed"
        except BaseException as error:
            result["status"] = "FAIL"
            result["source_failure"] = repr(error)
        result["completed_counts"] = counters
        result["wall_ns"] = time.perf_counter_ns() - start_wall
        result["cpu_ns"] = time.process_time_ns() - start_cpu
        result["finished_utc"] = datetime.now(timezone.utc).isoformat()
        result["artifacts"] = {
            p.name: {"bytes": p.stat().st_size,
                     "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(output.iterdir()) if p.is_file()}
        (output / "RESULT.json").write_text(json.dumps(encode(result), indent=2) + "\n")
    print(json.dumps({"status": result["status"], "completed_counts": counters}))
    return result["status"] == "PASS"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(0 if run(parser.parse_args().output) else 1)




