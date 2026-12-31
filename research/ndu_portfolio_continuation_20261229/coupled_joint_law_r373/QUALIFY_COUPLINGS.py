"""One bounded invocation of the frozen finite joint-coupling menu.

This source is inert until explicitly invoked by the normal execution owner.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

FILE_LIMIT = 4 * 1024 * 1024
TOTAL_OUTPUT_LIMIT = 12 * 1024 * 1024
RESULT_RESERVE = 2 * 1024 * 1024


def require(ok, text):
    if not ok:
        raise ValueError(text)


def read_bounded(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "bounded file: " + path.name)
    return data


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_new(path, data, limit):
    require(len(data) <= min(limit, FILE_LIMIT), "artifact byte limit")
    with path.open("xb") as stream:
        require(stream.write(data) == len(data), "complete write")
        stream.flush()
        os.fsync(stream.fileno())
    require(read_bounded(path, limit) == data, "complete readback")
    return pin(data)


def failure():
    kind, value, _ = sys.exc_info()
    return {"type": kind.__name__, "message": str(value),
            "traceback": traceback.format_exc()}


def brief(item, trace=False):
    if item is None:
        return None
    result = {"type": item.get("type", "")[:80],
              "message": item.get("message", "")[:1024]}
    if trace:
        result["traceback"] = item.get("traceback", "")[:4096]
    result["text_truncated"] = (len(item.get("message", "")) > 1024
                                or (trace and len(item.get("traceback", "")) > 4096))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    output = Path(args.output).resolve()
    owner_start = time.monotonic_ns()
    cpu_start = time.process_time_ns()
    work = {"phase": "preflight", "current_case": None, "current_solve": None,
            "pair_cases_started": 0, "pair_cases_completed": 0,
            "risk_solve_calls_started": 0, "risk_solve_calls_completed": 0,
            "risk_bisection_iterations": 0, "risk_bracket_expansions": 0,
            "bound_sqrt_calls_started": 0, "bound_sqrt_calls_completed": 0}
    primary = None
    integrity = []
    final_error = None
    before, after = {}, {}
    records, check_rows = [], []
    freeze_raw = None
    freeze = None
    science_ns = None
    science_cpu_ns = None
    written_bytes = 0
    created = False
    result_written = False
    result_pin = None
    try:
        require(output != source and source not in output.parents,
                "output must be outside frozen source directory")
        output.mkdir(parents=True, exist_ok=False)
        created = True
        freeze_raw = read_bounded(source / "SOURCE_FREEZE.json", 65536)
        parsed_freeze = json.loads(freeze_raw)
        require(isinstance(parsed_freeze, dict), "freeze object")
        require(parsed_freeze.get("schema") == "ndu-joint-coupling-source-freeze-v1", "freeze schema")
        members = parsed_freeze.get("files")
        require(isinstance(members, list) and all(isinstance(x, dict) and
                isinstance(x.get("name"), str) and "bytes" in x and "sha256" in x
                for x in members), "source member objects")
        freeze = parsed_freeze
        require(1 <= len(members) <= 20, "bounded source members")
        require(len({x["name"] for x in members}) == len(members), "unique members")
        for item in members:
            name = item["name"]
            require(Path(name).name == name and name not in (".", ".."), "flat source name")
            path = source / name
            require(path.is_file() and not path.is_symlink(), "regular frozen source")
            value = pin(read_bounded(path, FILE_LIMIT))
            require(value == {"bytes": item["bytes"], "sha256": item["sha256"]},
                    "source identity: " + name)
            before[name] = value
        require(sum(v["bytes"] for v in before.values()) <= 12 * 1024 * 1024,
                "fixed source package total")
        menu = json.loads(read_bounded(source / "MENU.json", 65536))
        start = {"source_freeze": pin(freeze_raw), "source_before": before,
                 "planned": menu["planned"], "model_calls": 0, "training_steps": 0}
        data = (json.dumps(start, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
        write_new(output / "START.json", data, TOTAL_OUTPUT_LIMIT - RESULT_RESERVE)
        written_bytes += len(data)
        # No candidate module is imported before identity verification.
        from coupling_checks import Checks, qualify
        checks = Checks()
        check_rows = checks.rows
        science_start = time.monotonic_ns()
        science_cpu_start = time.process_time_ns()
        try:
            qualify(menu, work, records, checks)
        finally:
            science_ns = time.monotonic_ns() - science_start
            science_cpu_ns = time.process_time_ns() - science_cpu_start
    except BaseException:
        primary = failure()
    finally:
        # Every known source is rechecked on success and on failure.
        if freeze is not None:
            for item in freeze.get("files", []):
                try:
                    name = item["name"]
                    require(Path(name).name == name and name not in (".", ".."),
                            "postcheck flat name")
                    value = pin(read_bounded(source / name, FILE_LIMIT))
                    after[name] = value
                    require(value == {"bytes": item["bytes"], "sha256": item["sha256"]},
                            "source changed: " + name)
                except BaseException:
                    integrity.append({"name": item.get("name"), **failure()})
        if freeze_raw is not None:
            try:
                require(read_bounded(source / "SOURCE_FREEZE.json", 65536) == freeze_raw,
                        "freeze changed")
            except BaseException:
                integrity.append({"name": "SOURCE_FREEZE.json", **failure()})
    # The serializer is local so even an import/preflight failure is reportable.
    def serial(value):
        from fractions import Fraction
        if isinstance(value, Fraction):
            return str(value)
        if isinstance(value, dict):
            return {str(k): serial(v) for k, v in value.items()}
        if isinstance(value, (tuple, list)):
            return [serial(v) for v in value]
        return value
    scientific_ok = primary is None and not integrity and work["phase"] == "complete"
    report = {"schema": "ndu-joint-coupling-result-v1",
              "status": "PASS" if scientific_ok else "FAIL",
              "scope": "complete finite synthetic nominal laws and exact rational enclosures",
              "normal_provider_qualification_complete": False,
              "normal_provider_status": "determined_by_external_owner_receipt",
              "model_calls": 0, "training_steps": 0, "native_calls": 0,
              "source_before": before, "source_after": after,
              "source_freeze": pin(freeze_raw) if freeze_raw is not None else None,
              "work": work, "checks": check_rows, "records": records,
              "primary_failure": primary, "integrity_failures": integrity,
              "failed_partial_scientific_work_unknown":
                  work["risk_solve_calls_started"] != work["risk_solve_calls_completed"],
              "science_wall_ns": science_ns, "science_cpu_ns": science_cpu_ns,
              "owner_before_final_write_wall_ns": time.monotonic_ns() - owner_start,
              "owner_before_final_write_cpu_ns": time.process_time_ns() - cpu_start}
    try:
        require(created, "output directory was not created")
        encoded = (json.dumps(serial(report), sort_keys=True, ensure_ascii=False,
                              indent=2) + "\n").encode()
        require(written_bytes + len(encoded) <= TOTAL_OUTPUT_LIMIT, "total output limit")
        result_pin = write_new(output / "RESULT.json", encoded, RESULT_RESERVE)
        written_bytes += len(encoded)
        result_written = True
    except BaseException:
        final_error = failure()
    success = scientific_ok and result_written and final_error is None
    summary = {"status": "PASS" if success else "FAIL",
               "scientific_phase_passed": scientific_ok,
               "result_write_completed": result_written,
               "result_pin": result_pin, "work": work,
               "qualifier_predicates": len(check_rows),
               "failed_predicates": sum(not r["ok"] for r in check_rows),
               "primary_failure": brief(primary, trace=True),
               "integrity_failures": [{"name": e.get("name"), **brief(e)} for e in integrity],
               "final_write_failure": brief(final_error, trace=True),
               "full_details_in_result_only_if_write_completed": result_written}
    # Bounded fallback retains the original and final failure categories.
    stdout = (json.dumps(summary, sort_keys=True, ensure_ascii=False) + "\n").encode()
    require(len(stdout) <= 65536, "bounded stdout receipt")
    sys.stdout.buffer.write(stdout)
    sys.stdout.buffer.flush()
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
