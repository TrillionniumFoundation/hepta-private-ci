#!/usr/bin/env python3
"""Fixed SOURCE_ONLY reference entry; normal owner authorization is external."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
from fractions import Fraction

FILE_CAP = 4 << 20
DATA_CAP = 22 << 20
RESULT_CAP = 2 << 20
MAX_PARTS = 6

def wire(value):
    if isinstance(value, Fraction):
        return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"
    if value is None or type(value) in (str, int, bool):
        return value
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    if isinstance(value, dict) and all(type(k) is str for k in value):
        return {k: wire(v) for k, v in value.items()}
    raise TypeError("unsupported evidence type: "+type(value).__name__)

def data(value):
    return (json.dumps(wire(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"))+"\n").encode("utf-8")

def regular(path, cap):
    if path.is_symlink():
        raise ValueError("source/artifact symlink")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > cap:
        raise ValueError("regular single-link bounded file required")
    return path.read_bytes()

def source_identity(source):
    raw = regular(source/"SOURCE_FREEZE.json", 1 << 20)
    freeze = json.loads(raw)
    if freeze.get("schema") != "ndu.dynamic-joint.source-freeze.v1":
        raise ValueError("source freeze schema")
    identities = {}
    for name, expected in freeze["files"].items():
        if type(name) is not str or Path(name).name != name:
            raise ValueError("flat frozen source names required")
        raw_file = regular(source/name, 1 << 20)
        observed = {"bytes": len(raw_file), "sha256": hashlib.sha256(raw_file).hexdigest()}
        if observed != expected:
            raise ValueError("source identity mismatch: "+name)
        identities[name] = observed
    identities["SOURCE_FREEZE.json"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return identities

class Evidence:
    def __init__(self, output):
        self.output, self.fp, self.name = output, None, None
        self.total_reserved = self.current_bytes = self.started_parts = 0
        self.record_attempts = self.records_written = 0
        self.files, self.errors = [], []
        self.digest = None

    def close_part(self):
        if self.fp is None:
            return
        fp, name = self.fp, self.name
        self.fp = None
        failures = []
        try:
            fp.flush()
            os.fsync(fp.fileno())
        except Exception as error:
            failures.append("flush/fsync: "+repr(error))
        try:
            fp.close()
        except Exception as error:
            failures.append("close: "+repr(error))
        if not failures:
            try:
                raw = regular(self.output/name, FILE_CAP)
                expected = self.digest.hexdigest()
                if len(raw) != self.current_bytes or hashlib.sha256(raw).hexdigest() != expected:
                    raise ValueError("part full-readback identity mismatch")
                self.files.append({"name": name, "bytes": len(raw), "sha256": expected})
            except Exception as error:
                failures.append("readback: "+repr(error))
        if failures:
            self.errors.extend({"file": name, "error": f} for f in failures)
            raise RuntimeError("evidence part closure failed: "+repr(failures))

    def append(self, record):
        self.record_attempts += 1
        raw = data(record)
        if len(raw) > FILE_CAP or self.total_reserved+len(raw) > DATA_CAP:
            raise ValueError("full evidence capacity exhausted; no truncation")
        self.total_reserved += len(raw)
        if self.fp is not None and self.current_bytes+len(raw) > FILE_CAP:
            self.close_part()
        if self.fp is None:
            if self.started_parts >= MAX_PARTS:
                raise ValueError("fixed evidence part count exhausted")
            self.name = f"ROWS.part{self.started_parts:03d}.jsonl"
            self.started_parts += 1
            self.fp = (self.output/self.name).open("xb")
            self.current_bytes, self.digest = 0, hashlib.sha256()
        count = self.fp.write(raw)
        if count != len(raw):
            raise OSError("short evidence write")
        self.digest.update(raw)
        self.current_bytes += count
        self.records_written += 1

    def snapshot(self):
        return {"reserved_bytes": self.total_reserved, "started_parts": self.started_parts,
                "record_attempts": self.record_attempts, "records_written": self.records_written,
                "closed_full_readback_files": self.files, "closure_errors": self.errors,
                "open_part": self.name if self.fp is not None else None}

def describe_error(error):
    return {"type": type(error).__name__, "message": str(error)[:4096],
            "traceback": traceback.format_exc()[-12000:]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    output = Path(args.out)
    if not output.is_absolute() or source == output or source in output.parents:
        raise ValueError("new absolute output directory outside source required")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    started_ns = time.perf_counter_ns()
    writer = Evidence(output)
    before = after = None
    primary, cleanup = None, []
    work = None
    case_results, negatives = [], []
    current_case = None
    cases_started = 0
    try:
        if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
            raise ValueError("entry requires python -I -S -B")
        before = source_identity(source)
        # This exact frozen directory is the sole added import location.
        sys.path.insert(0, str(source))
        from dataclasses import asdict
        from finite_backup import Work, plan
        from finite_fixture import CASE_IDS, PRECISION, GRID_DENOMINATOR, make_case, rejections
        menu = json.loads(regular(source/"FIXED_MENU.json", 1 << 20))
        if [r["id"] for r in menu["cases"]] != list(CASE_IDS):
            raise ValueError("fixed menu/source order mismatch")
        negatives = rejections(writer.append)
        for current_case in CASE_IDS:
            cases_started += 1
            work = Work()
            kernel, stops, profile, initial = make_case(current_case)
            writer.append({"type": "CASE_START", "case": current_case})
            result = plan(kernel, stops, profile, GRID_DENOMINATOR, PRECISION,
                          initial, writer.append, work)
            expected = next(r for r in menu["cases"] if r["id"] == current_case)
            if (result["states"] != expected["complete_states"]
                    or result["grid_actions"] != expected["grid_actions"]
                    or result["maximum_backups"] != expected["maximum_backups"]
                    or work.full_state_rows != expected["complete_states"]):
                raise AssertionError("complete menu coverage mismatch")
            if (work.risk_started != work.risk_completed
                    or work.backups_started != work.backups_completed
                    or work.risk_partial_work_unknown
                    or work.h.inverse_started != work.h.inverse_completed):
                raise AssertionError("incomplete scientific operation")
            if current_case == "direct_stop":
                if result["initial_policy_interval"] != (Fraction(-1), Fraction(-1)):
                    raise AssertionError("direct STOP value was transformed")
                if work.risk_started or work.h.inverse_started:
                    raise AssertionError("STOP incorrectly evaluated a risk/H node")
            record = {"case": current_case, "result": result, "work": asdict(work)}
            writer.append({"type": "CASE_COMPLETE", **record})
            case_results.append(record)
        if len(negatives) != 4 or len(case_results) != 2:
            raise AssertionError("fixed menu not completely observed")
    except Exception as error:
        primary = describe_error(error)
    finally:
        try:
            writer.close_part()
        except Exception as error:
            cleanup.append({"scope": "evidence_close", **describe_error(error)})
        try:
            after = source_identity(source)
            if before is None or before != after:
                raise ValueError("source before/after unavailable or changed")
        except Exception as error:
            cleanup.append({"scope": "source_after", **describe_error(error)})
    from dataclasses import asdict
    success = primary is None and not cleanup and len(case_results) == 2 and len(negatives) == 4
    summary = {"schema": "ndu.dynamic-joint.reference-result.v1",
               "status": "COMPLETE_FINITE_REFERENCE" if success else "FAILED",
               "cases_started": cases_started, "cases_completed": len(case_results),
               "current_case": current_case, "cases": case_results, "rejections": negatives,
               "last_work": None if work is None else asdict(work),
               "source_before": before, "source_after": after,
               "primary_failure": primary, "cleanup_failures": cleanup,
               "evidence": writer.snapshot(), "elapsed_ns": time.perf_counter_ns()-started_ns,
               "native_decoder_calls": 0, "neural_forward_calls": 0, "training_calls": 0,
               "normal_provider_observation": "EXTERNAL_OWNER_REQUIRED",
               "actual_planning_cost_in_target": False}
    final_error, seal = None, None
    try:
        raw = data(summary)
        if len(raw) > RESULT_CAP:
            raise ValueError("reserved RESULT capacity exhausted")
        with (output/"RESULT.json").open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("short RESULT write")
            stream.flush()
            os.fsync(stream.fileno())
        readback = regular(output/"RESULT.json", RESULT_CAP)
        if readback != raw:
            raise ValueError("RESULT full readback mismatch")
        seal = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    except Exception as error:
        final_error = describe_error(error)
        success = False
    receipt = {"schema": "ndu.dynamic-joint.stdout.v1",
               "status": "COMPLETE" if success else "FAILED", "result": seal,
               "primary_failure": primary, "cleanup_failures": cleanup,
               "final_write_failure": final_error,
               "cases_started": cases_started, "cases_completed": len(case_results),
               "current_case": current_case}
    raw_receipt = data(receipt)
    if len(raw_receipt) > 60000:
        raw_receipt = data({"schema": receipt["schema"], "status": "FAILED",
                            "error": "stdout receipt exceeded cap", "result": seal,
                            "original_failures_retained_in_result_if_available": True,
                            "primary_failure_type": None if primary is None else primary["type"],
                            "cleanup_failure_count": len(cleanup),
                            "final_write_failure_type": None if final_error is None else final_error["type"]})
        success = False
    sys.stdout.buffer.write(raw_receipt)
    sys.stdout.buffer.flush()
    return 0 if success else 1

if __name__ == "__main__":
    raise SystemExit(main())
