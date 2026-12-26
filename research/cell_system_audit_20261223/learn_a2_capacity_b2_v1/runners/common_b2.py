"""Frozen A2 B2 orchestration. Import defines helpers only; no Cargo/data/model work."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time

HEAD = "555b6055d7ff17abf1e503821dd95f9839213511"
TREE = "ca426884ddc476d3f5e091b69c0751b9f1121537"
REPO = Path("/home/alex/work/cell-fcf2-canary-20261223")
ROOT = Path("/home/alex/work/cell-fcf2-learn-a2-capacity-b2-owner-20261223-v1")
SOURCE = Path("/home/alex/work/cell-fcf2-learn-a2-capacity-b2-static-20261223-v1")
MANIFEST = SOURCE / "EXECUTION_SOURCE_MANIFEST_B2.json"
SOURCE_SHA = "636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1"
EVIDENCE = Path("/home/alex/work/cell-fcf2-learn-a2-capacity-b2-validation-20261223-v1")
RUNNERS = Path(__file__).resolve().parent
TARGET = Path("/home/alex/work/cell-fcf2-canary-target-20261223")
TRANSPORT = Path("/home/alex/work/a2b2q")
ENV_FIXED = {
    "PATH": "/home/alex/hepta-source-layout-tools-nextest-r1/bin:/home/alex/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_TARGET_DIR": str(TARGET),
    "CARGO_BUILD_JOBS": "1", "RUST_MIN_STACK": "8388608",
    "CARGO_TERM_COLOR": "never", "PYTHONOPTIMIZE": "0", "PYTHONDONTWRITEBYTECODE": "1",
    "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_DEV_INCREMENTAL": "false",
    "CARGO_INCREMENTAL": "0",
}
ENV = dict(os.environ)
ENV.update(ENV_FIXED)
CARGO = "/home/alex/.cargo/bin/cargo"
JUST = "/home/alex/.cargo/bin/just"
BUILD = [CARGO, "build", "--locked", "-p", "codex-hepta-agentd", "--example", "learn_r1_a2"]
FIX = [JUST, "fix", "-p", "codex-hepta-agentd", "--example", "learn_r1_a2"]
FMT = [JUST, "fmt"]

def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def read(path, limit=32 * 1024 * 1024):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit,
            "bounded regular original file: " + str(path))
    return path.read_bytes()

def load(path):
    return json.loads(read(path))

def write(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def save(path, value):
    write(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())

def git(*args, cwd=ROOT):
    return subprocess.check_output(["/usr/bin/git", *args], cwd=cwd)

def runner_guard():
    require(__debug__ and sys.flags.optimize == 0, "no Python optimization")
    raw = read(RUNNERS / "RUNNERS_MANIFEST_B2.json")
    value = json.loads(raw)
    require(value["source_manifest_sha256"] == SOURCE_SHA and value["product_head"] == HEAD,
            "runner and exact frozen source relationship")
    for name, pin in value["files"].items():
        require(identity(read(RUNNERS / name)) == pin, "runner identity: " + name)
    return sha(raw)

def frozen():
    runner_guard()
    raw = read(MANIFEST)
    require(sha(raw) == SOURCE_SHA, "exact frozen source manifest")
    manifest = json.loads(raw)
    require(manifest["product_head"] == HEAD and manifest["product_tree"] == TREE,
            "exact published R1 head/tree")
    for row in manifest["files"]:
        require(identity(read(SOURCE / row["path"])) == {
            key: row[key] for key in ("bytes", "sha256", "git_blob")},
            "frozen bundle member: " + row["path"])
    return manifest

def candidates(manifest):
    return {row["path"][7:]: {key: row[key] for key in ("bytes", "sha256", "git_blob")}
            for row in manifest["files"] if row["path"].startswith("source/")}

def dirty():
    result = {}
    for row in git("status", "--porcelain=v1", "-z", "--untracked-files=all").split(b"\0"):
        if row:
            require(row[:2] in (b" M", b"??"), "no staged/deleted/renamed paths")
            result[row[3:].decode()] = row[:2].decode()
    return result

def guards(exact_candidates=True):
    manifest = frozen()
    require(git("rev-parse", "HEAD").decode().strip() == HEAD
            and git("rev-parse", "HEAD^{tree}").decode().strip() == TREE, "checkout head/tree")
    expected = candidates(manifest)
    require(len(expected) == 18, "eighteen actual Rust example files")
    observed = dirty()
    require(observed == {name: "??" for name in expected}, "only eighteen new files; no production/lock drift")
    if exact_candidates:
        for name, pin in expected.items():
            require(identity(read(ROOT / name)) == pin, "actual candidate: " + name)
    reference = load(SOURCE / "REFERENCE_PINS_V6.json")
    for row in reference["files"]:
        require(identity(read(ROOT / row["path"])) == {
            key: row[key] for key in ("bytes", "sha256", "git_blob")}, "product reference: " + row["path"])
    prepared = EVIDENCE / "PREPARED_B2.json"
    if prepared.exists():
        for name, pin in load(prepared)["materialized_build_inputs"].items():
            require(identity(read(ROOT / name)) == pin, "build input: " + name)
    return {"product_head": HEAD, "product_tree": TREE, "source_manifest_sha256": SOURCE_SHA,
            "runner_manifest_sha256": runner_guard(), "candidate_files": len(expected),
            "product_reference_files": len(reference["files"]), "tracked_modified": 0}

def unreviewed_environment_keys():
    extra = []
    for key in os.environ:
        sensitive = (key in ["RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTDOC", "RUSTC_WRAPPER",
                             "RUSTC_WORKSPACE_WRAPPER", "RUSTDOCFLAGS", "CARGO_ENCODED_RUSTDOCFLAGS",
                             "NEXTEST_PROFILE", "CARGO_HOME", "RUSTUP_HOME"]
                     or key.startswith("CARGO_PROFILE_") or key.startswith("CARGO_TARGET_")
                     or key.startswith("CARGO_BUILD_"))
        if sensitive and key not in ENV_FIXED:
            extra.append(key)
    return sorted(extra)

def require_tools():
    result = load(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json")
    require(result["status"] == "PASS" and result["source_manifest_sha256"] == SOURCE_SHA
            and result["runner_manifest_sha256"] == runner_guard()
            and result["additional_override_keys_only"] == []
            and unreviewed_environment_keys() == []
            and result["frozen_environment"] == ENV_FIXED, "same reviewed actual tools/environment")
    for row in result["binary_identities"].values():
        require(identity(read(row["path"], 256 * 1024 * 1024)) == row["identity"],
                "tool executable changed")
    require(set(cargo_config_paths()) == {row["path"] for row in result["cargo_config_files"]},
            "Cargo config inventory changed")
    for row in result["cargo_config_files"]:
        require(identity(read(row["path"])) == row["identity"], "observed Cargo config changed")
    return result

def cargo_config_paths():
    found = set()
    roots = [ROOT / "codex-rs", ROOT, *ROOT.parents, Path("/home/alex/.cargo")]
    for base in roots:
        paths = ([base / name for name in ["config", "config.toml"]]
                 if base == Path("/home/alex/.cargo")
                 else [base / ".cargo" / name for name in ["config", "config.toml"]])
        for path in paths:
            if path.exists():
                found.add(str(path))
    return sorted(found)

def cgroup_limits(memory_maximum, cpu_count):
    row = next(value for value in Path("/proc/self/cgroup").read_text().splitlines() if value.startswith("0::"))
    path = Path("/sys/fs/cgroup") / row[3:].lstrip("/")
    memory = (path / "memory.max").read_text().strip()
    quota, period = (path / "cpu.max").read_text().split()
    require(memory != "max" and 0 < int(memory) <= memory_maximum, "actual inherited memory ceiling")
    require(quota != "max" and 0 < int(quota) <= cpu_count * int(period), "actual inherited CPU ceiling")
    return {"memory_max_bytes": int(memory), "cpu_quota": int(quota), "cpu_period": int(period)}

def root_go(name, stage, extra=None):
    value = load(EVIDENCE / name)
    require(value["status"] == "GO" and value["stage"] == stage
            and value["product_head"] == HEAD and value["product_tree"] == TREE
            and value["source_manifest_sha256"] == SOURCE_SHA
            and value["runner_manifest_sha256"] == runner_guard()
            and value["tool_observation_sha256"] == sha(read(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json")),
            "exact root stage GO")
    for key, expected in (extra or {}).items():
        require(value[key] == expected, "root GO actual artifact: " + key)
    return value

def run(label, command, cwd=ROOT / "codex-rs", env=ENV):
    save(EVIDENCE / (label + ".BEGIN.json"), {
        "command": command, "cwd": str(cwd), "source_manifest_sha256": SOURCE_SHA,
        "runner_manifest_sha256": runner_guard(), "environment": ENV_FIXED,
        "started_unix_ns": time.time_ns(), "started_monotonic_ns": time.monotonic_ns(),
        "attempt": 1, "automatic_retry": False,
    })
    start = time.monotonic_ns()
    before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    with (EVIDENCE / (label + ".stdout.log")).open("xb") as stdout, \
            (EVIDENCE / (label + ".stderr.log")).open("xb") as stderr:
        value = subprocess.run(command, cwd=cwd, env=env, stdout=stdout, stderr=stderr)
    after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"returncode": value.returncode, "command": command, "cwd": str(cwd),
              "elapsed_ns": time.monotonic_ns() - start, "ended_unix_ns": time.time_ns(),
              "source_manifest_sha256": SOURCE_SHA, "runner_manifest_sha256": runner_guard(),
              "attempt": 1, "automatic_retry": False,
              "child_cpu_seconds": (after_cpu.ru_utime + after_cpu.ru_stime) - (before_cpu.ru_utime + before_cpu.ru_stime),
              "children_peak_rss_kib_not_additive": after_cpu.ru_maxrss}
    save(EVIDENCE / (label + ".command.json"), result)
    print(json.dumps(result), flush=True)
    return result
