"""One bounded saved-data audit. Does not import or execute scientific candidates."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saved_math import exact_json, audit_math
from saved_records import pin, source_and_transport, check_capture, check_result, check_build


def encoded(x):
    if type(x) is Fraction:
        return {"n_hex": hex(x.numerator), "d_hex": hex(x.denominator)}
    if isinstance(x, bytes):
        return {"byte_string_pin": pin(x)}
    if isinstance(x, dict):
        return {k: encoded(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encoded(v) for v in x]
    return x


def canonical(value):
    return (json.dumps(encoded(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def error_record(error):
    record = {"type": type(error).__name__, "message": None, "traceback": None, "format_errors": []}
    for key, action in (("message", lambda: str(error)),
                        ("traceback", lambda: "".join(traceback.format_exception(error)))):
        try:
            record[key] = action()
        except BaseException as secondary:
            record["format_errors"].append({"field": key, "type": type(secondary).__name__})
    return record


def metadata(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


class Ledger:
    def __init__(self, limit_seconds):
        self.start = time.monotonic()
        self.limit = limit_seconds
        self.rows = []
        self.errors = []
        self.cleanup = []
        self.counts = {"midpoint_checks": 0, "observed_ties": 0, "observed_zero_words": 0,
                       "saved_laws": 0, "saved_gradient_laws": 0, "saved_root_brackets": 0,
                       "rational_records": 0, "max_rational_bits": 0, "read_bytes": 0}

    def checkpoint(self):
        if time.monotonic() - self.start > self.limit:
            raise TimeoutError("fixed saved-audit deadline")
        if len(self.rows) > 100000:
            raise ValueError("saved audit check cap")

    def eq(self, name, actual, expected):
        self.checkpoint()
        a, b = canonical(actual), canonical(expected)
        passed = actual == expected and a == b
        row = {"name": name, "passed": passed, "actual_pin": pin(a), "expected_pin": pin(b)}
        if len(a) <= 256:
            row["actual"] = encoded(actual)
        if len(b) <= 256:
            row["expected"] = encoded(expected)
        self.rows.append(row)
        return passed

    def read(self, path, expected):
        self.checkpoint()
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        primary = None
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_size > 4 << 20:
                raise ValueError("bounded regular audit input")
            content = bytearray()
            while True:
                block = os.read(fd, min(65536, (4 << 20) + 1 - len(content)))
                if not block:
                    break
                content.extend(block)
                if len(content) > 4 << 20:
                    raise ValueError("input size")
            after = os.fstat(fd)
            self.counts["read_bytes"] += len(content)
            if self.counts["read_bytes"] > 64 << 20:
                raise ValueError("total read cap")
            actual = {**pin(content), "metadata": metadata(before)}
            if metadata(before) != metadata(after) or actual != expected:
                raise ValueError("original input changed or identity differs")
            return bytes(content), actual
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                os.close(fd)
            except BaseException as error:
                self.cleanup.append({"stage": "input-close", "path": str(path), "error": error_record(error)})
                if primary is None:
                    raise


def write_new(path, raw, cleanup):
    if len(raw) > 8 << 20:
        raise ValueError("audit artifact size")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    primary = None
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            if not 0 < n <= len(raw) - offset:
                raise OSError("short write progress")
            offset += n
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            cleanup.append({"stage": "artifact-close", "path": str(path), "error": error_record(error)})
            if primary is None:
                raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parents[1]
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    log = Ledger(60)
    read_data, before, after = {}, {}, {}
    source_before, source_after = {}, {}
    metrics, provider, capture, counts, build = None, None, None, None, None
    complete = False
    freeze = {}
    try:
        freeze_raw = (here / "SOURCE_FREEZE.json").read_bytes()
        if pin(freeze_raw)["sha256"] != args.freeze_sha256:
            raise ValueError("auditor source freeze pin")
        freeze = json.loads(freeze_raw)
        for key, item in freeze["sources"].items():
            raw, observed = log.read(here / key, item)
            source_before[key] = observed
        config = json.loads((here / "INPUT_FREEZE.json").read_bytes())
        for key, item in config["files"].items():
            raw, observed = log.read(item["path"], {k: item[k] for k in ("bytes", "sha256", "metadata")})
            read_data[key] = raw
            before[key] = observed
        science_raw, inputs, provider = source_and_transport(read_data, log)
        science = {name: exact_json(json.loads(raw), log.counts)
                   for name, raw in science_raw.items() if name.endswith(".json")}
        capture = check_capture(science, science_raw, inputs, log)
        counts = check_result(science, science_raw, inputs, log)
        build = check_build(inputs, read_data, science["RESULT.json"], log)
        metrics = audit_math(science, log)
        log.eq("audit/fixed-algebra-counts",
               [log.counts["midpoint_checks"], log.counts["saved_laws"],
                log.counts["saved_gradient_laws"], log.counts["saved_root_brackets"]],
               [270, 24, 6, 24])
        complete = True
    except BaseException as error:
        log.errors.append({"stage": "saved-audit", "error": error_record(error)})
    finally:
        for key, expected in before.items():
            try:
                _, observed = log.read(config["files"][key]["path"], expected)
                after[key] = observed
            except BaseException as error:
                log.cleanup.append({"stage": "input-after", "key": key, "error": error_record(error)})
        for key, expected in source_before.items():
            try:
                _, observed = log.read(here / key, expected)
                source_after[key] = observed
            except BaseException as error:
                log.cleanup.append({"stage": "source-after", "key": key, "error": error_record(error)})
    result = {"schema": "ndu.r372.native-head.saved-peer.actual.v1", "complete": complete,
              "all_passed": complete and not log.errors and not log.cleanup and all(x["passed"] for x in log.rows),
              "check_count": len(log.rows), "failed_checks": [x for x in log.rows if not x["passed"]],
              "counts": log.counts, "metrics_exact": metrics, "provider": provider,
              "capture": capture, "saved_science_counts": counts, "build": build,
              "input_before": before, "input_after": after, "source_before": source_before,
              "source_after": source_after, "errors": log.errors, "cleanup": log.cleanup,
              "elapsed_seconds": time.monotonic() - log.start,
              "new_scientific_execution": {"candidate_imports": 0, "native": 0, "model": 0,
                  "root_search": 0, "sqrt": 0, "sampling": 0, "provider_calls": 0},
              "scope": "stored finite identities and exact rational relations only"}
    final_errors = []
    pins = {}
    for name, value in (("CHECKS.json", log.rows), ("RESULT.json", result)):
        try:
            raw = canonical(value)
            write_new(out / name, raw, final_errors)
            pins[name] = pin(raw)
        except BaseException as error:
            final_errors.append({"stage": name, "error": error_record(error)})
    receipt = {"schema": "ndu.r372.native-head.saved-peer.final.v1", "artifacts": pins,
               "all_passed": result["all_passed"] and not final_errors, "final_errors": final_errors,
               "result_excludes_its_own_serialization": True, "stdout_requires_outer_capture": True}
    try:
        raw = canonical(receipt)
        write_new(out / "FINAL.json", raw, final_errors)
        pins["FINAL.json"] = pin(raw)
    except BaseException as error:
        final_errors.append({"stage": "FINAL.json", "error": error_record(error)})
    try:
        print(json.dumps({"complete": receipt["all_passed"] and not final_errors,
                          "checks": len(log.rows), "artifacts": pins, "final_errors": final_errors}, sort_keys=True), flush=True)
    except BaseException:
        return 1
    return 0 if receipt["all_passed"] and not final_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
