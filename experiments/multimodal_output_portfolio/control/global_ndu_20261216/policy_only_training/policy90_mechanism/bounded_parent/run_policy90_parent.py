"""Stage exact policy90 originals and supervise one fixed CPU child; no retry."""
import time
START = time.monotonic()
import argparse, hashlib, json, os, resource, signal, stat, sys, types
from pathlib import Path
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-policy90-mechanism-20261217-v1")
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
META = {"manifest_text":{"path":"SOURCE_MANIFEST.json","bytes":8716,"sha256":"1e4050564a4ddfe6abc82af003899da3658a5ba0a4ddcfaaf6664e7466ebd7e3","git_blob":"435f833cc9dc493b369507be6003b99cbc16b136"},"run_text":{"path":"RUN_CANDIDATE.json","bytes":3715,"sha256":"47c5be6b023b905f8e8dc213b8c505235ccb86c0817249a3b5afcdc02c628c51","git_blob":"536594a5eb621da79720cc6241fad3dd2ee5cc02"},"phase_text":{"path":"frozen_phase.py","bytes":5614,"sha256":"20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71","git_blob":"b6e6ffa8e1fad77d9f23b217582d38409198567e"}}
LIMIT, CHILD_END, END = 1 << 20, START + 116, START + 120

def need(ok, message):
    if not ok:
        raise ValueError(message)

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def encoded(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 65536, "bounded parent record")
    return raw

def read(path, cap):
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap, "ordinary bounded file")
    raw, b = path.read_bytes(), path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(a) == fields(b) and len(raw) == a.st_size, "file changed during read")
    return raw

def check_tree(root, table):
    paths = tuple(root.rglob("*"))
    need(not any(p.is_symlink() for p in paths), "no namespace symlinks")
    need({p.relative_to(root).as_posix() for p in paths if p.is_file()} == set(table), "exact file namespace")
    for name, pin in table.items():
        need(ident(read(root / name, LIMIT)) == pin, "staged identity: " + name)

def stage(root, contents, table):
    need(set(contents) == set(table), "exact payload namespace")
    root.mkdir()
    for name, pin in table.items():
        p = Path(name)
        need(not p.is_absolute() and p.as_posix() == name and ".." not in p.parts, "relative stage path")
        raw = contents[name].encode("utf-8")
        need(ident(raw) == pin, "payload original identity: " + name)
        target = root / p
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(raw)
    check_tree(root, table)

def stage_timeout(*unused):
    raise TimeoutError("stage exceeded original absolute deadline")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
         and sys.executable == PYTHON and sys.flags.isolated and sys.dont_write_bytecode
         and not sys.flags.optimize, "fixed isolated interpreter")
    need(sys.orig_argv[1:5] == ["-I", "-B", "-u", "-c"], "fixed direct source invocation")
    source = sys.orig_argv[5].encode()
    need(ident(source)["sha256"] == args.source_sha256, "parent source identity")
    need(TASK.resolve() == TASK and TASK.parent.is_dir() and not TASK.exists() and not TASK.is_symlink(), "fresh owned task")
    os.umask(0o077)
    TASK.mkdir(mode=0o700)
    out = TASK / "run_01"
    out.mkdir()
    (TASK / "run_policy90_parent.py").write_bytes(source)
    report = {"schema": "hepta.policy90.parent.v1", "passed": False, "accepted": False,
              "automatic_retries": 0, "child_started": False, "group_absent": None,
              "whole_seconds": 120, "child_phase_absolute_offset_seconds": 116,
              "cleanup_seconds": 2, "source_identity": ident(source)}
    signal.signal(signal.SIGALRM, stage_timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, CHILD_END - time.monotonic()))
    try:
        groups = [v[3:] for v in Path("/proc/self/cgroup").read_text().splitlines() if v.startswith("0::/")]
        need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2")
        cg = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
        memory, cpu = (cg / "memory.max").read_text().strip(), (cg / "cpu.max").read_text().split()
        need(memory.isdecimal() and 0 < int(memory) <= 1 << 30, "finite MemoryMax <=1 GiB")
        need(len(cpu) == 2 and cpu[0].isdecimal() and 0 < int(cpu[0]) <= int(cpu[1]), "one CPU quota")
        need(os.nice(0) <= 15, "nice cannot be raised")
        os.nice(15 - os.nice(0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
        report["limits"] = {"memory_max_bytes": int(memory), "cpu_max": cpu,
                            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
                            "rlimit_cpu": [30, 31], "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS))}
        raw = sys.stdin.buffer.read(LIMIT + 1)
        report["stdin_identity"] = ident(raw)
        need(0 < len(raw) <= LIMIT and ident(raw)["sha256"] == args.bundle_sha256, "bounded pinned stdin")
        bundle = json.loads(raw)
        need(set(bundle) == {"schema", "manifest_text", "run_text", "phase_text", "sources", "inputs"}
             and bundle["schema"] == "hepta.policy90.stage-bundle.v1", "bundle schema")
        originals = {key: bundle[key].encode() for key in META}
        for key, pin in META.items():
            need(ident(originals[key]) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "metadata identity")
            with (TASK / pin["path"]).open("xb") as f:
                f.write(originals[key])
        manifest, run = json.loads(originals["manifest_text"]), json.loads(originals["run_text"])
        need((len(manifest["sources"]), len(manifest["inputs"]), sum(p["bytes"] for p in manifest["inputs"].values()))
             == (11, 20, 785629), "fixed original workload")
        need(sum(p["bytes"] for p in manifest["sources"].values()) == manifest["source_bytes"]
             == run["source_bytes"] <= 110000, "bounded fixed source closure")
        stage(TASK / "sources", bundle["sources"], manifest["sources"])
        stage(TASK / "inputs", bundle["inputs"], manifest["inputs"])
        report["staged_originals"] = {"sources": manifest["sources"], "inputs": manifest["inputs"], "metadata": META}
        phase = types.ModuleType("policy90_frozen_phase")
        phase.__file__ = str(TASK / "frozen_phase.py")
        exec(compile(originals["phase_text"], phase.__file__, "exec", dont_inherit=True), phase.__dict__)
        remaining = CHILD_END - time.monotonic()
        need(0 < remaining <= 120, "remaining original duration")
        argv = run["argv_template"][:-1] + [repr(remaining)]
        environment = dict(os.environ, **run["environment"], PYTHONDONTWRITEBYTECODE="1")
        os.chdir(TASK)
        signal.setitimer(signal.ITIMER_REAL, 0)
        row = phase.run_phase(argv, environment=environment,
                              logs={"stdout": out / "child.stdout", "stderr": out / "child.stderr"},
                              deadline=CHILD_END, cap=32768)
        report.update(child_started="pid" in row, group_absent=row.get("group_absent"), child_phase=row)
        (out / "child_phase.json").write_bytes(encoded(row))
        need(row["complete"] and row.get("group_absent") is True, "child/group/resource failure")
        check_tree(TASK / "sources", manifest["sources"])
        check_tree(TASK / "inputs", manifest["inputs"])
        for key, pin in META.items():
            need(read(TASK / pin["path"], LIMIT) == originals[key], "metadata after identity")
        need(read(TASK / "run_policy90_parent.py", LIMIT) == source, "parent source after identity")
        verification = json.loads(read(out / "calculation/verification.json", 1 << 18))
        need(verification["complete"] is True and verification["accepted"] is False
             and verification["completed_states"] == 1152, "fixed mechanism result")
        report.update(source_input_after_verified=True, mechanism_complete=True, passed=time.monotonic() < END)
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error)[:2000]}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    report["elapsed_before_publication"] = time.monotonic() - START
    artifacts = {}
    try:
        for p in out.rglob("*"):
            need(not p.is_symlink(), "output symlink")
            if p.is_file():
                artifacts[p.relative_to(out).as_posix()] = ident(read(p, 2 << 20))
        need(set(artifacts) <= {"child.stdout", "child.stderr", "child_phase.json",
                               "calculation/states.jsonl", "calculation/verification.json"}, "unexpected output")
    except BaseException as error:
        report.update(passed=False, inventory_error={"type": type(error).__name__, "message": str(error)[:1000]})
    report["output_identities_before_parent_records"] = artifacts
    def publish():
        usage = {n: resource.getrusage(k) for n, k in (("self", resource.RUSAGE_SELF), ("reaped_children", resource.RUSAGE_CHILDREN))}
        report["usage_before_publication"] = {n: {"user_cpu_seconds": u.ru_utime, "system_cpu_seconds": u.ru_stime,
            "cpu_seconds": u.ru_utime + u.ru_stime, "maxrss_bytes": u.ru_maxrss * 1024} for n, u in usage.items()}
        report.update(aggregate_cpu_seconds=sum(u.ru_utime + u.ru_stime for u in usage.values()),
                      cpu_limit_scope="per process 30/31; no aggregate CPU gate", peak_RSS_values_not_additive=True)
        receipt = encoded(report)
        inventory = dict(artifacts, **{"parent_receipt.json": ident(receipt)})
        index = encoded({"schema": "hepta.policy90.parent-artifacts.v1", "files": inventory,
                         "manifest_excludes_itself": True, "source_and_input_originals_excluded": True})
        if sum(v["bytes"] for v in artifacts.values()) + len(receipt) + len(index) + 512 > 2 << 20:
            report.update(passed=False, output_cap_exceeded=True)
            receipt = encoded(report)
            index = encoded({"files": dict(artifacts, **{"parent_receipt.json": ident(receipt)}),
                             "manifest_excludes_itself": True, "output_cap_exceeded": True})
        (out / "parent_receipt.json").write_bytes(receipt)
        (out / "artifact_manifest.json").write_bytes(index)
    publish()
    if time.monotonic() > END:
        report.update(passed=False, final_deadline_exceeded=True)
        publish()
    print(json.dumps({"passed": report["passed"], "accepted": False, "task": str(TASK)}), flush=True)
    return 0 if report["passed"] and time.monotonic() <= END else 1

if __name__ == "__main__":
    raise SystemExit(main())
