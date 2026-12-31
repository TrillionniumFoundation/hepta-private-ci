"""One bounded ROG phase for the fixed finite-count crate source.

Test, fix and fmt are distinct, one-shot process identities. Only the exact
six-test result permits fix; only successful fix permits fmt. This file does
not prepare a checkout, fetch objects, install tools or dispatch another job.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))

from completion_supervisor import FirstError, supervise
from named_cases import named_cases

SOURCE = "4a5424643b5e002ef8f731ffdec821910bcea628"
TREE = "1bdead691422cacae975e2911d0e16412c71b97d"
PARENT = "cfd765bee95f5beff7a4985ab5b9d11f890d0e39"
ROOT = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/b949_finite_calibration_native_4a542_v1")
REPO = ROOT / "repo"
RUST = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin")
JUST = "/home/qian-qi/.cargo/bin/just"
TOOL_PATHS = (
    JUST, "/home/qian-qi/.cargo/bin/cargo-nextest",
    str(RUST / "rustc"), str(RUST / "cargo"),
    str(RUST / "cargo-clippy"), str(RUST / "rustfmt"), "/usr/bin/python3", "/usr/bin/git",
)
MANIFEST = Path(__file__).with_name("SOURCE_MANIFEST.json")
MANIFEST_SHA256 = "17318702b21dbe28e412642a90f6990058831ed47f5dff7e610eb7afe12da97d"
BINARY = "codex-hepta-bellman-operator"
FILTER = "research_count_confidence::tests::"
PHASES = ("test", "fix", "fmt")
MAX_LOG = 64 * 1024 * 1024


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


def load_regular(path, bound=1024 * 1024):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > bound:
            raise ValueError("bounded regular input required")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(bound + 1)
        after = os.fstat(descriptor)
        if (len(raw) != before.st_size or len(raw) > bound or
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
            raise ValueError("input changed during read")
        return raw
    finally:
        os.close(descriptor)


def ident(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > 1024 * 1024 * 1024:
            raise ValueError("bounded regular identity input required")
        sha = hashlib.sha256()
        blob = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
        count = 0
        while True:
            part = os.read(descriptor, 1024 * 1024)
            if not part:
                break
            count += len(part)
            if count > before.st_size:
                raise ValueError("identity input grew")
            sha.update(part)
            blob.update(part)
        after = os.fstat(descriptor)
        if count != before.st_size or (
                before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("identity input changed")
        return {"bytes": count, "sha256": sha.hexdigest(), "git_blob": blob.hexdigest()}
    finally:
        os.close(descriptor)


def git(*args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(
        ["/usr/bin/git", "-c", "protocol.allow=never", *args],
        cwd=REPO, env=env, stdin=subprocess.DEVNULL, timeout=15,
    ).decode("utf-8")


def command(phase):
    if phase == "test":
        return [JUST, "test", "--locked", "-p", BINARY, "--lib", FILTER, "--test-threads=1"]
    if phase == "fix":
        return [JUST, "fix", "--locked", "-p", BINARY]
    if phase == "fmt":
        return [JUST, "fmt", "--base", PARENT]
    raise ValueError("unknown phase")


def source_state(manifest, phase):
    if (git("rev-parse", "--show-toplevel").strip() != str(REPO)
            or git("rev-parse", "HEAD").strip() != SOURCE
            or git("rev-parse", "HEAD^{tree}").strip() != TREE
            or git("show", "-s", "--format=%P", "HEAD").split() != [PARENT]):
        raise ValueError("exact fixed source checkout required")
    if git("ls-files", "--others", "--exclude-standard"):
        raise ValueError("untracked checkout input")
    if git("diff", "--name-only", "--cached", "--"):
        raise ValueError("staged mutations are not part of this qualification")
    changes = git("diff", "--name-only", "--no-renames", "HEAD", "--").splitlines()
    allowed = set(manifest["allowed_mutations"])
    if not set(changes).issubset(allowed) or (phase == "test" and changes):
        raise ValueError("source changes exceed the current phase")
    rows = {}
    for item in manifest["candidate"] + manifest["preserved"]:
        row = ident(REPO / item["path"])
        if item["path"] not in allowed or phase == "test":
            if row["git_blob"] != item["git_blob"]:
                raise ValueError("fixed source file identity differs: " + item["path"])
        rows[item["path"]] = row
    return {"head": SOURCE, "tree": TREE, "files": rows, "changed_paths": changes}


def tool_state(binding):
    rows = binding.get("tools")
    if (binding.get("schema") != "hepta.finite-calibration.rog-environment.v1"
            or binding.get("host") != "rog" or binding.get("source_commit") != SOURCE
            or not isinstance(rows, list)
            or {x.get("path") for x in rows} != set(TOOL_PATHS) or len(rows) != len(TOOL_PATHS)):
        raise ValueError("actual exact tool binding is incomplete")
    actual = []
    for item in rows:
        row = ident(Path(item["path"]).resolve(strict=True))
        if row["bytes"] != item.get("bytes") or row["sha256"] != item.get("sha256"):
            raise ValueError("tool changed from the frozen environment binding")
        actual.append({"path": item["path"], **row})
    return actual


def cgroup_state():
    rel = next((line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                if line.startswith("0::")), None)
    if rel is None:
        raise ValueError("owned cgroup v2 required")
    base = Path("/sys/fs/cgroup") / rel.lstrip("/")
    values = {name: (base / name).read_text().strip()
              for name in ("cpu.max", "memory.max", "memory.current", "memory.events", "cgroup.procs")}
    values["path"] = str(base)
    values["own_pid_member"] = str(os.getpid()) in values["cgroup.procs"].split()
    return values


def require_limits(values):
    if (values.get("memory.max") != "2147483648"
            or values.get("cpu.max") != "100000 100000" or not values.get("own_pid_member")
            or len(os.sched_getaffinity(0)) != 1
            or list(resource.getrlimit(resource.RLIMIT_AS)) != [17179869184] * 2):
        raise ValueError("original whole-job resource envelope is not active")


def prior_phase(phase, manifest, current):
    if phase == "test":
        return None
    previous = "test" if phase == "fix" else "fix"
    root = ROOT / previous
    receipt = json.loads(load_regular(root / "RECEIPT.json"))
    if (receipt.get("schema") != "hepta.finite-calibration.rog-phase-receipt.v1"
            or receipt.get("source_commit") != SOURCE or receipt.get("phase") != previous
            or receipt.get("passed") is not True or receipt.get("after") != current
            or receipt.get("argv") != command(previous)
            or not receipt.get("supervision", {}).get("complete_tree_quiescent")):
        raise ValueError("original successful predecessor phase is missing or changed")
    for stream in ("stdout", "stderr"):
        item = receipt[stream]
        actual = ident(root / item["name"])
        if any(actual[k] != item[k] for k in ("bytes", "sha256")):
            raise ValueError("predecessor raw log changed")
    if previous == "test":
        result = named_cases(root, receipt["test_log"], BINARY, manifest["expected_test_names"])
        if not result["passed"] or result != receipt.get("named_cases"):
            raise ValueError("original exact six-case result no longer matches")
    return {"phase": previous, "receipt": ident(root / "RECEIPT.json")}


def execute(phase, binding_path):
    began = time.monotonic()
    if phase not in PHASES:
        raise ValueError("only test then fix then fmt")
    if not ROOT.is_dir() or ROOT.is_symlink() or not REPO.is_dir():
        raise ValueError("independently prepared exact-source checkout is required")
    destination = ROOT / phase
    destination.mkdir(exist_ok=False)
    manifest_raw = load_regular(MANIFEST)
    if hashlib.sha256(manifest_raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("frozen manifest bytes differ")
    manifest = json.loads(manifest_raw)
    record = {"schema": "hepta.finite-calibration.rog-phase-receipt.v1", "phase": phase,
              "source_commit": SOURCE, "source_tree": TREE, "argv": command(phase),
              "passed": False, "command_launch_attempts": 0, "tests_after_postprocess": False,
              "qualification_transferred_to_modified_source": False}
    failure = FirstError()
    supervision = None
    try:
        if (manifest["source_commit"] != SOURCE or manifest["source_tree"] != TREE
                or manifest["parent_commit"] != PARENT or len(manifest["expected_test_names"]) != 6
                or len(set(manifest["expected_test_names"])) != 6
                or any(not x.startswith(FILTER) for x in manifest["expected_test_names"])):
            raise ValueError("frozen source manifest differs")
        if ident(Path(__file__).with_name("completion_supervisor.py"))["sha256"] != manifest["supervisor_sha256"]:
            raise ValueError("original supervisor bytes differ")
        binding = json.loads(load_regular(binding_path))
        record["environment_binding"] = ident(binding_path)
        record["tools_before"] = tool_state(binding)
        record["before"] = source_state(manifest, "test" if phase in ("test", "fix") else "fmt")
        record["prior"] = prior_phase(phase, manifest, record["before"])
        available = sorted(os.sched_getaffinity(0))
        if not available:
            raise ValueError("no CPU")
        os.sched_setaffinity(0, {available[0]})
        resource.setrlimit(resource.RLIMIT_AS, (17179869184, 17179869184))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1073741824, 1073741824))
        record["resources_before"] = cgroup_state()
        require_limits(record["resources_before"])
        for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
            if os.environ.get(key):
                raise ValueError("unfrozen compiler override: " + key)
        os.environ.update(PATH=str(RUST) + ":/home/qian-qi/.cargo/bin:/usr/bin:/bin",
                          CARGO_TARGET_DIR=str(ROOT / "target"), CARGO_BUILD_JOBS="1",
                          NEXTEST_TEST_THREADS="1", RUST_TEST_THREADS="1", RUSTUP_TOOLCHAIN="1.96.0",
                          PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        os.chdir(REPO / "codex-rs")
        out_name = "01-" + phase + ".stdout.log"
        err_name = "01-" + phase + ".json." + uuid.uuid4().hex + ".log"
        remaining = 540 - (time.monotonic() - began)
        if remaining <= 0:
            raise ValueError("shared phase deadline exhausted before invocation")
        write_new(destination / "INTENT.json", record)
        record["command_launch_attempts"] = 1
        supervision = supervise({"schema": "hepta.completion-supervisor-command.v1",
                                 "argv": record["argv"], "deadline_seconds": remaining,
                                 "stdout": str(destination / out_name), "stderr": str(destination / err_name)})
        record["supervision"] = supervision
        if not supervision["complete_tree_quiescent"]:
            raise ValueError("owned descendants have not reached quiescence; no artifact read")
        record["stdout"] = {"name": out_name, **ident(destination / out_name)}
        record["stderr"] = {"name": err_name, **ident(destination / err_name)}
        if phase != "test":
            patch = git("diff", "--binary", "--no-ext-diff", "HEAD", "--")
            (destination / "POSTPROCESS.patch").write_text(patch)
            for path in manifest["allowed_mutations"]:
                target = destination / "after_source" / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(load_regular(REPO / path))
        record["after"] = source_state(manifest, "test" if phase == "test" else "fmt")
        record["tools_after"] = tool_state(binding)
        record["resources_after"] = cgroup_state()
        require_limits(record["resources_after"])
        if record["resources_before"]["memory.events"] != record["resources_after"]["memory.events"]:
            raise ValueError("owned cgroup reported memory pressure events")
        if record["tools_before"] != record["tools_after"] or not supervision["passed"]:
            raise ValueError("invocation failed, timed out or tool identity changed")
        if phase == "test":
            raw_out = load_regular(destination / out_name, MAX_LOG)
            if re.search(rb"(?m)^\s*(Nextest run ID|Starting|Summary|PASS|TRY|FAIL)\b", raw_out):
                raise ValueError("runner records unexpectedly split across streams")
            record["test_log"] = {"log_file": err_name, "log_bytes": record["stderr"]["bytes"],
                                  "log_sha256": record["stderr"]["sha256"]}
            record["named_cases"] = named_cases(destination, record["test_log"], BINARY,
                                               manifest["expected_test_names"])
            if not record["named_cases"]["passed"] or record["before"] != record["after"]:
                raise ValueError("exact six named cases or unchanged tested source not proved")
        record["passed"] = True
    except BaseException as error:
        failure.remember("qualification_phase", error)
    finally:
        record["primary_error"] = failure.record()
        record["elapsed_seconds"] = time.monotonic() - began
        record["tests_executed_after_fix_or_fmt"] = 0
        write_new(destination / "RECEIPT.json", record)
    print(json.dumps({"phase": phase, "passed": record["passed"],
                      "receipt": str(destination / "RECEIPT.json"),
                      "command_launch_attempts": record["command_launch_attempts"],
                      "primary_error": record["primary_error"]}), flush=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--environment-binding", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(execute(args.phase, args.environment_binding))
