"""One actual retained-prefix exact-loss call; no oracle or previous kernel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

sys.dont_write_bytecode = True
SOURCE_SHA = "b3dc75de0a16c46e72d771ea6b85bdb2404d22df5ba57a954bf38b899360222e"
LIBRARY_SHA = "b8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83"
CASE = "accepted-first-a-prefix"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(path, maximum=8 << 20):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
            "bounded single-link original")
    raw = path.read_bytes()
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(fields(before) == fields(after) and len(raw) == before.st_size, "original changed")
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(value):
    raw = read(value["path"])
    require(value["bytes"] == len(raw) and value["sha256"] == sha(raw), "original FilePin")
    return raw


def source_guard(value):
    manifest = json.loads(pin(value))
    require(value["sha256"] == SOURCE_SHA and len(manifest["source_files"]) == 16, "original sixteen sources")
    for item in manifest["source_files"]:
        rel = Path(item["path"])
        require(not rel.is_absolute() and ".." not in rel.parts, "original relative source")
        pin({**item, "path": str(Path(value["path"]).parent / rel)})


def main():
    started, cpu0 = time.monotonic_ns(), time.process_time_ns()
    p = argparse.ArgumentParser()
    for name in ("config", "root-go", "input", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("config-sha256", "root-go-sha256", "input-sha256"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--deadline-ns", required=True, type=int)
    args = p.parse_args()
    args.output.mkdir()
    native, source_intact, save_json = None, False, None
    source_failure_observed, source_proof_lost = False, False
    config, config_raw, go_raw = None, None, None
    result = {"schema": "hepta.mem.exact-loss.prefix-child.v1", "status": "FAIL",
              "case_id": CASE, "compiler_f0": 0, "old_kernels": 0, "Reader": 0}
    def guard_sources():
        nonlocal source_intact, source_failure_observed
        try:
            require(config is not None, "fixed source inputs available")
            source_guard(config["source_manifest"])
            require(pin(config["native_child"]) == read(__file__)
                    and pin(config["python"]) == read(sys.executable)
                    and config["library"]["sha256"] == LIBRARY_SHA
                    and read(args.config) == config_raw and read(args.root_go) == go_raw,
                    "complete fixed sources and inputs")
            pin(config["library"])
        except BaseException:
            source_failure_observed = True
            source_intact = False
            raise
        source_intact = not source_failure_observed
    try:
        require(sys.flags.isolated and sys.flags.no_site and sys.flags.optimize == 0,
                "fixed isolated interpreter")
        require(0 < args.deadline_ns - started <= 30_000_000_000, "same original child deadline")
        forbidden = [k for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "PYTHONHOME", "PYTHONPATH",
                                 "PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONOPTIMIZE") if os.environ.get(k)]
        require(not forbidden, "loader override")
        config_raw, go_raw = read(args.config), read(args.root_go)
        require(sha(config_raw) == args.config_sha256 and sha(go_raw) == args.root_go_sha256, "root inputs")
        config, go = json.loads(config_raw), json.loads(go_raw)
        require(go["schema"] == "hepta.mem.exact-loss.prefix-go.v1" and go["decision"] == "GO"
                and go["config_sha256"] == args.config_sha256 and go["native_call_cap"] == 1
                and go["source_manifest_sha256"] == SOURCE_SHA and go["library_sha256"] == LIBRARY_SHA,
                "separate actual one-prefix GO")
        guard_sources()
        sys.path.insert(0, str(Path(config["source_manifest"]["path"]).parent / "source"))
        from exact_native import ExactLossNativeV1, save_json
        from exact_wire import verify_binding
        raw = read(args.input, 192)
        require(len(raw) == 192 and sha(raw) == args.input_sha256, "actual owner-decoded input")
        verify_binding(raw)
        for name, bound in (("CPU", 30), ("AS", 512 << 20), ("FSIZE", 4 << 20), ("NOFILE", 64), ("CORE", 0)):
            old = resource.getrlimit(getattr(resource, "RLIMIT_" + name))
            new = [bound if x == resource.RLIM_INFINITY else min(x, bound) for x in old]
            resource.setrlimit(getattr(resource, "RLIMIT_" + name), (min(new), new[1]))
        require(time.monotonic_ns() < args.deadline_ns, "deadline before one library")
        try:
            native = ExactLossNativeV1(config["library"]["path"], LIBRARY_SHA, args.output / "native")
            save_json(args.output / "DISPATCH_INTENT.json", {
                "input_sha256":args.input_sha256, "root_go_sha256":args.root_go_sha256,
                "original_deadline_ns":args.deadline_ns, "native_call_cap":1, "automatic_retry":False})
            require(native.begun == native.returned == 0, "no earlier call")
            status, _, _, returned = native.invoke(
                {"case_id":CASE,"raw":raw,"output_capacity":192,"workspace_length":0}, args.deadline_ns)
        except BaseException:
            source_proof_lost = True
            raise
        require(status == 192 and native.begun == native.returned == 1, "single successful actual return")
        require(returned["call_returned_monotonic_ns"] < args.deadline_ns, "original return deadline")
        guard_sources()
        result["status"] = "PASS"
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        try:
            guard_sources()
        except BaseException:
            source_intact = False
            result["source_after_error"] = traceback.format_exc()
        confirmed = 0
        try:
            case = args.output / "native" / CASE
            returned = json.loads(read(case / "RETURN.json"))
            after = [read(case / (name + ".after.bin"), 224) for name in ("input", "output", "workspace")]
            if (returned["return_confirmed"] is True and returned["native_calls"] == 1
                    and returned["library"]["sha256"] == LIBRARY_SHA
                    and [sha(x) for x in after] == returned["after_sha256"]):
                confirmed = 1
        except BaseException:
            pass
        observed = time.monotonic_ns()
        if not source_intact or source_proof_lost or confirmed != 1 or observed >= args.deadline_ns:
            result["status"] = "FAIL"
        result.update(started_monotonic_ns=started, observed_monotonic_ns=observed,
            original_deadline_ns=args.deadline_ns, wall_ns_before_result=observed-started,
            process_cpu_ns_before_result=time.process_time_ns()-cpu0, source_intact=source_intact,
            source_failure_observed=source_failure_observed, source_proof_lost=source_proof_lost,
            native_call_interval=[confirmed, 1 if source_intact and not source_proof_lost else None],
            native_begin=None if native is None else native.begun,
            final_write_and_exit_tail_require_parent=True, automatic_retry=False)
        def retain(path, value):
            data = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
            with path.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        retain(args.output / "RESULT.json", result)
        observed = time.monotonic_ns()
        terminal = {"status":"PASS" if result["status"] == "PASS" and observed < args.deadline_ns else "FAIL",
            "result_sha256":sha(read(args.output / "RESULT.json")), "observed_monotonic_ns":observed,
            "original_deadline_ns":args.deadline_ns, "tail_unmeasured":True}
        retain(args.output / "OBSERVED.json", terminal)
    return 0 if terminal["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
