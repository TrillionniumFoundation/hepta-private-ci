"""Normal single-process qualification; publication admission precedes candidate import."""
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-omni-jieba-source-282018167c22-v1")
HERE, OUT, CACHE = ROOT / "candidate_v1", ROOT / "qualification_run_v1", ROOT / "qualification_cache_v1"


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path):
    path = Path(path)
    before = path.lstat()
    require(path.is_file() and not path.is_symlink() and before.st_nlink == 1, "ordinary_single_link_file")
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "identity_read_unchanged")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def run():
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    require(not OUT.exists() and not CACHE.exists(), "unique_absent_output_and_cache")
    OUT.mkdir()
    CACHE.mkdir()
    report, io_failures, pins = {"passed": False, "actual_exit_requires_H_terminal": True}, [], {}
    log = None
    def record(value):
        try:
            raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
            require(log.tell() + len(raw) <= 1 << 20, "qualification_log_bound")
            log.write(raw)
            log.flush()
            os.fsync(log.fileno())
        except BaseException as exc:
            io_failures.append({"type": type(exc).__name__, "message": str(exc)})
            raise
    def audit(event, args):
        if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.exec",
                "os.posix_spawn", "os.posix_spawnp", "resource.setrlimit"):
            raise RuntimeError("qualification_forbidden_external_operation:" + event)
    try:
        require(len(sys.argv) == 5 and sys.flags.isolated and sys.flags.no_site and
                sys.flags.dont_write_bytecode and not sys.flags.optimize and
                sys.pycache_prefix == str(CACHE), "fixed_isolated_entry")
        bind_path = HERE / "SOURCE_BINDINGS.json"
        require(identity(bind_path)["sha256"] == sys.argv[1], "actual_binding_sha")
        bound = json.loads(bind_path.read_bytes())
        require(list(sys.version_info[:3]) == bound["runtime"]["version"] and
                str(Path(sys.executable).resolve(strict=True)) == bound["runtime"]["executable"],
                "fixed_python_runtime")
        pins = {**bound["runtime"]["files"], **{str(HERE / n): v for n, v in bound["sources"].items()},
                bound["archive"]["path"]: bound["archive"]["identity"]}
        require(all(identity(p) == v for p, v in pins.items()), "all_inputs_before_import")
        require(set(p.name for p in (HERE / "source").iterdir()) ==
                {"official_wheels.py", "loaded_closure.py", "torch_overlay.py"} and
                set(p.name for p in (HERE / "qualification").iterdir()) ==
                {"RUNNER.py", "fixtures.py", "check_jieba.py", "PROTOCOL.md"}, "exact_import_directories")
        receipt_path = Path(sys.argv[2])
        require(identity(receipt_path)["sha256"] == sys.argv[3], "publication_receipt_identity")
        receipt = json.loads(receipt_path.read_bytes())
        expected = {**bound["sources"], "SOURCE_BINDINGS.json": identity(bind_path)}
        require(receipt["schema"] == "hepta.omni.jieba-source.publication.v1" and
                receipt["source_publication"] == sys.argv[4] and len(sys.argv[4]) == 40 and
                receipt["actual_ref"]["exit_code"] == 0 and
                receipt["actual_ref"]["observed_commit"] == sys.argv[4] and
                set(receipt["files"]) == set(expected), "actual_source_publication")
        for name, row in expected.items():
            got = receipt["files"][name]
            require(got["bytes"] == row["bytes"] and got["sha256"] == row["sha256"] and
                    got["content_readback_equal"] is True and got["git_blob_readback_equal"] is True,
                    "published_source_readback:" + name)
        sys.addaudithook(audit)
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("qualification_deadline")))
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 100 - (time.monotonic_ns() - started) / 1e9))
        log = (OUT / "records.jsonl").open("xb")
        sys.path[:0] = [str(HERE / "source"), str(HERE / "qualification")]
        import check_jieba
        report["qualification"] = check_jieba.run(OUT / "fixtures", bound["archive"]["path"],
                                                   started / 1e9 + 100, record)
        allowed = set(pins)
        for name, module in list(sys.modules.items()):
            filename = vars(module).get("__file__") if module is not None else None
            if filename:
                require(str(Path(filename).resolve(strict=True)) in allowed, "unbound_loaded_module:" + name)
        for line in Path("/proc/self/maps").read_text().splitlines():
            parts = line.split(maxsplit=5)
            if len(parts) == 6 and parts[5].startswith("/"):
                require(not parts[5].endswith(" (deleted)") and
                        str(Path(parts[5]).resolve(strict=True)) in allowed, "unbound_native_mapping")
        require(all(identity(p) == v for p, v in pins.items()), "all_inputs_after_qualification")
        require(not list(CACHE.iterdir()) and not io_failures, "empty_cache_and_no_log_failure")
        report.update(passed=True, source_publication=sys.argv[4], input_count=len(pins), inputs_unchanged=True)
    except BaseException as exc:
        report.update(passed=False, failure={"type": type(exc).__name__, "message": str(exc)},
                      traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if log is not None:
            try:
                log.close()
            except BaseException as exc:
                io_failures.append({"type": type(exc).__name__, "message": str(exc)})
        if pins:
            try:
                report["final_input_identity_equal"] = all(identity(p) == v for p, v in pins.items())
                if not report["final_input_identity_equal"]:
                    report["passed"] = False
            except BaseException as exc:
                report["passed"] = False
                report["final_identity_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if io_failures:
            report["passed"] = False
        report.update(io_failures=io_failures, elapsed_ns_before_result=time.monotonic_ns() - started,
                      cpu_ns_before_result=time.process_time_ns() - cpu)
        write(OUT / "RESULT.json", report)
        members = {str(p.relative_to(OUT)): identity(p) for p in sorted(OUT.rglob("*")) if p.is_file()}
        require(sum(v["bytes"] for v in members.values()) <= 64 << 20, "qualification_total_output_bound")
        write(OUT / "MANIFEST.json", {"files": members, "bytes": sum(v["bytes"] for v in members.values())})
    print(json.dumps({"passed": report["passed"], "cases": len(report.get("qualification", {}).get("cases", [])),
                      "output": str(OUT)}, separators=(",", ":")), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run())
