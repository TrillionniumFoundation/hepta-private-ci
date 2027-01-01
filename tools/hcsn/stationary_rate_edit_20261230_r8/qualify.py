"""One frozen stationary-rate inverse qualification; run only via the owned wrapper."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import zlib

HERE = Path(__file__).resolve().parent
REQUEST_ID = "hcsn-stationary-rate-r8-20261230-v1"
CORE_SHA = "d5e8992422d0bdad726da7334942d332e6c18a6326fd8fd2a5fd2bc3b7e9bfcc"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
TARGET_RATE, TARGET_MEAN = F(1, 2), F(9, 5)
INITIAL_BRACKET = (F(-6059, 9000), F(-2441, 9000))
RATE64, RATE32 = F(1, 10**10), F(1, 10**7)
SMALL_ERROR, DERIVATIVE_ERROR = F(1, 10**12), F(1, 10**10)
WORKER_BYTES = 768*1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def digest(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            state.update(block)
    return state.hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(wire(value), handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def snapshot(root, manifest_path, expected_hash, source_commit):
    require(digest(manifest_path) == expected_hash, "Frozen manifest identity changed")
    manifest = json.loads(Path(manifest_path).read_text())
    require(manifest["request_id"] == REQUEST_ID
            and manifest["science_commit"] == source_commit, "Frozen execution identity mismatch")
    actual = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and row["path"] not in actual, "Unsafe or duplicate source path")
        path = root/relative
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
                "Missing or redirected frozen source")
        actual[row["path"]] = digest(path)
        require(actual[row["path"]] == row["sha256"] and path.stat().st_size == row["bytes"],
                "Frozen source bytes differ: "+row["path"])
    require(digest(HERE/"rate_core.py") == CORE_SHA, "Independent core pin mismatch")
    return actual


class Journal:
    def __init__(self, path):
        self.raw = Path(path).open("xb")
        self.stream = gzip.GzipFile(filename="", mode="wb", fileobj=self.raw,
                                    compresslevel=6, mtime=0)
        self.events = 0

    def append(self, kind, record):
        if kind == "solve_started":
            record = dict(record)
            c = F(record["c"])
            record.update(exact_initial_r=str(-1/c), exact_initial_z=str(1/c**2))
        item = dict(sequence=self.events, kind=kind, record=wire(record))
        self.stream.write((json.dumps(item, separators=(",", ":"), allow_nan=False)+"\n").encode())
        self.stream.flush(zlib.Z_SYNC_FLUSH)
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.events += 1

    def close(self):
        self.stream.close()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.raw.close()


def numeric_admission(row):
    require(row["numerical_mean_error"] <= SMALL_ERROR
            and row["numerical_derivative_x_error"] <= SMALL_ERROR
            and row["numerical_derivative_c_error"] <= DERIVATIVE_ERROR
            and row["numerical_derivative_xc_error"] <= DERIVATIVE_ERROR,
            "Fixed numerical moment or derivative error gate failed")
    require(row["ideal_derivative_c_interval"][0] > 0, "Positive ideal derivative not separated")


def target_error(row):
    return max(abs(endpoint-TARGET_RATE) for endpoint in row["ideal_rate_interval"])


def next_candidate(proposed, bracket, seen):
    def allowed(value):
        return (math.isfinite(value) and bracket[0] < F(value) < bracket[1]
                and F(-7, 10) <= F(value) <= F(-1, 4) and value.hex() not in seen)
    try:
        value = float(proposed)
    except (OverflowError, ValueError):
        value = math.nan
    method = "Newton_center_then_binary64"
    if not allowed(value):
        value = float((bracket[0]+bracket[1])/2)
        method = "bracket_midpoint_then_binary64"
    require(allowed(value), "No new binary64 interior point under the fixed proposal rule")
    return value, method


def execute(args):
    output, root = Path(args.output).resolve(), Path(args.root).resolve()
    require(not output.exists(), "A new scientific output directory is required")
    output.mkdir(parents=True)
    began = time.perf_counter()
    result = dict(schema="hepta.hcsn.stationary-rate-edit.qualification.v1",
        execution_id=args.execution_id, source_commit=args.source_commit,
        utc=datetime.now(timezone.utc).isoformat(), accepted=False, status="preflight",
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        checks={}, constant_queries=[], invalid_inputs=[], root_iterations=[],
        field_preparation_attempts={"constant": 0, "financial": 0},
        normal_solve_attempts=0, normal_query_attempts=0,
        new_raw_HX_evaluations=0, new_field_jet_calls=0, new_stochastic_paths=0,
        new_lp_solves=0, original_unknown_request_resubmissions=0,
        target_rate=TARGET_RATE, target_mean=TARGET_MEAN, initial_bracket=INITIAL_BRACKET)
    budget, journal, before = None, None, None
    core, raw, final_c, final_row = None, None, None, None
    def persist():
        save(output/"RESULTS.json", result)
    def terminated(signum, frame):
        raise TimeoutError("Owned worker termination signal "+str(signum))
    for name in ("SIGTERM", "SIGXCPU", "SIGXFSZ"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), terminated)
    try:
        require(args.execution_id == REQUEST_ID and len(args.source_commit) == 40
                and all(c in "0123456789abcdef" for c in args.source_commit), "Execution identity")
        require(sys.platform == "linux" and sys.implementation.name == "cpython"
                and sys.version_info[:2] in ((3, 12), (3, 13), (3, 14))
                and not sys.flags.optimize, "Frozen Python runtime contract")
        require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
                and sys.float_info.max_exp == 1024, "Binary64 environment required")
        handshake = json.loads(Path(args.handshake).read_text())
        require(handshake["request_id"] == REQUEST_ID
                and handshake["manifest_sha256"] == args.manifest_sha256
                and handshake["worker"]["identity"]["pid"] == os.getpid()
                and handshake["worker"]["identity"]["pgid"] == os.getpgrp()
                and handshake["worker"]["parent_pid"] == os.getppid()
                and list(resource.getrlimit(resource.RLIMIT_AS)) == [WORKER_BYTES]*2
                and sorted(os.sched_getaffinity(0)) == [handshake["logical_cpu"]],
                "Owned resource handshake absent or different")
        result["resource_handshake_sha256"] = digest(args.handshake)
        before = snapshot(root, Path(args.manifest), args.manifest_sha256, args.source_commit)
        result["source_sha256_before"] = before
        result["manifest_sha256"] = args.manifest_sha256
        require(digest(args.field) == FIELD_SHA, "Frozen input field changed")
        raw = Path(args.field).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == FIELD_SHA, "Input changed while reading")
        result["field_sha256"] = FIELD_SHA
        result["environment"] = dict(python=sys.version, implementation=sys.implementation.name,
            platform=platform.platform(), byteorder=sys.byteorder, float_mant_dig=53)
        spec = importlib.util.spec_from_file_location("hcsn_r8_frozen_rate_core", HERE/"rate_core.py")
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        journal = Journal(output/"STEP_EVENTS.jsonl.gz")
        budget = core.Budget(seconds=180, hook=journal.append)
        result["preflight_seconds"] = time.perf_counter()-began
        result["checks"]["source_and_resource_preflight"] = True
        result["status"] = "constant_baseline"
        persist()
        result["field_preparation_attempts"]["constant"] += 1
        constant = core.constant_field(budget)
        result["normal_solve_attempts"] += 1
        solution = core.solve(constant, F(-1, 2), budget)
        exact_steps = all(step["r"] == (F(2),)+(F(0),)*32
            and step["z"] == (F(4),)+(F(0),)*32
            and all(v == 0 for v in step["residual_r"]+step["residual_z"])
            and step["r_error"] == step["z_error"] == 0 for step in solution["steps"])
        require(exact_steps and len(solution["steps"]) == 64, "Constant exact-step baseline failed")
        for x in (F(0), F(1, 2), F(17, 20), F(16)):
            result["normal_query_attempts"] += 1
            row = core.query(solution, x)
            result["constant_queries"].append(row)
            require((row["mean"], row["derivative_c"], row["derivative_x"], row["derivative_xc"])
                    == (2*x, 4*x, F(2), F(4)), "Constant moment/derivative baseline failed")
            require(row["ideal_mean_interval"] == (2*x, 2*x)
                    and row["ideal_derivative_c_interval"] == (4*x, 4*x)
                    and row["ideal_derivative_x_interval"] == (F(2), F(2))
                    and row["ideal_derivative_xc_interval"] == (F(4), F(4)),
                    "Constant exact enclosure failed")
            persist()
        result["checks"]["constant_exact_baseline"] = True
        invalid = [("c:"+label, lambda v=v: core.solve(constant, v, budget))
                   for label, v in (("False", False), ("complex", complex(-.5, 0)),
                                    ("-.9", -.9), ("0", 0), ("nan", math.nan), ("-.2", -.2))]
        invalid += [("x:"+label, lambda v=v: core.query(solution, v))
                    for label, v in (("True", True), ("complex", complex(.5, 0)),
                                     ("-1", -1), ("17", 17), ("nan", math.nan))]
        invalid.append(("FIELD:bad_SHA", lambda: core.financial_field(b"invalid frozen field", budget)))
        for label, call in invalid:
            counts, runs = dict(budget.counts), len(budget.runs)
            entry = dict(input=label, before_counts=counts, rejected=False)
            result["invalid_inputs"].append(entry)
            try:
                call()
            except (ValueError, TypeError, OverflowError) as error:
                entry.update(rejected=True, error_type=type(error).__name__, error=str(error))
            entry["after_counts"] = dict(budget.counts)
            entry["counts_unchanged"] = counts == budget.counts and runs == len(budget.runs)
            persist()
            require(entry["rejected"] and entry["counts_unchanged"],
                    "Illegal input was admitted or changed scientific counts: "+label)
        result["checks"]["twelve_rejections_before_counts"] = len(result["invalid_inputs"]) == 12
        result["status"] = "financial_root"
        result["field_preparation_attempts"]["financial"] += 1
        financial = core.financial_field(raw, budget)
        bracket, seen = list(INITIAL_BRACKET), set()
        candidate, proposal = next_candidate((bracket[0]+bracket[1])/2, bracket, seen)
        proposal = "initial_bracket_midpoint_then_binary64"
        for index in range(8):
            exact_c = F(candidate)
            require(bracket[0] < exact_c < bracket[1], "Stored candidate left current bracket")
            seen.add(candidate.hex())
            item = dict(index=index, c=exact_c, binary64_hex=candidate.hex(), proposal=proposal,
                        bracket_before=tuple(bracket), status="started", counts_before=dict(budget.counts))
            result["root_iterations"].append(item)
            persist()
            result["normal_solve_attempts"] += 1
            solution = core.solve(financial, candidate, budget)
            result["normal_query_attempts"] += 1
            row = core.query(solution, core.RESET)
            item.update(query=row, counts_after=dict(budget.counts), status="queried",
                        ideal_rate_target_error=target_error(row))
            persist()
            numeric_admission(row)
            item["numerical_error_gate"] = True
            if target_error(row) <= RATE64:
                item["accepted_for_f64"] = True
                final_c, final_row = candidate, row
                persist()
                break
            mean_lo, mean_hi = row["ideal_mean_interval"]
            if mean_hi < TARGET_MEAN:
                bracket[0], action = exact_c, "raise_lower_endpoint"
            elif mean_lo > TARGET_MEAN:
                bracket[1], action = exact_c, "lower_upper_endpoint"
            else:
                action = "no_sign_separation"
            item.update(bracket_after=tuple(bracket), interval_sign_action=action)
            require(bracket[0] < bracket[1], "Lost unique-root bracket")
            persist()
            if index < 7:
                dc_lo, dc_hi = row["ideal_derivative_c_interval"]
                newton = exact_c-((mean_lo+mean_hi)/2-TARGET_MEAN)/((dc_lo+dc_hi)/2)
                candidate, proposal = next_candidate(newton, bracket, seen)
        require(final_row is not None, "Eight-query root budget exhausted without target admission")
        data64 = struct.pack("<d", final_c)
        (output/"TAIL_DRIFT_F64.bin").write_bytes(data64)
        stored64 = struct.unpack("<d", (output/"TAIL_DRIFT_F64.bin").read_bytes())[0]
        require(F(stored64) == final_row["c"] and stored64.hex() == final_c.hex(),
                "Written F64 is not the last qualified exact input")
        result["f64_field"] = dict(file="TAIL_DRIFT_F64.bin", bytes_hex=data64.hex(),
            sha256=hashlib.sha256(data64).hexdigest(), c=F(stored64),
            binary64_hex=stored64.hex(), ideal_rate_interval=final_row["ideal_rate_interval"],
            ideal_target_error=target_error(final_row), repeated_solve=False)
        result["checks"]["f64_written_target"] = True
        result["status"] = "f32_write_qualification"
        data32 = struct.pack("<f", stored64)
        (output/"TAIL_DRIFT_F32.bin").write_bytes(data32)
        stored32 = struct.unpack("<f", (output/"TAIL_DRIFT_F32.bin").read_bytes())[0]
        result["f32_field"] = dict(file="TAIL_DRIFT_F32.bin", bytes_hex=data32.hex(),
            sha256=hashlib.sha256(data32).hexdigest(), c=F(stored32),
            binary64_carrier_hex=stored32.hex(), qualified=False)
        persist()
        result["normal_solve_attempts"] += 1
        solution32 = core.solve(financial, stored32, budget)
        result["normal_query_attempts"] += 1
        row32 = core.query(solution32, core.RESET)
        result["f32_field"].update(query=row32, ideal_target_error=target_error(row32))
        persist()
        numeric_admission(row32)
        require(target_error(row32) <= RATE32, "Stored F32 target gate failed")
        result["f32_field"]["qualified"] = True
        result["checks"]["f32_written_target"] = True
        result["status"] = "scientific_checks_completed"
    except BaseException as error:
        result.update(status="failed", failure=dict(type=type(error).__name__, message=str(error),
                                                   traceback=traceback.format_exc()))
    finally:
        result["accepted"] = False
        if budget is not None:
            result["budget"] = dict(limits=core.LIMITS, counts=dict(budget.counts),
                runs=budget.runs, rejections=budget.rejections, seconds_limit=budget.seconds,
                elapsed_seconds=time.perf_counter()-budget.started)
            save(output/"LAST_PROGRESS.json", core.wire(budget.progress))
        if journal is not None:
            try:
                journal.close()
                result["journal"] = dict(events=journal.events, closed=True,
                    bytes=(output/"STEP_EVENTS.jsonl.gz").stat().st_size,
                    sha256=digest(output/"STEP_EVENTS.jsonl.gz"))
            except BaseException as error:
                result["journal"] = dict(events=journal.events, closed=False,
                    error=type(error).__name__+": "+str(error))
                result["status"] = "failed"
        try:
            after = snapshot(root, Path(args.manifest), args.manifest_sha256, args.source_commit)
            result["source_sha256_after"] = after
            result["checks"]["source_identity_before_after"] = before is not None and after == before
            result["checks"]["input_field_identity_after"] = digest(args.field) == FIELD_SHA
        except BaseException as error:
            result["checks"]["source_identity_before_after"] = False
            result["final_source_error"] = type(error).__name__+": "+str(error)
        if budget is not None:
            result["scientific_seconds_through_final_checks"] = time.perf_counter()-budget.started
            result["checks"]["scientific_180_seconds"] = result["scientific_seconds_through_final_checks"] <= 180
        expected = ("source_and_resource_preflight", "constant_exact_baseline",
            "twelve_rejections_before_counts", "f64_written_target", "f32_written_target",
            "source_identity_before_after", "input_field_identity_after", "scientific_180_seconds")
        result["accepted"] = (result["status"] == "scientific_checks_completed"
            and all(result["checks"].get(k) is True for k in expected)
            and result.get("journal", {}).get("closed") is True)
        result["status"] = "completed" if result["accepted"] else "failed"
        result["worker_observed_seconds"] = time.perf_counter()-began
        result["worker_rusage"] = dict(user_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            system_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            maximum_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
        persist()
        save(output/"SUMMARY.json", {k: result.get(k) for k in ("schema", "execution_id",
            "source_commit", "accepted", "status", "checks", "failure", "budget",
            "f64_field", "f32_field", "scientific_seconds_through_final_checks")})
        print(json.dumps(wire({k: result.get(k) for k in ("execution_id", "accepted", "status",
            "checks", "failure", "normal_solve_attempts", "normal_query_attempts")}), allow_nan=False))
    return 0 if result["accepted"] else 1


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "field", "manifest", "manifest-sha256", "handshake", "output",
                 "source-commit", "execution-id"):
        parser.add_argument("--"+name, required=True)
    return execute(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
