"""Bounded regression against the original Rust producer, adapter and executor.

The caller supplies an isolated, verified repository and dependency cache.
Original inputs are retained in PAYLOAD.json; no upstream checkout is edited.
The outer HeptaRuntime job supplies the recorded wall/resource supervisor.
"""

from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zlib


ROOT = Path(sys.argv[1]).resolve()
STAGE = sys.argv[2]
LABEL = sys.argv[3] if len(sys.argv) > 3 else STAGE
if not LABEL or len(LABEL) > 40 or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in LABEL):
    raise ValueError("invalid run label")
if STAGE not in ("prepare", "baseline", "patched", "hia"):
    raise ValueError("unknown stage")
WORKSPACE = ROOT / "workspace"
EVIDENCE = ROOT / "evidence" / LABEL
EVIDENCE.mkdir(parents=True, exist_ok=False)
PAYLOAD = json.loads((ROOT / "PAYLOAD.json").read_bytes())
INVENTORY = json.loads(zlib.decompress((ROOT / "FIXED_ENGINEERING_TREE.json.zlib").read_bytes()))
PREDICTOR = "codex-rs/hepta-cell-roles/src/predictor.rs"
CONTEXT = "codex-rs/hepta-cell-roles/src/adapter_context.rs"
TESTS = "codex-rs/hepta-cell-roles/src/predictor_tests.rs"
EXECUTOR = "tools/hcsn/predictor_contract_20270102/qualify_executor.rs"
MODULE = '\n#[cfg(test)]\n#[path = "predictor_tests.rs"]\nmod tests;\n'
COMMANDS = []


def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
    }


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def source_snapshot():
    aggregate = hashlib.sha256()
    deviations = []
    for row in INVENTORY["files"]:
        path = WORKSPACE / row["path"]
        data = os.readlink(path).encode() if row["mode"] == "120000" else path.read_bytes()
        actual = identity(data)
        aggregate.update(json.dumps([row["path"], actual], sort_keys=True).encode() + b"\n")
        if actual["git_blob"] != row["sha"]:
            if row["path"] not in (PREDICTOR, CONTEXT):
                raise RuntimeError("unplanned source change: " + row["path"])
            deviations.append({"path": row["path"], **actual})
    additions = []
    for relative in (TESTS, EXECUTOR):
        additions.append({"path": relative, **identity((WORKSPACE / relative).read_bytes())})
    return {
        "fixed_head": INVENTORY["head"],
        "checked_fixed_files": len(INVENTORY["files"]),
        "current_inventory_sha256": aggregate.hexdigest(),
        "deviations": deviations,
        "additions": additions,
    }


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (600, 600))
    resource.setrlimit(resource.RLIMIT_AS, (6 * 1024**3, 6 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 1024**2, 512 * 1024**2))


def run(label, argv):
    start = time.monotonic()
    out = EVIDENCE / (label + ".stdout.log")
    err = EVIDENCE / (label + ".stderr.log")
    with out.open("xb") as stdout, err.open("xb") as stderr:
        result = subprocess.run(argv, cwd=WORKSPACE / "codex-rs", stdout=stdout,
                                stderr=stderr, preexec_fn=limits, check=False)
    row = {"label": label, "argv": argv, "returncode": result.returncode,
           "elapsed_seconds": time.monotonic() - start,
           "stdout": identity(out.read_bytes()), "stderr": identity(err.read_bytes())}
    COMMANDS.append(row)
    save(EVIDENCE / (label + ".receipt.json"), row)
    print(json.dumps({"label": label, "returncode": result.returncode,
                      "elapsed_seconds": row["elapsed_seconds"]}), flush=True)
    return result.returncode


def require_run(label, argv):
    if run(label, argv) != 0:
        raise RuntimeError(label + " failed; original logs retained")


def junit():
    paths = [WORKSPACE / "codex-rs/target/nextest/local/junit.xml",
             Path(os.environ["CARGO_TARGET_DIR"]) / "nextest/local/junit.xml"]
    found = {p.resolve() for p in paths if p.is_file()}
    if len(found) != 1:
        raise RuntimeError("expected one fresh JUnit source")
    data = found.pop().read_bytes()
    (EVIDENCE / "junit.xml").write_bytes(data)
    rows = []
    for node in ET.fromstring(data).iter("testcase"):
        rows.append({"class": node.get("classname"), "name": node.get("name"),
                     "failed": node.find("failure") is not None or node.find("error") is not None,
                     "skipped": node.find("skipped") is not None})
    return rows


def clear_own_junit():
    target = Path(os.environ["CARGO_TARGET_DIR"]).resolve()
    if not target.is_relative_to(ROOT):
        raise RuntimeError("build target must belong to this independent task")
    handoff = []
    for path in {WORKSPACE / "codex-rs/target/nextest/local/junit.xml",
                 target / "nextest/local/junit.xml"}:
        if path.exists():
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise RuntimeError("JUnit source escaped this task")
            data = path.read_bytes()
            retained = [p.parent.name for p in EVIDENCE.parent.glob("*/junit.xml")
                        if p.read_bytes() == data]
            if not retained:
                raise RuntimeError("unrecognized prior JUnit cannot be reused or removed")
            handoff.append({"retained_stages": retained, **identity(data)})
            path.unlink()
    save(EVIDENCE / "JUNIT_HANDOFF.json", handoff)


def build_executor(mode, native):
    argv = ["cargo", "build", "-p", "codex-hepta-learning-artifacts", "--lib",
            "--locked", "--offline", "--message-format=json-render-diagnostics"]
    if native:
        argv += ["--features", "codex-hepta-learning-artifacts/hia-native"]
    require_run("executor_dependencies", argv)
    crates = {}
    needed = {"codex_hepta_bellman_operator", "codex_hepta_cell_roles",
              "codex_hepta_learning_artifacts", "codex_hepta_types"}
    for line in (EVIDENCE / "executor_dependencies.stdout.log").read_text().splitlines():
        row = json.loads(line)
        name = row.get("target", {}).get("name")
        if row.get("reason") == "compiler-artifact" and name in needed:
            values = [x for x in row["filenames"] if x.endswith(".rlib")]
            if len(values) != 1:
                raise RuntimeError("ambiguous original crate artifact")
            crates[name] = values[0]
    if set(crates) != needed:
        raise RuntimeError("original executor dependency artifact missing")
    binary = EVIDENCE / "executor"
    argv = ["rustc", "--edition=2024", "-C", "debuginfo=0", "-L",
            "dependency=" + str(Path(os.environ["CARGO_TARGET_DIR"]) / "debug/deps")]
    for name, path in sorted(crates.items()):
        argv += ["--extern", name + "=" + path]
    argv += [str(WORKSPACE / EXECUTOR), "-o", str(binary)]
    require_run("executor_compile", argv)
    require_run("executor_run", [str(binary), mode])
    return {"binary": identity(binary.read_bytes()),
            "crates": {name: identity(Path(path).read_bytes()) for name, path in crates.items()},
            "result": json.loads((EVIDENCE / "executor_run.stdout.log").read_bytes())}


def main():
    if STAGE == "prepare":
        for row in PAYLOAD["patch"]:
            path = WORKSPACE / row["path"]
            if row["path"] in PAYLOAD["originals"]:
                if path.read_text() != PAYLOAD["originals"][row["path"]]:
                    raise RuntimeError("original preimage differs")
            elif path.exists():
                raise RuntimeError("new source already exists")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(row["content"])
        for label, args in [("rustc_version", ["rustc", "--version", "--verbose"]),
                            ("cargo_version", ["cargo", "--version"]),
                            ("just_version", ["just", "--version"]),
                            ("nextest_version", ["cargo", "nextest", "--version"])]:
            require_run(label, args)
        require_run("fmt", ["just", "fmt"])
        patch = [{"path": row["path"], "content": (WORKSPACE / row["path"]).read_text(),
                  **identity((WORKSPACE / row["path"]).read_bytes())} for row in PAYLOAD["patch"]]
        save(ROOT / "FORMATTED_PATCH.json", patch)
        return {"formatted_sources": [{k: v for k, v in row.items() if k != "content"} for row in patch]}

    patch = json.loads((ROOT / "FORMATTED_PATCH.json").read_bytes())
    for row in patch:
        (WORKSPACE / row["path"]).write_text(row["content"])
    if STAGE == "baseline":
        (WORKSPACE / PREDICTOR).write_text(PAYLOAD["originals"][PREDICTOR] + MODULE)
        (WORKSPACE / CONTEXT).write_text(PAYLOAD["originals"][CONTEXT])
    before = source_snapshot()
    save(EVIDENCE / "SOURCE_BEFORE.json", before)
    clear_own_junit()
    native = STAGE == "hia"
    argv = ["just", "test", "-p", "codex-hepta-cell-roles", "--lib", "--locked", "--offline",
            "--test-threads", "2", "--retries", "0", "--success-output", "immediate"]
    if STAGE == "baseline":
        argv += ["-E", "test(predictor::tests::)"]
    if native:
        argv += ["--features", "codex-hepta-cell-roles/hia-native"]
    returncode = run("crate_tests", argv)
    cases = junit()
    failed = sum(row["failed"] for row in cases)
    skipped = sum(row["skipped"] for row in cases)
    if STAGE == "baseline":
        if returncode == 0 or len(cases) != 8 or failed != 7 or skipped:
            raise RuntimeError("preimage did not reproduce all seven contract defects")
    elif returncode != 0 or failed or skipped or len(cases) < 8:
        raise RuntimeError("patched original crate regression failed")
    executor = build_executor("baseline" if STAGE == "baseline" else "patched", native)
    after = source_snapshot()
    save(EVIDENCE / "SOURCE_AFTER.json", after)
    if before != after:
        raise RuntimeError("source changed during execution")
    return {"backend": "Rust HIA feature" if native else "Rust default feature",
            "test_count": len(cases), "passed": len(cases) - failed, "failed": failed,
            "skipped": skipped, "test_cases": cases, "executor": executor,
            "source_before_equals_after": True, "durable_owner_writes": 0, "business_outcomes": 0}


status = {"schema": "hepta.b4.predictor-contract-run.v1", "stage": STAGE,
          "fixed_head": INVENTORY["head"], "run_label": LABEL, "automatic_retries": 0,
          "child_limits": {"cpu_seconds": 600, "address_space_bytes": 6 * 1024**3,
                           "file_size_bytes": 512 * 1024**2}}
exit_code = 0
try:
    status["result"] = main()
    status["status"] = "passed"
except Exception as error:
    status["status"] = "failed"
    status["error"] = {"type": type(error).__name__, "message": str(error)}
    exit_code = 1
status["commands"] = COMMANDS
save(EVIDENCE / "RESULT.json", status)
print(json.dumps({"stage": STAGE, "status": status["status"], "exit_code": exit_code}), flush=True)
raise SystemExit(exit_code)
