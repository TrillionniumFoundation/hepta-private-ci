#!/usr/bin/env python3
"""One reviewed main-port qualification. This file is frozen, not yet executed."""
import hashlib, json, os, pathlib, shutil, signal, stat, subprocess, sys, time
import xml.etree.ElementTree as ET

ROOT = pathlib.Path("/home/qian-qi/hepta-main-port-qualification-d01ae8c518bc-v1")
CONTROL = ROOT / "control"
SOURCE = ROOT / "source"
GATE = ROOT / "gate-attempt1"
TARGET = ROOT / "target-rust196-mainport"
CARGO_HOME = ROOT / "cargo-home-mainport"
TMP = pathlib.Path("/tmp/hmp-d01ae8c518bc-v1")
REQUIRED_CODEX = "39f0429c4a4d630cc5ae7ed99b8725ee638d4987"
MAX_LOG_BYTES = 64 * 1024 * 1024

def sha(b):
    return hashlib.sha256(b).hexdigest()

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def read_json(path):
    return json.loads(path.read_bytes())

def git_blob(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()

def tree_id(entries):
    children = {}
    for path, row in entries.items():
        head, sep, tail = path.partition("/")
        if sep:
            children.setdefault(head, {})[tail] = row
        else:
            children[head] = row
    rows = []
    for name, row in children.items():
        if "sha" in row:
            mode, oid, kind = row["mode"], row["sha"], row["type"]
        else:
            mode, oid, kind = "040000", tree_id(row), "tree"
        rows.append((name, mode, oid, kind))
    rows.sort(key=lambda r: (r[0] + ("/" if r[3] == "tree" else "")).encode())
    body = b"".join(
        (("40000" if mode == "040000" else mode) + " " + name).encode()
        + b"\0" + bytes.fromhex(oid)
        for name, mode, oid, kind in rows
    )
    return hashlib.sha1(b"tree " + str(len(body)).encode() + b"\0" + body).hexdigest()

def verify_source(expected):
    actual = {}
    for base, dirs, names in os.walk(SOURCE, followlinks=False):
        for name in list(dirs):
            p = pathlib.Path(base) / name
            if p.is_symlink():
                names.append(name)
                dirs.remove(name)
        for name in names:
            p = pathlib.Path(base) / name
            path = p.relative_to(SOURCE).as_posix()
            st = p.lstat()
            if stat.S_ISLNK(st.st_mode):
                b, mode = os.fsencode(os.readlink(p)), "120000"
            elif stat.S_ISREG(st.st_mode):
                b = p.read_bytes()
                mode = "100755" if st.st_mode & 0o111 else "100644"
            else:
                raise RuntimeError("special source entry: " + path)
            actual[path] = {"mode": mode, "type": "blob", "sha": git_blob(b),
                            "bytes": len(b), "sha256": sha(b)}
    want = {x["path"]: {k: x[k] for k in ("mode", "type", "sha", "bytes", "sha256")}
            for x in expected["entries"]}
    if actual != want:
        changed = sorted(p for p in actual.keys() | want.keys() if actual.get(p) != want.get(p))
        raise RuntimeError("source identity mismatch: " + repr(changed[:20]))
    whole = tree_id(actual)
    code = tree_id({p.removeprefix("codex-rs/"): v for p, v in actual.items()
                    if p.startswith("codex-rs/")})
    if whole != expected["tree"] or code != REQUIRED_CODEX:
        raise RuntimeError("physical execution tree mismatch")
    return {"physical_tree": whole, "codex_tree": code, "paths": len(actual),
            "bytes": sum(x["bytes"] for x in actual.values())}

def read_allowed_input(row):
    src = pathlib.Path(row["source"])
    if str(src.resolve()) != row["resolved"]:
        raise RuntimeError("input owner path changed: " + row["source"])
    if not src.is_file():
        raise RuntimeError("ordinary cache input missing: " + row["source"])
    b = src.read_bytes()
    if len(b) != row["bytes"] or sha(b) != row["sha256"]:
        raise RuntimeError("ordinary cache input changed: " + row["source"])
    return b

def prepare_cache(inputs):
    if CARGO_HOME.exists():
        raise RuntimeError("fresh Cargo input layout already exists")
    CARGO_HOME.mkdir(mode=0o700)
    created = []
    for row in inputs["files"]:
        path = pathlib.PurePosixPath(row["destination"])
        if path.is_absolute() or ".." in path.parts:
            raise RuntimeError("unsafe cache destination")
        b = read_allowed_input(row)
        dest = CARGO_HOME / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if row["strategy"] == "archive-link":
            dest.symlink_to(row["resolved"])
        elif row["strategy"] == "private-copy":
            with dest.open("xb") as f:
                f.write(b)
            dest.chmod(0o444)
        else:
            raise RuntimeError("unknown cache strategy")
        created.append({"destination": row["destination"], "strategy": row["strategy"],
                        "sha256": row["sha256"], "bytes": row["bytes"]})
    # Only this private Cargo home receives writable checkouts/extracted sources.
    # The ordinary source cache is never chmod'ed, replaced, linked with hard links,
    # or passed as CARGO_HOME. Archive links are inputs, not an OS sandbox promise.
    return created

def current_cgroup():
    relative = None
    for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            relative = line[3:]
    if relative is None or ".." in pathlib.PurePosixPath(relative).parts:
        raise RuntimeError("no cgroup v2 identity")
    p = pathlib.Path("/sys/fs/cgroup") / relative.lstrip("/")
    out = {"path": str(p)}
    for name in ("cpu.max", "cpu.stat", "memory.max", "memory.current", "memory.events"):
        out[name] = (p / name).read_text().strip()
    quota, period = out["cpu.max"].split()
    if quota == "max" or int(quota) * 100 != int(period) * 200:
        raise RuntimeError("actual CPUQuota is not 200 percent")
    if out["memory.max"] == "max" or int(out["memory.max"]) != 16 * 1024**3:
        raise RuntimeError("actual MemoryMax is not 16 GiB")
    return out

def no_applicable_retirement(plan):
    records = []
    for marker in plan["known_input_markers"]:
        p = pathlib.Path(marker["path"])
        b = p.read_bytes()
        if sha(b) != marker["sha256"]:
            raise RuntimeError("known ordinary-input retirement contract changed")
        records.append({"path": str(p), "sha256": sha(b)})
    # Narrow check of this new event only. Never traverse any old target.
    for p in ROOT.iterdir():
        if p.is_file() and any(s in p.name.upper() for s in ("RETIRED", "CLEANUP", "CANCEL")):
            raise RuntimeError("new event has a cleanup/cancel marker: " + p.name)
    if TARGET.exists() or TARGET.is_symlink():
        raise RuntimeError("fresh target already exists")
    return records

def gate():
    start = time.monotonic()
    if GATE.exists():
        raise RuntimeError("one-shot gate directory already exists")
    GATE.mkdir(mode=0o700)
    result = {"completed": False, "gate_qualified": False, "cargo_started": False,
              "source_scope": "physical execution tree, not complete latest main research/tools",
              "external_authority_required": "H process exit 0; no cancellation/timeout; sealed full log and JUnit",
              "original_c75_qualification": "65 PASS + 1 TERM + 58 not run, unchanged",
              "followup_cargo_attempts": 0}
    child = None
    try:
        freeze = read_json(CONTROL / "CONTROL_FREEZE.json")
        for row in freeze["files"]:
            b = (CONTROL / row["path"]).read_bytes()
            if len(b) != row["bytes"] or sha(b) != row["sha256"]:
                raise RuntimeError("control file identity changed: " + row["path"])
        plan = read_json(CONTROL / "EXECUTION_PLAN.json")
        source_manifest = read_json(CONTROL / "EXECUTION_SOURCE_MANIFEST.json")
        result["source_before"] = verify_source(source_manifest)
        result["known_input_markers"] = no_applicable_retirement(plan)
        result["affinity"] = sorted(os.sched_getaffinity(0))
        if result["affinity"] != [1, 2, 3, 4]:
            raise RuntimeError("actual affinity is not CPU1..4")
        result["cgroup_before"] = current_cgroup()
        mem = {k: int(v.split()[0]) for k, v in
               (line.split(":", 1) for line in pathlib.Path("/proc/meminfo").read_text().splitlines())}
        disk = shutil.disk_usage(ROOT)
        result["meminfo_kib"] = mem
        result["disk_free_bytes"] = disk.free
        if mem["MemAvailable"] * 1024 < 32 * 1024**3 or disk.free < 64 * 1024**3:
            raise RuntimeError("fresh RAM/disk admission failed")
        for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                    "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_TARGET"):
            if os.environ.get(key):
                raise RuntimeError("unexpected inherited build override: " + key)
        overrides = {k: v for k, v in os.environ.items() if k.startswith("CARGO_PROFILE_")}
        if overrides:
            raise RuntimeError("unexpected inherited Cargo profile override")
        ps = subprocess.run(["/usr/bin/ps", "-eo", "pid,ppid,comm"], capture_output=True, text=True, timeout=10)
        result["other_rust_process_names"] = [
            x for x in ps.stdout.splitlines()
            if any(v in x.lower() for v in ("cargo", "rustc", "nextest", "clippy", "rustfmt"))]
        # Other jobs are recorded, not killed or automatically treated as a global ban.
        if TMP.exists() or TMP.is_symlink():
            raise RuntimeError("fresh short TMPDIR already exists")
        TMP.mkdir(mode=0o700)
        inputs = read_json(CONTROL / "CACHE_INPUTS.json")
        result["cache_layout"] = prepare_cache(inputs)
        TARGET.mkdir(mode=0o700)
        target_stat = TARGET.stat()
        result["target_identity"] = {"path": str(TARGET), "device": target_stat.st_dev,
                                     "inode": target_stat.st_ino}
        evidence = ROOT / "native-wire"
        if evidence.exists():
            raise RuntimeError("fresh native evidence directory already exists")
        evidence.mkdir(mode=0o700)
        env = dict(os.environ)
        env.update(plan["environment"])
        env["HEPTA_G4_TRIAL_EVIDENCE_DIR"] = str(evidence)
        argv = plan["normal_argv"]
        result["normal_argv"] = argv
        result["build_environment"] = {k: env.get(k) for k in plan["environment"]}
        result["compiler_identity"] = []
        for tool, args in [(plan["rustc"], ["--version"]), (plan["just"], ["--version"]),
                           (plan["nextest"], ["--version"])]:
            p = subprocess.run([tool, *args], env=env, capture_output=True, text=True, timeout=10)
            if p.returncode:
                raise RuntimeError("tool version preflight failed")
            result["compiler_identity"].append({"argv": [tool, *args], "stdout": p.stdout.strip()})
        save(GATE / "START.json", dict(result, event_started_unix_ns=time.time_ns()))
        result["cargo_started"] = True
        print(json.dumps({"phase": "normal-just-test-start", "argv": argv,
                          "full_log": str(GATE / "gate.log")}), flush=True)
        with (GATE / "gate.log").open("xb", buffering=0) as log:
            child = subprocess.Popen(argv, cwd=SOURCE, env=env, stdout=log,
                                     stderr=subprocess.STDOUT)
            result["child_pid"] = child.pid
            result["child_exit_code"] = child.wait()
            os.fsync(log.fileno())
        log_bytes = (GATE / "gate.log").stat().st_size
        result["log_budget_post_return"] = {"threshold_bytes": MAX_LOG_BYTES,
                                            "actual_bytes": log_bytes,
                                            "within_threshold": log_bytes <= MAX_LOG_BYTES,
                                            "hard_live_limit": False}
        result["gate_log"] = {"bytes": log_bytes,
                              "sha256": sha((GATE / "gate.log").read_bytes())}
        result["source_after"] = verify_source(source_manifest)
        junit = TARGET / "nextest/local/junit.xml"
        if not junit.is_file():
            raise RuntimeError("normal local profile JUnit missing")
        raw = junit.read_bytes()
        (GATE / "native-junit.xml").write_bytes(raw)
        result["junit"] = {"source_path": str(junit), "bytes": len(raw), "sha256": sha(raw)}
        cases = ET.fromstring(raw).findall(".//testcase")
        observed = {}
        for case in cases:
            name = case.attrib["name"]
            if name in observed:
                raise RuntimeError("duplicate JUnit test name")
            observed[name] = {
                "failed": case.find("failure") is not None or case.find("error") is not None,
                "skipped": case.find("skipped") is not None,
            }
        roster = read_json(CONTROL / "OWNER_TEST_ROSTER.json")
        expected = {x["module"] for x in roster if not x["ignored"]}
        helpers = {x["module"] for x in roster if x["ignored"]}
        actual = {k for k, v in observed.items() if not v["skipped"]}
        result["roster"] = {"expected_active": len(expected), "expected_helpers": len(helpers),
                            "junit_cases": len(observed), "actual_active": len(actual),
                            "missing": sorted(expected - actual), "unexpected": sorted(actual - expected),
                            "failed": sorted(k for k, v in observed.items() if v["failed"]),
                            "skipped_names": sorted(k for k, v in observed.items() if v["skipped"])}
        # Preserve all normal retry evidence in full log; JUnit reports final status.
        if (result["child_exit_code"] != 0 or actual != expected or result["roster"]["failed"]
                or not result["log_budget_post_return"]["within_threshold"]):
            raise RuntimeError("normal gate or exact active roster failed")
        if any(k not in helpers for k, v in observed.items() if v["skipped"]):
            raise RuntimeError("unexpected JUnit skip")
        result["native_wires"] = []
        for name in ("native-g4-initial.json", "native-g4-current.json", "native-g4-no-change.json"):
            p = evidence / name
            b = p.read_bytes()
            result["native_wires"].append({"path": str(p), "bytes": len(b), "sha256": sha(b)})
        result["cgroup_after"] = current_cgroup()
        result["gate_qualified"] = True
        result["completed"] = True
    except BaseException as exc:
        result["completed"] = False
        result["gate_qualified"] = False
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
        if child is not None and child.poll() is None:
            result["child_still_running_at_wrapper_error"] = child.pid
            result["requires_external_owned_job_reconciliation"] = True
    finally:
        result["wall_seconds"] = time.monotonic() - start
        result["finished_unix_ns"] = time.time_ns()
        save(GATE / "RESULT.json", result)
    print(json.dumps({k: result.get(k) for k in
                      ("completed", "gate_qualified", "cargo_started", "child_exit_code",
                       "wall_seconds", "roster", "error")}), flush=True)
    return 0 if result["completed"] and result["gate_qualified"] else 1

if __name__ == "__main__":
    raise SystemExit(gate())
