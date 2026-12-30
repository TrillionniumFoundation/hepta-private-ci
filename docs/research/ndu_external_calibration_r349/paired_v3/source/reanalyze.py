"""Unexecuted fixed R349 postprocess. Does not import original scientific code."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback

# The isolated interpreter may import only these separately pinned sibling files.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paired_bounds import (BoundInconsistency, KINDS, Meter, ROOTS, STATES,
                           analyze, interval, rational, wire)
from saved_inputs import (Saved, error_record, json_value, pin, read_regular, record_late,
                          verify_archive_after)


def canonical(value):
    return (json.dumps(wire(value), sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


class Output:
    def __init__(self, root, late):
        self.root, self.late, self.files, self.attempts = Path(root), late, {}, []
        self.total = 0
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)

    def save(self, name, value):
        if "/" in name or name in self.files or not name.endswith(".json"):
            raise ValueError("fixed create-only output basename")
        data = canonical(value)
        if len(data) > 4 * 1024 * 1024 or self.total + len(data) > 16 * 1024 * 1024:
            raise ValueError("postprocess output cap")
        row = {"name": name, "expected": pin(data), "written_bytes": 0,
               "complete": False, "fsync_completed": False, "close_completed": False}
        self.attempts.append(row)
        self.total += len(data)
        fd, primary = None, None
        try:
            fd = os.open(self.root / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY
                         | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
            while row["written_bytes"] < len(data):
                count = os.write(fd, data[row["written_bytes"]:])
                if count <= 0:
                    raise OSError("write returned no progress")
                row["written_bytes"] += count
            os.fsync(fd)
            row["fsync_completed"] = True
        except BaseException as exc:
            primary = exc
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    row["close_completed"] = True
                except BaseException as exc:
                    record_late(self.late, name + ":close", exc)
                    if primary is None:
                        primary = exc
        if primary is not None:
            row["error"] = error_record(primary)
            raise primary.with_traceback(primary.__traceback__)
        row["complete"] = True
        self.files[name] = {"name": name, **pin(data)}
        return self.files[name]


def runtime_limits():
    for kind, value in ((resource.RLIMIT_AS, 512 * 1024 * 1024),
                        (resource.RLIMIT_CPU, 60), (resource.RLIMIT_FSIZE, 4 * 1024 * 1024)):
        soft, hard = resource.getrlimit(kind)
        cap = min(value, hard) if hard != resource.RLIM_INFINITY else value
        resource.setrlimit(kind, (cap, cap))
    if hasattr(signal, "SIGXCPU"):
        signal.signal(signal.SIGXCPU, lambda *unused: (_ for _ in ()).throw(TimeoutError("CPU cap")))
    signal.signal(signal.SIGALRM, lambda *unused: (_ for _ in ()).throw(TimeoutError("wall cap")))
    signal.alarm(55)


def source_snapshot(config, late):
    rows = []
    if set(config["source_pins"]) != {"paired_bounds.py", "saved_inputs.py", "reanalyze.py"}:
        raise ValueError("exact three-source closure")
    for name, expected in config["source_pins"].items():
        body, row = read_regular(HERE / name, 65536, late)
        if pin(body) != expected:
            raise ValueError("postprocess source identity")
        rows.append(row)
    return rows


def config_after(path, expected, late):
    body, row = read_regular(path, 256000, late)
    if pin(body) != {k: expected[k] for k in ("bytes", "sha256")} or row["before"] != expected["before"]:
        raise ValueError("configuration changed across postprocess")
    return row


def classify_lower(lower, reference):
    lo, hi = reference
    return "proved" if lower <= lo else "refuted" if lower > hi else "unresolved"


def audit_saved_truth(saved, batches, meter):
    results = []
    for batch in batches:
        seed, size = batch["seed"], batch["n"]
        old = saved.get(f"output/truth/COMPARISON_{seed}_n{size}.json")
        event = old["simultaneous_batch_mean_and_second_moment_event"]
        if type(event) is not bool:
            raise ValueError("original common event status")
        rows = {"seed": seed, "n": size, "original_event": event,
                "new_statistical_event": False, "states": {}, "roots": {}}
        if batch.get("conditional_inconsistency") is not None:
            rows["conditional_inconsistency"] = batch["conditional_inconsistency"]
            results.append(rows)
            continue
        for kind in KINDS:
            for state in STATES:
                actual = interval(old["states"][kind][state]["policy_value"])
                computed = batch["values"][kind + "/" + state]["value"]
                status = ("proved" if computed[0] <= actual[0] and actual[1] <= computed[1]
                          else "refuted" if computed[1] < actual[0] or actual[1] < computed[0]
                          else "unresolved")
                rows["states"][kind + "/" + state] = {
                    "original_true_value": actual, "new_outer_value": computed, "containment": status}
                meter.hit("saved_value_audit", *actual, *computed)
        for state in ROOTS:
            original = old["roots"][state]
            actual = tuple(rational(x) for x in original["true_candidate_minus_baseline"])
            new = batch["roots"][state]
            if new["old_C10"] != rational(original["c10_lower"]):
                raise ValueError("original truth/C10 identity")
            statuses = {key: classify_lower(new[key], actual) for key in
                        ("old_C10", "local_lower", "paired_lower", "combined_lower")}
            rows["roots"][state] = {"original_true_difference": actual, "bounds": new,
                                    "status": statuses, "adopt": False}
            meter.hit("saved_root_audit", *actual)
        results.append(rows)
    return results


def main():
    started = time.monotonic()
    late, primary, output, saved = [], None, None, None
    config = None
    result = {"schema": "hepta.r349.saved-local-paired.postprocess.v1", "complete": False,
              "first_error": None, "late_errors": late, "batches": [],
              "calls": {"new_draws": 0, "critic_fits": 0, "model": 0, "inverse": 0,
                        "optimizer": 0, "original_science_imports": 0, "H": 0},
              "source_before": [], "source_after": [], "adopt": False}
    meter = Meter()
    try:
        runtime_limits()
        if (sys.version_info[:2] < (3, 11) or sys.float_info.radix != 2
                or sys.float_info.mant_dig != 53 or struct.calcsize("d") != 8):
            raise ValueError("CPython-compatible stdlib and binary64 transport required")
        result["runtime"] = {"executable": sys.executable, "version": sys.version,
                             "float_transport_only": True, "third_party_imports": 0}
        if len(sys.argv) != 3:
            raise ValueError("exact CONFIG.json and fresh output directory positional arguments")
        config_bytes, config_read = read_regular(sys.argv[1], 256000, late)
        config = json_value(config_bytes)
        if config["schema"] != "hepta.r349.saved-local-paired.config.v1":
            raise ValueError("fixed configuration schema")
        if str(Path(sys.argv[2]).absolute()) != config["output_path"]:
            raise ValueError("fixed independent output path")
        result["config_input"] = config_read
        result["source_before"] = source_snapshot(config, late)
        output = Output(sys.argv[2], late)
        output.save("RUN_STARTED.json", {"config": pin(config_bytes), "source": result["source_before"],
                                         "no_prior_job_observation": True, "new_postprocess": True})
        saved = Saved(config, meter, late, result)
        result["archive_before"] = saved.archive_read
        result["raw_inventory"] = saved.raw_inventory
        batches = []
        for seed in (39001, 39002):
            for size in (64, 4096):
                frame, critics, bounds, moments = saved.batch(seed, size)
                try:
                    batch = analyze(frame, critics, bounds, moments, meter)
                    batch["conditional_inconsistency"] = None
                except BoundInconsistency as exc:
                    batch = {"seed": seed, "n": size, "conditional_inconsistency": error_record(exc)}
                # All four new bounds persist before parsing old true-value comparisons.
                row = output.save(f"BOUND_{seed}_{size}.json", batch)
                batches.append(batch)
                result["batches"].append(row)
        output.save("ALL_NEW_BOUNDS_FROZEN.json", {"batches": result["batches"],
                    "old_true_comparison_parsed": False, "historically_post_observation": True})
        audit = audit_saved_truth(saved, batches, meter)
        result["saved_truth_audit"] = output.save("SAVED_TRUTH_AUDIT.json", audit)
        result["bound_rows_complete"] = all(b.get("conditional_inconsistency") is None for b in batches)
        result["new_root_comparisons"] = sum(len(b.get("roots", {})) for b in batches)
        result["scientific_history_unchanged"] = True
        result["all_negative_bounds_preserved"] = True
        result["complete"] = True
    except BaseException as exc:
        primary = exc
    finally:
        # Each independent final read is attempted; later failure never replaces the first object.
        for name, action in (
                ("archive-after", lambda: verify_archive_after(config, result["archive_before"], late)
                 if config is not None and "archive_before" in result else None),
                ("config-after", lambda: config_after(sys.argv[1], result["config_input"], late)
                 if "config_input" in result else None),
                ("source-after", lambda: source_snapshot(config, late) if config else None)):
            try:
                value = action()
                if value is not None:
                    result[name.replace("-", "_")] = value
            except BaseException as exc:
                record_late(late, name, exc)
                if primary is None:
                    primary = exc
        try:
            if result["source_before"] and result["source_after"] != result["source_before"]:
                raise ValueError("source changed across postprocess")
            result["work"] = meter.record()
            result["elapsed_seconds"] = time.monotonic() - started
        except BaseException as exc:
            record_late(late, "final-metadata", exc)
            if primary is None:
                primary = exc
        if primary is not None:
            try:
                result["complete"] = False
                result["first_error"] = {**error_record(primary),
                                         "traceback": "".join(traceback.format_exception(primary))}
            except BaseException as exc:
                record_late(late, "primary-description", exc)
        if output is not None:
            try:
                result["output_snapshot"] = dict(output.files)
                result["output_attempts_snapshot"] = [dict(x) for x in output.attempts]
                receipt = output.save("RESULT.json", result)
                print(json.dumps({"complete": result["complete"], "result": receipt,
                                  "first_error": result["first_error"]}, ensure_ascii=True), flush=True)
            except BaseException as exc:
                record_late(late, "RESULT-or-summary", exc)
                if primary is None:
                    primary = exc
        try:
            signal.alarm(0)
        except BaseException as exc:
            record_late(late, "alarm-clear", exc)
            if primary is None:
                primary = exc
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


if __name__ == "__main__":
    main()
