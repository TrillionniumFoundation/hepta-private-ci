import datetime
import difflib
import hashlib
import json
import os
import pathlib
import re
import resource
import shutil
import subprocess
import sys
import time

root = pathlib.Path("/home/alex/work/hepta-ordinary-mcp-v2-ed6d")
plan_raw = (root / "NATIVE_PLAN_001.json").read_bytes()
plan = json.loads(plan_raw)
repo = pathlib.Path(plan["repository"])
cwd = repo / "codex-rs"
out = root / plan["qualification_id"]
out.mkdir(exist_ok=False)
started = time.monotonic()
env = dict(os.environ)
env.update(plan["environment"])
env.update(PATH=plan["path_prefix"] + ":" + env.get("PATH", ""),
           CARGO_TARGET_DIR=plan["target"], TMPDIR=plan["tmpdir"],
           HEPTA_COGNITIVE_TEST_CODEX_EXE=str(root / "runtime/codex"),
           CARGO_BIN_EXE_test_streamable_http_server=str(root / "runtime/test_streamable_http_server"))
tmpdir = pathlib.Path(plan["tmpdir"])
tmpdir.mkdir(mode=0o700, exist_ok=False)
manifest_path = root / "source-preparation-001/CANDIDATE_MANIFEST.json"
manifest_raw = manifest_path.read_bytes()
manifest = json.loads(manifest_raw)
expected = {row["path"] for row in manifest["files"]}
receipt = {"schema": "hepta.ordinary-mcp.native-receipt.v1",
           "plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
           "source_parent": plan["source_parent"], "published_candidate": plan["published_candidate"],
           "native_attempts": 0, "test_execution_observed": False, "commands": [],
           "admission": [], "completed": False, "tests_after_fix_or_fmt": False,
           "scope": plan["scope"]}

def sha(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def write(name, value):
    path = out / name
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)

def save():
    write("RECEIPT.json", receipt)

def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True)

def changed_paths():
    return set(git("diff", "--name-only").splitlines()) | set(git("ls-files", "--others", "--exclude-standard").splitlines())

def snapshot():
    paths = sorted(expected | {x["path"] for x in manifest["source_inputs"]})
    return [{"path": p, "sha256": sha(repo / p), "bytes": (repo / p).stat().st_size} for p in paths]

def copy_sources(label, paths):
    for p in sorted(paths):
        source = repo / p
        if source.is_file():
            dest = out / label / p
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(source.read_bytes())

def cgroup():
    line = next(x for x in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
    path = pathlib.Path("/sys/fs/cgroup") / line.split(":", 2)[2].lstrip("/")
    return {"path": str(path), **{name: (path / name).read_text().strip() for name in
            ("memory.max", "memory.current", "memory.peak", "memory.events", "cpu.max")}}

def resources():
    available = int(next(x.split()[1] for x in pathlib.Path("/proc/meminfo").read_text().splitlines()
                         if x.startswith("MemAvailable:"))) * 1024
    return {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "memavailable_bytes": available, "free_disk_bytes": shutil.disk_usage(root).free}

def owned_bytes():
    result = subprocess.run(["du", "-s", "-B1", "--", str(root), str(tmpdir)],
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError("owned disk measurement failed: " + result.stderr[:1000])
    return sum(int(line.split()[0]) for line in result.stdout.splitlines())

def stop_owned(reason, detail):
    receipt["stop_requested"] = {"reason": reason, "detail": detail, "unit": unit}
    save()
    subprocess.run(["/usr/bin/systemctl", "--user", "--no-block", "stop", unit], check=True, timeout=10)
    raise SystemExit(75)

def source_unchanged():
    assert git("rev-parse", "HEAD").strip() == plan["source_parent"]
    assert snapshot() == receipt["source_before"], "source changed during tests"
    assert changed_paths() == expected, "changed path set differs"

def finalize_sources():
    current = changed_paths()
    copy_sources("final-source", current | expected)
    receipt["source_at_exit"] = snapshot()
    receipt["final_git_status"] = git("status", "--porcelain")
    receipt["unexpected_changed_paths"] = sorted(current - expected)
    full = []
    post = []
    for p in sorted(current | expected):
        path = repo / p
        after = path.read_text() if path.is_file() else ""
        old = subprocess.run(["git", "show", plan["source_parent"] + ":" + p],
                             cwd=repo, env=env, capture_output=True, text=True)
        before = old.stdout if old.returncode == 0 else ""
        full.extend(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                    fromfile="a/" + p if old.returncode == 0 else "/dev/null", tofile="b/" + p))
        tested_path = out / "source-at-admission" / p
        if tested_path.exists():
            tested = tested_path.read_text()
            post.extend(difflib.unified_diff(tested.splitlines(keepends=True), after.splitlines(keepends=True),
                        fromfile="tested/" + p, tofile="final/" + p))
    (out / "FINAL_SOURCE.patch").write_text("".join(full))
    (out / "POST_TEST_FIX_FMT.patch").write_text("".join(post))
    receipt["final_patch_sha256"] = sha(out / "FINAL_SOURCE.patch")
    receipt["post_test_fix_fmt_patch_sha256"] = sha(out / "POST_TEST_FIX_FMT.patch")

save()
try:
    assert hashlib.sha256(manifest_raw).hexdigest() == plan["candidate_manifest_sha256"]
    assert sha(root / "source-preparation-001/RECEIPT.json") == plan["source_preparation_receipt_sha256"]
    assert sha(root / "runtime-validation-001/RECEIPT.json") == plan["runtime_validation_receipt_sha256"]
    assert sha(root / "source-completion-001/RECEIPT.json") == plan["source_completion_receipt_sha256"]
    assert git("rev-parse", "HEAD").strip() == plan["source_parent"]
    assert changed_paths() == expected
    for row in manifest["files"]:
        assert sha(repo / row["path"]) == row["sha256"], row["path"]
    for row in manifest["source_inputs"]:
        assert sha(repo / row["path"]) == row["sha256"], row["path"]
    assert sha(plan["nextest_path"]) == plan["nextest_sha256"]
    for name, digest in plan["binary_sha256"].items():
        assert sha(root / "runtime" / name) == digest, name
    receipt["source_before"] = snapshot()
    copy_sources("source-at-admission", expected)
    receipt["rustc"] = subprocess.check_output(["rustc", "-vV"], cwd=cwd, env=env, text=True)
    assert receipt["rustc"].startswith("rustc 1.96.0 ")
    cg = cgroup()
    quota, period = cg["cpu.max"].split()
    assert cg["memory.max"] == str(plan["hard_memory_max_bytes"])
    assert quota != "max" and int(quota) <= int(period)
    unit = pathlib.Path(cg["path"]).name
    assert unit.startswith("hepta-runtime-job-") and unit.endswith(".service")
    receipt["initial_cgroup"] = cg
    receipt["environment_overrides"] = {k: env[k] for k in
        [*plan["environment"], "PATH", "CARGO_TARGET_DIR", "TMPDIR",
         "HEPTA_COGNITIVE_TEST_CODEX_EXE", "CARGO_BIN_EXE_test_streamable_http_server"]}
    receipt["sandbox_environment_unchanged"] = True
    receipt["runner_sha256"] = sha(root / "NATIVE_QUALIFY_001.py")
    entry_start = time.monotonic()
    while True:
        current = resources()
        elapsed = time.monotonic() - entry_start
        eligible = (current["memavailable_bytes"] >= plan["minimum_memavailable_bytes"]
                    and current["free_disk_bytes"] >= plan["minimum_disk_free_bytes"])
        receipt["admission"].append({"elapsed_seconds": elapsed, **current, "eligible": eligible})
        save()
        if eligible:
            break
        if elapsed >= plan["entry_wait_maximum_seconds"]:
            receipt["status"] = "blocked_before_test"
            save()
            print(json.dumps({"status": receipt["status"], "native_attempts": 0, "receipt": str(out / "RECEIPT.json")}), flush=True)
            raise SystemExit(3)
        time.sleep(min(plan["entry_poll_seconds"], plan["entry_wait_maximum_seconds"] - elapsed))
    initial_owned = owned_bytes()
    receipt["initial_owned_bytes"] = initial_owned
    receipt["native_attempts"] = 1
    save()
    for command in plan["commands"]:
        label, argv = command["label"], command["argv"]
        is_test = "expected_test_count" in command
        if is_test:
            source_unchanged()
        before = resources()
        if before["free_disk_bytes"] < plan["disk_floor_bytes"]:
            stop_owned("disk_floor", before)
        growth = owned_bytes() - initial_owned
        if growth > plan["maximum_owned_growth_bytes"]:
            stop_owned("owned_growth_budget", {"growth_bytes": growth})
        if time.monotonic() - started > plan["overall_timeout_seconds"] - 60:
            stop_owned("overall_deadline", {"elapsed_seconds": time.monotonic() - started})
        receipt["current_stage"] = {"label": label, "argv": argv, "before": before}
        save()
        print(json.dumps({"starting": label, "resource": before}), flush=True)
        stage_start = time.monotonic()
        min_free = before["free_disk_bytes"]
        stdout_path, stderr_path = out / (label + ".stdout.log"), out / (label + ".stderr.log")
        with stdout_path.open("wb") as so, stderr_path.open("wb") as se:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=so, stderr=se)
            while process.poll() is None:
                free = shutil.disk_usage(root).free
                min_free = min(min_free, free)
                if free < plan["disk_floor_bytes"]:
                    stop_owned("disk_floor", {"stage": label, "free_disk_bytes": free})
                if time.monotonic() - started > plan["overall_timeout_seconds"] - 60:
                    stop_owned("overall_deadline", {"stage": label, "elapsed_seconds": time.monotonic() - started})
                time.sleep(1)
            so.flush(); se.flush(); os.fsync(so.fileno()); os.fsync(se.fileno())
        text = stderr_path.read_text(errors="replace") + stdout_path.read_text(errors="replace")
        text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
        row = {"label": label, "argv": argv, "returncode": process.returncode,
               "subprocess_wall_seconds": time.monotonic() - stage_start,
               "stdout_sha256": sha(stdout_path), "stderr_sha256": sha(stderr_path),
               "minimum_free_disk_bytes": min_free, "resource_after": resources(),
               "owned_bytes_after": owned_bytes(), "cgroup_after": cgroup(),
               "cumulative_child_maxrss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
        if is_test:
            source_unchanged()
            matches = re.findall(r"(\d+) tests run: (\d+) passed", text)
            row["test_summaries"] = [s for s in text.splitlines() if "Summary" in s or "Starting " in s]
            row["observed_test_counts"] = matches
            row["required_names_passed"] = [name for name in command.get("required_test_names", [])
                if re.search(r"PASS[^\n]*::" + re.escape(name) + r"(?:\s|$)", text)]
            row["qualified"] = (process.returncode == 0
                and (str(command["expected_test_count"]), str(command["expected_test_count"])) in matches
                and len(row["required_names_passed"]) == len(command.get("required_test_names", [])))
            receipt["test_execution_observed"] = receipt["test_execution_observed"] or bool(matches)
        receipt["commands"].append(row)
        save()
        print(json.dumps(row), flush=True)
        if process.returncode or (is_test and not row["qualified"]):
            receipt["status"] = "stage_failed"
            receipt["failed_stage"] = label
            finalize_sources()
            save()
            raise SystemExit(process.returncode or 4)
    receipt["final_diff_check"] = subprocess.run(["git", "diff", "--check"], cwd=repo, env=env).returncode
    finalize_sources()
    assert not receipt["unexpected_changed_paths"], receipt["unexpected_changed_paths"]
    assert receipt["final_diff_check"] == 0
    receipt["status"] = "completed"
    receipt["completed"] = True
    receipt["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save()
    print(json.dumps({"completed": True, "receipt": str(out / "RECEIPT.json"),
                      "receipt_sha256": sha(out / "RECEIPT.json")}), flush=True)
except BaseException as error:
    if receipt.get("status") not in ("completed", "blocked_before_test", "stage_failed"):
        receipt["status"] = "exception"
    receipt["exit_exception"] = {"type": type(error).__name__, "message": str(error)}
    try:
        if "source_before" in receipt:
            finalize_sources()
        save()
    except BaseException:
        pass
    raise
