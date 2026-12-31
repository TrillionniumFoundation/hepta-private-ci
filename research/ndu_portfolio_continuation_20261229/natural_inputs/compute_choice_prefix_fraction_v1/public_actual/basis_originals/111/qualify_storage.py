"""One fixed 210-case qualification; requires a separately approved bounded runner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"

def save(path, value):
    raw = encoded(value)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("qualification JSON bound")
    temporary = path.with_suffix(path.suffix + ".partial-write")
    with open(temporary, "wb") as target:
        os.chmod(temporary, 0o600)
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())
    os.replace(temporary, path)

def source_check(root, freeze):
    result = []
    for row in freeze["files"]:
        path = root / row["relative_path"]
        raw = path.read_bytes()
        actual = {"relative_path": row["relative_path"], "bytes": len(raw),
                  "sha256": hashlib.sha256(raw).hexdigest()}
        if actual != {k: row[k] for k in actual}:
            raise ValueError("frozen source mismatch: " + row["relative_path"])
        result.append(actual)
    for row in freeze["basis"]:
        raw = Path(row["path"]).read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("exact inherited basis mismatch")
    return result

def limits():
    affinity = sorted(os.sched_getaffinity(0))
    address_space = list(resource.getrlimit(resource.RLIMIT_AS))
    file_size = list(resource.getrlimit(resource.RLIMIT_FSIZE))
    memberships = Path("/proc/self/cgroup").read_text().splitlines()
    current = [row[3:] for row in memberships if row.startswith("0::")]
    if len(current) != 1:
        raise ValueError("actual cgroup v2 membership")
    group = Path("/sys/fs/cgroup") / current[0].lstrip("/")
    memory = (group / "memory.max").read_text().strip()
    cpu = (group / "cpu.max").read_text().split()
    processes = [int(x) for x in (group / "cgroup.procs").read_text().split()]
    if (len(affinity) != 1 or address_space != [16 * 1024**3] * 2
            or file_size != [4 * 1024**2] * 2 or memory != str(2 * 1024**3)
            or len(cpu) != 2 or cpu[0] == "max" or int(cpu[0]) > int(cpu[1])
            or os.getpid() not in processes):
        raise ValueError("actual 1 CPU / AS16GiB / cgroup2GiB / FSIZE4MiB")
    return {"affinity": affinity, "rlimit_as": address_space, "rlimit_fsize": file_size,
            "cgroup_memory_max": memory, "cgroup_cpu_max": cpu,
            "self_in_current_cgroup": True, "cgroup_path": current[0]}

class Evidence:
    def __init__(self, report, output, start):
        self.report, self.output, self.start = report, output, start

    def check(self, name, passed, values):
        row = {"name": name, "kind": "positive", "passed": bool(passed), "values": values}
        self.report["records"].append(row)
        save(self.output / "PARTIAL.json", self.report)
        if not passed:
            raise AssertionError(name)
        if time.perf_counter() - self.start > 90:
            raise TimeoutError("fixed 90-second internal deadline")

    def reject(self, name, action, expected, observer=None):
        row = {"name": name, "kind": "rejection", "entered": True, "passed": False,
               "before": None, "after": None, "error_type": None, "secondary_errors": []}
        self.report["records"].append(row)
        row["before"] = observer() if observer is not None else None
        save(self.output / "PARTIAL.json", self.report)
        primary, secondary = None, None
        try:
            action()
        except BaseException as error:
            primary = error
            row["error_type"], row["error"] = type(error).__name__, str(error)[:2048]
        try:
            row["after"] = observer() if observer is not None else None
        except BaseException as error:
            secondary = error
            row["secondary_errors"].append({"phase": "after-observation", "type": type(error).__name__})
        row["passed"] = (isinstance(primary, expected) and secondary is None
                        and (observer is None or encoded(row["before"]) == encoded(row["after"])))
        try:
            save(self.output / "PARTIAL.json", self.report)
        except BaseException as error:
            if secondary is None:
                secondary = error
            row["secondary_errors"].append({"phase": "retention", "type": type(error).__name__})
        if primary is not None and not isinstance(primary, expected):
            raise primary.with_traceback(primary.__traceback__)
        if secondary is not None:
            raise secondary.with_traceback(secondary.__traceback__)
        if not row["passed"]:
            raise AssertionError(name)
        if time.perf_counter() - self.start > 90:
            raise TimeoutError("fixed 90-second internal deadline")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--basis-repo", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    report = {"schema": "hepta.copy15-retained-qualification.v2", "authority": "DENY_ALL",
        "records": [], "expected_records": 210, "expected_rejections": 44,
        "neural_forwards": 0, "native_calls": 0, "numeric_roots": 0, "training_updates": 0,
        "actual_decoder_execution_qualified": False, "actual_producer_guard_qualified": False,
        "actual_declared_method_origins_qualified": False,
        "pruned_five_plan_selector_qualified": False,
        "passed": False, "retention_errors": []}
    primary, trace, freeze = None, None, None
    start = time.perf_counter()
    try:
        report["resources"] = limits()
        raw = Path(args.source_freeze).read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
            raise ValueError("source freeze exact bytes")
        freeze = json.loads(raw)
        report["sources_before"] = source_check(Path(args.source_root), freeze)
        basis = Path(args.basis_repo).resolve(strict=True)
        expected_basis = Path(freeze["basis_repo"]).resolve(strict=True)
        if basis != expected_basis:
            raise ValueError("the exact approved inherited repository")
        natural = basis / "research/ndu_portfolio_continuation_20261229/natural_inputs"
        for path in (basis, natural, natural / "forward_process_interface_v1",
                     natural / "video_forward_owner_v1"):
            sys.path.insert(0, str(path))
        from .qualification_codec import codec_cases, torch_cases
        from .qualification_owner import owner_cases
        from .qualification_origins import origin_cases
        evidence = Evidence(report, output, start)
        private = output / "private_fixtures"
        private.mkdir(mode=0o700)
        codec_cases(evidence)
        owner_cases(evidence, private)
        torch_cases(evidence)
        origin_cases(evidence)
        report["actual_declared_method_origins_qualified"] = True
        report["sources_after"] = source_check(Path(args.source_root), freeze)
        report["passed"] = (len(report["records"]) == 210
            and sum(r["kind"] == "rejection" for r in report["records"]) == 44
            and all(r["passed"] for r in report["records"])
            and report["sources_before"] == report["sources_after"])
        if not report["passed"]:
            raise AssertionError("fixed complete qualification")
    except BaseException as error:
        primary, trace = error, error.__traceback__
        report["passed"] = False
        report["primary_error"] = {"type": type(error).__name__, "message": str(error)[:4096],
                                   "traceback": traceback.format_exc()[-32768:]}
    finally:
        if freeze is not None:
            try:
                report["sources_after"] = source_check(Path(args.source_root), freeze)
            except BaseException as error:
                report["passed"] = False
                report["retention_errors"].append({"phase": "source-after", "type": type(error).__name__})
                if primary is None:
                    primary, trace = error, error.__traceback__
        report["wall_seconds"] = time.perf_counter() - start
        try:
            from .bounded_codec import metrics
            report["codec_metrics"] = metrics()
        except BaseException as error:
            report["retention_errors"].append({"phase": "metrics", "type": type(error).__name__})
        try:
            save(output / "QUALIFICATION.json", report)
        except BaseException as error:
            report["retention_errors"].append({"phase": "save", "type": type(error).__name__})
            if primary is None:
                primary, trace = error, error.__traceback__
        if primary is not None:
            raise primary.with_traceback(trace)
        if report["retention_errors"]:
            raise RuntimeError("qualification evidence retention failed")

if __name__ == "__main__":
    main()
