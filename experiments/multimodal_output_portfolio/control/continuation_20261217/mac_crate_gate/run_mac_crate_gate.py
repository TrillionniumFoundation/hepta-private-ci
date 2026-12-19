#!/usr/bin/env python3
"""One fresh Mac checkout; genuine scoped tests, then genuine formatting."""
import hashlib, json, os, platform, re, resource, shutil, signal, subprocess, sys, time
from pathlib import Path
PARENT = Path("/Users/qianqi/HeptaRuntimeTasks")
GIT = "/usr/bin/git"
JUST = "/opt/homebrew/bin/just"
RUST = "/opt/homebrew/opt/rustup/bin"
URL = "https://github.com/TrillionniumFoundation/hepta-private-ci.git"
LIMITS = {"command_deadline": 1740, "clone": 180, "checkout": 180, "test": 1200, "fmt": 120, "short": 30, "cleanup": 2}
raw = sys.stdin.buffer.read(131073)
if len(raw) > 131072:
    raise SystemExit("request exceeds 128 KiB")
cfg = json.loads(raw)
assert set(cfg) == {"source_commit", "base_commit", "task_name", "python3", "cargo_nextest", "pins", "changed_rust"}
assert all(re.fullmatch(r"[0-9a-f]{40}", cfg[k]) for k in ("source_commit", "base_commit"))
assert re.fullmatch(r"ndu-joint-crate-mac-20261218-v[0-9]+", cfg["task_name"])
assert PARENT.is_dir() and not PARENT.is_symlink()
task = PARENT / cfg["task_name"]
task.mkdir(mode=0o700)  # Existing output identity always fails; never reuse it.
for name in ("logs", "sources", "target", "cargo_home", "tmp"):
    (task / name).mkdir()
checkout = task / "checkout"
started = time.monotonic()
deadline = started + LIMITS["command_deadline"]
receipt = {"schema": "hepta.mac-crate-gate.v1", "source_commit": cfg["source_commit"], "base_commit": cfg["base_commit"],
           "tests_passed": False, "fmt_exit_zero": False, "worktree_clean": False, "accepted": False, "commands": [], "limits": LIMITS}

def save(name, data):
    path = task / name
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".preparing")
    with temporary.open("wb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)
def identity(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            digest.update(chunk)
    return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}

def group_absent(pgid):
    try:
        os.killpg(pgid, 0)
        return False
    except ProcessLookupError:
        return True

def clean_group(process):
    end = time.monotonic() + LIMITS["cleanup"]
    for sig, portion in ((signal.SIGTERM, 0.5), (signal.SIGKILL, 1.5)):
        if group_absent(process.pid):
            break
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            break
        until = min(end, time.monotonic() + portion)
        while time.monotonic() < until and not group_absent(process.pid):
            process.poll(); time.sleep(0.025)
    process.poll()
    return group_absent(process.pid)

def run(label, argv, cwd, seconds, allow_failure=False):
    number = len(receipt["commands"])
    prefix = "logs/%02d_%s" % (number, label)
    row = {"label": label, "argv": argv, "cwd": str(cwd), "start_unix": time.time()}
    receipt["commands"].append(row)
    process = None
    try:
        remaining = min(seconds, deadline - time.monotonic() - 5)
        if remaining <= 0:
            raise TimeoutError("command admission deadline reached")
        row["timeout_seconds"] = remaining
        with (task / (prefix + ".stdout")).open("xb") as out, (task / (prefix + ".stderr")).open("xb") as err:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
            row["pid"] = row["pgid"] = process.pid
            try:
                row["exit_code"] = process.wait(timeout=remaining)
            finally:
                row["group_absent"] = clean_group(process)
                row["exit_code"] = process.poll()
        if not row["group_absent"]:
            raise RuntimeError("owned process group still observable")
        if row["exit_code"] and not allow_failure:
            raise RuntimeError("%s exited %s" % (label, row["exit_code"]))
        return task / (prefix + ".stdout"), row["exit_code"]
    except BaseException as exc:
        row["error"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        row["elapsed_seconds"] = time.time() - row["start_unix"]
        for suffix in ("stdout", "stderr"):
            path = task / (prefix + "." + suffix)
            if path.is_file():
                row[suffix] = dict(identity(path), path=path.relative_to(task).as_posix())
        save(prefix + ".json", (json.dumps(row, sort_keys=True, indent=2) + "\n").encode())

def git(label, args, allow_failure=False):
    return run(label, [GIT, *args], checkout, LIMITS["short"], allow_failure)

def text_result(result):
    return result[0].read_text().strip()

def terminate(signum, frame):
    raise RuntimeError("received signal %s" % signum)

for sig in (signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, terminate)
save("request.original.json", raw)
save("runner.original.py", Path(__file__).read_bytes())
env = dict(os.environ)
try:
    cfg["cargo_nextest"] = cfg["cargo_nextest"] or str(Path(env.get("CARGO_HOME", str(Path.home() / ".cargo"))) / "bin/cargo-nextest")
    assert platform.system() == "Darwin" and platform.machine() == "arm64"
    assert int(env.get("GIT_CONFIG_COUNT", "0")) == 0
    assert not any(env.get(k) for k in ("CARGO_BUILD_BUILD_DIR", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_TARGET", "CARGO_BUILD_RUSTC", "NEXTEST_USER_CONFIG_FILE"))
    assert all(Path(cfg[k]).is_absolute() and Path(cfg[k]).is_file() for k in ("python3", "cargo_nextest"))
    assert Path(cfg["python3"]).name == "python3" and Path(cfg["cargo_nextest"]).name == "cargo-nextest"
    env.update(PATH=":".join([RUST, str(Path(cfg["cargo_nextest"]).parent), str(Path(cfg["python3"]).parent), "/opt/homebrew/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]),
               RUSTUP_TOOLCHAIN="1.96.0", RUSTUP_AUTO_INSTALL="0", RUSTC=RUST + "/rustc", CARGO_HOME=str(task / "cargo_home"), CARGO_TARGET_DIR=str(task / "target"),
               CARGO_BUILD_JOBS="1", CARGO_BUILD_BUILD_DIR=str(task / "target"), NEXTEST_TEST_THREADS="1", TMPDIR=str(task / "tmp"), PYTHONDONTWRITEBYTECODE="1",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="core.preloadIndex", GIT_CONFIG_VALUE_0="false",
               GIT_CONFIG_KEY_1="index.threads", GIT_CONFIG_VALUE_1="1")
    assert all(shutil.which(name, path=env["PATH"]) == path for name, path in {"python3": cfg["python3"], "cargo-nextest": cfg["cargo_nextest"], "cargo": RUST + "/cargo", "rustfmt": RUST + "/rustfmt"}.items())
    receipt["environment"] = {k: env[k] for k in ("PATH", "RUSTUP_TOOLCHAIN", "RUSTUP_AUTO_INSTALL", "RUSTC", "CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_BUILD_DIR", "CARGO_BUILD_JOBS", "NEXTEST_TEST_THREADS", "TMPDIR")}
    receipt["free_disk_before"] = shutil.disk_usage(task).free
    assert receipt["free_disk_before"] >= 16 * 1024**3
    checks = [("python", [cfg["python3"], "-c", "import sys; print(sys.version); assert sys.version_info >= (3, 10)"], None),
              ("rustc", [RUST + "/rustc", "--version"], "rustc 1.96.0 "), ("rustfmt", [RUST + "/rustfmt", "--version"], None),
              ("just", [JUST, "--version"], "just 1.58.0"), ("nextest", [RUST + "/cargo", "nextest", "--version"], "cargo-nextest 0.9.143 "),
              ("git_version", [GIT, "--version"], "git version 2.54.0"), ("linker", ["/usr/bin/xcrun", "--find", "clang"], None),
              ("sdk", ["/usr/bin/xcrun", "--show-sdk-path"], None)]
    for label, argv, expected in checks:
        actual = text_result(run(label, argv, task, LIMITS["short"]))
        if expected is not None:
            assert actual.startswith(expected), (label, actual)
    run("clone", [GIT, "clone", "--filter=blob:none", "--depth=4", "--no-tags", "--no-checkout", "--revision=" + cfg["source_commit"], URL, str(checkout)], task, LIMITS["clone"])
    run("sparse", [GIT, "sparse-checkout", "set", "--cone", ".cargo", "codex-rs", "scripts"], checkout, LIMITS["checkout"])
    run("checkout", [GIT, "checkout", "--detach", cfg["source_commit"]], checkout, LIMITS["checkout"])
    assert text_result(git("source", ["rev-parse", "HEAD"])) == cfg["source_commit"]
    git("base_ancestor", ["merge-base", "--is-ancestor", cfg["base_commit"], "HEAD"])
    receipt["commits_after_base"] = text_result(git("base_distance", ["rev-list", "--count", cfg["base_commit"] + "..HEAD"]))
    receipt["source_tree"] = text_result(git("tree", ["rev-parse", "HEAD^{tree}"]))
    changed = git("full_tree_changed", ["diff", "--name-only", "--no-renames", "-z", cfg["base_commit"], "HEAD", "--"])[0].read_bytes().split(b"\0")
    changed = [os.fsdecode(p) for p in changed if p]
    assert set(p for p in changed if p.endswith(".rs")) == set(cfg["changed_rust"])
    for name in changed:
        assert not (name.endswith((".py", ".pyi")) and name.startswith(("scripts/", ".github/", "sdk/python/"))), "unexpected extra formatter owner"
        leaf = Path(name).name
        assert leaf not in ("justfile", "Cargo.toml", "pyproject.toml", "ruff.toml", ".ruff.toml", "rustfmt.toml", ".rustfmt.toml", "BUILD", "WORKSPACE", "MODULE.bazel") and not leaf.startswith(("BUILD.", "WORKSPACE.")) and not name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky")) and ".bzl." not in name and ".sky." not in name
        if name.endswith(".rs"):
            assert (checkout / name).is_file() and not (checkout / name).is_symlink()
    required = {"AGENTS.md", "justfile", ".cargo/config.toml", "scripts/format.py", "scripts/just-shell.py", "scripts/run-nextest.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml", "codex-rs/rustfmt.toml", "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml"} | set(cfg["changed_rust"])
    assert cfg["changed_rust"] and all(p.startswith("codex-rs/hepta-bellman-operator/") and p.endswith(".rs") for p in cfg["changed_rust"])
    assert required <= {p["path"] for p in cfg["pins"]} and len({p["path"] for p in cfg["pins"]}) == len(cfg["pins"])
    for pin in cfg["pins"]:
        name = pin["path"]
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        path = checkout / name
        assert path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert actual == pin["git_blob"] and len(data) == pin["bytes"] and ("sha256" not in pin or hashlib.sha256(data).hexdigest() == pin["sha256"]), name
        assert text_result(git("pin_%02d" % len(receipt.get("verified_pins", [])), ["rev-parse", "HEAD:" + name])) == actual
        save("sources/" + name, data)
        receipt.setdefault("verified_pins", []).append(dict(pin, sha256=hashlib.sha256(data).hexdigest()))
    assert not git("before_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"])[0].read_bytes()
    run("just_test", [JUST, "test", "--locked", "-p", "codex-hepta-bellman-operator"], checkout / "codex-rs", LIMITS["test"])
    receipt["tests_passed"] = True
    assert not git("after_test_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"])[0].read_bytes()
    run("just_fmt", [JUST, "fmt", "--base", cfg["base_commit"]], checkout / "codex-rs", LIMITS["fmt"])
    receipt["fmt_exit_zero"] = True
except BaseException as exc:
    receipt["error"] = type(exc).__name__ + ": " + str(exc)
finally:
    if (checkout / ".git").is_dir():
        try:
            git("final_diff", ["diff", "--binary", "HEAD", "--"])
            receipt["worktree_clean"] = not git("final_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"])[0].read_bytes()
        except BaseException as exc:
            receipt["final_observation_error"] = type(exc).__name__ + ": " + str(exc)
    junit = task / "target/nextest/local/junit.xml"
    if junit.is_file():
        save("junit.xml", junit.read_bytes())
    receipt["accepted"] = all(receipt[k] for k in ("tests_passed", "fmt_exit_zero", "worktree_clean")) and "error" not in receipt
    receipt["pre_publication_elapsed_seconds"] = time.monotonic() - started
    receipt["outer_H_timeout_seconds_requires_verification"] = 1800
    receipt["usage"] = {label: {"cpu_user": r.ru_utime, "cpu_system": r.ru_stime, "maxrss_bytes": r.ru_maxrss}
                        for label, r in (("self", resource.getrusage(resource.RUSAGE_SELF)), ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
    receipt["aggregate_reaped_cpu_seconds"] = sum(row["cpu_user"] + row["cpu_system"] for row in receipt["usage"].values())
    save("receipt.json", (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode())
    files = [p for parent in (task / "logs", task / "sources") for p in parent.rglob("*") if p.is_file()]
    files += [task / n for n in ("request.original.json", "runner.original.py", "receipt.json", "junit.xml") if (task / n).is_file()]
    save("artifact_manifest.json", (json.dumps({p.relative_to(task).as_posix(): identity(p) for p in files}, sort_keys=True, indent=2) + "\n").encode())
print(json.dumps({"task": str(task), "accepted": receipt["accepted"], "tests_passed": receipt["tests_passed"], "fmt_exit_zero": receipt["fmt_exit_zero"]}))
raise SystemExit(0 if receipt["accepted"] else 1)
