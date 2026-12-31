"""One SOURCE_ONLY finite arithmetic qualification; requires separate approval."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

H = "bernoulli_uniform_mixture_q16_hull"
J = "joint_declared_parameter_hulls"
I = "intersect_declared_q16_hulls"
METHODS = {H, J, I}

def need(value, message):
    if not value:
        raise RuntimeError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_bound(path, maximum):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink(), "regular input")
    need(before.st_size <= maximum, "input byte cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        held = os.fstat(stream.fileno())
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    named = path.lstat()
    def identity(row):
        return row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns
    need(identity(before) == identity(held) == identity(after) == identity(named), "input changed")
    need(len(raw) == before.st_size <= maximum, "complete input")
    return raw

def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
    need(len(raw) <= 1048576, "small output cap")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)

def decode_wire(value, depth=0):
    need(depth <= 5, "wire depth")
    if type(value) is list:
        return [decode_wire(item, depth + 1) for item in value]
    if type(value) is dict and "wire_type" in value:
        if value["wire_type"] == "tuple":
            need(set(value) == {"wire_type", "items"} and type(value["items"]) is list,
                 "wire tuple fields")
            return tuple(decode_wire(item, depth + 1) for item in value["items"])
        if value["wire_type"] == "exact_int":
            need(set(value) == {"wire_type", "decimal"} and type(value["decimal"]) is str
                 and len(value["decimal"]) <= 24, "wire exact integer fields")
            answer = int(value["decimal"])
            need(str(answer) == value["decimal"], "canonical exact integer")
            return answer
        raise ValueError("unknown transport kind")
    if type(value) is dict:
        return {key: decode_wire(item, depth + 1) for key, item in value.items()}
    return value

def module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, "module specification")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def timeout_signal(signum, frame):
    raise TimeoutError("qualification work deadline")

def reject_external_actions(event, args):
    if event in {"subprocess.Popen", "os.system", "os.fork", "os.forkpty",
                 "os.posix_spawn", "socket.__new__", "socket.connect", "ctypes.dlopen"}:
        raise RuntimeError("qualification forbids external action: " + event)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    start = time.monotonic()
    plan_raw = read_bound(args.plan, 65536)
    need(pin(plan_raw)["sha256"] == args.plan_sha256, "plan SHA")
    plan = json.loads(plan_raw)
    root = Path(args.plan).resolve().parent
    need(Path(__file__).resolve() == root / "qualify_labeled_mixture_v1.py", "qualifier location")
    need(plan["schema"] == "a053.labeled-mixture.qualification-plan.v1", "plan schema")
    output = Path(plan["child_output"])
    need(output == root / "first_run_v1" / "child" and not output.exists(),
         "fresh exact child output")
    limits = plan["limits"]
    need(limits["child_work_seconds"] == 42 and limits["child_wall_seconds"] == 45
         and limits["child_as_bytes"] == 536870912 and limits["child_cpu_seconds"] == [30,35]
         and limits["file_bytes"] == 1048576, "exact limits")
    output.mkdir(mode=0o700)
    work_deadline = start + 42
    normal_deadline = start + 45
    signal.signal(signal.SIGALRM, timeout_signal)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, work_deadline - time.monotonic()))
    phase = "input_seal"
    failure = None
    before, after, output_pins, original_records = {}, {}, {}, []
    counts = {"public_calls": 0, "positive_records": 0, "expected_rejections": 0,
              "candidate_imports": 0, "reference_imports": 0, "reference_records": 0}
    reference_summary = None
    resources = {"as": list(resource.getrlimit(resource.RLIMIT_AS)),
                 "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                 "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                 "affinity": sorted(os.sched_getaffinity(0))}
    try:
        need(resources["as"] == [536870912] * 2 and resources["cpu"] == [30,35]
             and resources["fsize"] == [1048576] * 2 and len(resources["affinity"]) == 1,
             "actual child limits")
        for name, expected in plan["inputs"].items():
            need(pin(read_bound(root / name, expected["bytes"])) == expected, "before pin " + name)
            before[name] = expected
        input_raw = read_bound(root / "QUALIFICATION_INPUTS_V1.json", 65536)
        document = json.loads(input_raw)
        cases = document["cases"]
        need(len(cases) == 56 and len({row["id"] for row in cases}) == 56,
             "fixed record identities")
        need(document["expected"] == plan["expected"], "fixed expected counts")
        write_json(output / "INPUT_SEAL.json",
                   {"attempt": plan["attempt"], "plan_pin": pin(plan_raw),
                    "input_pins_before": before, "inputs_pin": pin(input_raw),
                    "candidate_imports": 0, "reference_imports": 0,
                    "author_constructed_counts_only": True})
        sys.addaudithook(reject_external_actions)
        phase = "candidate_records"
        counts["candidate_imports"] += 1
        candidate = module_from_path("a053_labeled_candidate_v1",
                                    root / "candidate/bernoulli_uniform_mixture_q16_v1.py")
        need((candidate.Q, candidate.MAX_COUNT, candidate.ALPHA_BITS,
              candidate.MAX_INTEGER_BITS, candidate.MAX_GRID_EVALUATIONS)
             == (65536,4096,64,70000,80), "candidate constants")
        destination = output / "CANDIDATE_RECORDS.original.jsonl"
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        written = 0
        with os.fdopen(fd, "wb") as stream:
            for row in cases:
                need(time.monotonic() < work_deadline, "candidate pre-call deadline")
                need(row["method"] in METHODS, "fixed public method")
                call_args = decode_wire(row["args"])
                counts["public_calls"] += 1
                try:
                    value = getattr(candidate, row["method"])(*call_args)
                    original = {"id": row["id"], "method": row["method"],
                                "input_wire": row["args"], "ok": True, "result": value, "error": None}
                except Exception as exc:
                    original = {"id": row["id"], "method": row["method"],
                                "input_wire": row["args"], "ok": False, "result": None,
                                "error": {"type": type(exc).__name__, "message": str(exc)}}
                raw = (json.dumps(original, sort_keys=True, separators=(",", ":")) + "\n").encode()
                written += len(raw)
                need(written <= 262144, "candidate record aggregate cap")
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                original_records.append(original)
                need(original["ok"] is row["expect"]["ok"], "unexpected candidate outcome " + row["id"])
                if original["ok"]:
                    counts["positive_records"] += 1
                else:
                    need(original["error"] == {"type": row["expect"]["type"],
                         "message": row["expect"]["message"]}, "unexpected candidate rejection " + row["id"])
                    counts["expected_rejections"] += 1
        output_pins["CANDIDATE_RECORDS.original.jsonl"] = pin(read_bound(destination, 262144))
        phase = "candidate_sealed"
        output_pins["CANDIDATE_SEAL.json"] = write_json(output / "CANDIDATE_SEAL.json",
            {"attempt": plan["attempt"], "counts": dict(counts),
             "records_pin": output_pins["CANDIDATE_RECORDS.original.jsonl"],
             "reference_imports": 0, "reference_calls": 0,
             "elapsed_seconds": time.monotonic() - start})
        phase = "independent_reference"
        sealed = read_bound(destination, 262144)
        need(pin(sealed) == output_pins["CANDIDATE_RECORDS.original.jsonl"], "candidate seal unchanged")
        restored = [json.loads(line) for line in sealed.splitlines()]
        need(restored == original_records and len(restored) == 56, "sealed original records")
        counts["reference_imports"] += 1
        reference_module = module_from_path("a053_labeled_reference_v1",
                                           root / "independent_endpoint_reference_v1.py")
        reference = reference_module.Reference()
        reference_path = output / "REFERENCE_RECORDS.original.jsonl"
        fd = os.open(reference_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        written = 0
        with os.fdopen(fd, "wb") as stream:
            for row, original in zip(cases, restored):
                need(time.monotonic() < work_deadline, "reference pre-call deadline")
                counts["reference_records"] += 1
                record = reference.check_record(row, original)
                raw = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
                written += len(raw)
                need(written <= 1048576, "reference aggregate cap")
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                need(record["passed"] is True, "independent reference failure " + row["id"])
        output_pins["REFERENCE_RECORDS.original.jsonl"] = pin(read_bound(reference_path, 1048576))
        reference_summary = reference.finish()
        output_pins["REFERENCE_SUMMARY.json"] = write_json(output / "REFERENCE_SUMMARY.json",
                                                           reference_summary)
        need(reference_summary["counts_match"] is True, "independent exact work counts")
        need(counts == {"public_calls": 56, "positive_records": 28, "expected_rejections": 28,
                        "candidate_imports": 1, "reference_imports": 1, "reference_records": 56},
             "actual fixed call counts")
        phase = "post_input_guards"
        for name, expected in plan["inputs"].items():
            need(pin(read_bound(root / name, expected["bytes"])) == expected, "after pin " + name)
            after[name] = expected
        need(before == after and read_bound(args.plan, 65536) == plan_raw, "all original inputs unchanged")
        need(time.monotonic() < work_deadline, "post-guard normal work deadline")
    except BaseException as exc:
        failure = {"phase": phase, "type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc(limit=12)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    recovery_errors = []
    for name in ("INPUT_SEAL.json", "CANDIDATE_RECORDS.original.jsonl", "CANDIDATE_SEAL.json",
                 "REFERENCE_RECORDS.original.jsonl", "REFERENCE_SUMMARY.json"):
        try:
            output_pins[name] = pin(read_bound(output / name, 1048576))
        except FileNotFoundError:
            output_pins.setdefault(name, {"missing": True})
        except BaseException as exc:
            recovery_errors.append({"name": name, "type": type(exc).__name__, "message": str(exc)})
    success = failure is None and not recovery_errors and time.monotonic() < normal_deadline
    result = {"schema": "a053.labeled-mixture.qualification-result.v1",
              "attempt": plan["attempt"], "success_before_final_store": success,
              "failure": failure, "phase": phase, "counts": counts, "resources": resources,
              "input_pins_before": before, "input_pins_after": after,
              "original_output_pins": output_pins, "recovery_errors": recovery_errors,
              "reference_summary": reference_summary,
              "elapsed_seconds": time.monotonic() - start,
              "author_constructed_counts_only": True, "actual_labeled_samples": None,
              "coverage_verified_from_data": False, "frequency_coverage_experiment": False,
              "MIB1_state_constructions": 0, "owner_calls": 0, "H_calls": 0,
              "model_calls": 0, "retry": 0}
    result_pin = write_json(output / "RESULT.json", result)
    final = {"attempt": plan["attempt"], "result_pin": result_pin,
             "success": success and time.monotonic() < normal_deadline,
             "after_result_seconds": time.monotonic() - start}
    write_json(output / "FINAL_EVENT.json", final)
    post_store_ok = time.monotonic() < normal_deadline
    print(json.dumps({"attempt": plan["attempt"], "success": final["success"] and post_store_ok,
                      "result_pin": result_pin, "public_calls": counts["public_calls"],
                      "reference_records": counts["reference_records"]}, separators=(",", ":")), flush=True)
    return 0 if final["success"] and post_store_ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
