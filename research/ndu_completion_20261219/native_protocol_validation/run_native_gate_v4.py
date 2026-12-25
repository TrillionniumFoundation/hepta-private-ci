"""Run the scoped native gate once on the exact prepared c00e737b tree."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import zlib

ROOT = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-completion-control-ec2b-20261219-v4")
CHECKOUT = ROOT / "checkout"
OLD = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-completion-control-ec2b-20261219-v3")
COMMIT = "c00e737b5e3a8fbe40cf5c2f2e1c388dad39c941"
TREE = "1a76d2c43c89f8a0b2e83f65d81e81005d18c787"
BASE = "b87a300e4df3072c9e3914b9ce87a90eff96ac7d"
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=False)
START = time.monotonic()
env = dict(os.environ)
env["PATH"] = "/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin"
env["CARGO_TARGET_DIR"] = str(ROOT / "target")
env["CARGO_BUILD_JOBS"] = "2"
env["NEXTEST_TEST_THREADS"] = "2"
env["GIT_NO_LAZY_FETCH"] = "1"
receipt = {"schema": "ndu-completion-native-validation.ec2b.v4",
           "requested_commit": COMMIT, "requested_tree": TREE,
           "format_base": BASE, "started_unix": time.time(), "commands": [],
           "isolated_checkout": str(CHECKOUT), "isolated_target": env["CARGO_TARGET_DIR"],
           "old_checkout_mutated": False, "tests_passed": False,
           "fix_passed": False, "fmt_passed": False, "test_summary": None,
           "post_fix_or_fmt_retest_performed": False}

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def persist():
    receipt["elapsed_seconds"] = time.monotonic() - START
    (ROOT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")

def command(label, args, cwd, capture=False):
    out, err = LOGS / (label + ".stdout"), LOGS / (label + ".stderr")
    began = time.monotonic()
    with out.open("wb") as stdout, err.open("wb") as stderr:
        process = subprocess.run(args, cwd=cwd, env=env, stdout=stdout, stderr=stderr)
    record = {"label": label, "args": args, "cwd": str(cwd), "exit_code": process.returncode,
              "elapsed_seconds": time.monotonic() - began, "stdout": str(out), "stderr": str(err),
              "stdout_identity": identity(out), "stderr_identity": identity(err)}
    receipt["commands"].append(record)
    persist()
    print(json.dumps({"phase": label, "exit": process.returncode,
                      "elapsed": record["elapsed_seconds"]}), flush=True)
    if process.returncode:
        raise RuntimeError(label + " failed with exit " + str(process.returncode))
    return out.read_text() if capture else None

try:
    prepared = json.loads((ROOT / "preparation.json").read_text())
    if not prepared.get("prepared") or not CHECKOUT.is_dir():
        raise RuntimeError("source preparation is unavailable")
    if (prepared["observed_commit"], prepared["observed_tree"]) != (COMMIT, TREE):
        raise RuntimeError("prepared source identity mismatch")
    receipt["preparation_identity"] = identity(ROOT / "preparation.json")
    receipt["read_only_object_alternates"] = prepared["read_only_alternates"]
    source_payload = ROOT / "native_v4_blob_payload.zlib"
    payload = json.loads(zlib.decompress(source_payload.read_bytes()))
    if (payload["source_commit"], payload["source_tree"]) != (COMMIT, TREE):
        raise RuntimeError("blob payload source identity mismatch")
    expected = {(item["path"], item["oid"]) for item in prepared["missing_blobs"]}
    supplied = {(item["path"], item["oid"]) for item in payload["blobs"]}
    if expected != supplied or len(supplied) != len(payload["blobs"]):
        raise RuntimeError("blob payload differs from the missing-object inventory")
    admitted = []
    for item in payload["blobs"]:
        raw = base64.b64decode(item["data_base64"], validate=True)
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if oid != item["oid"] or len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise RuntimeError("blob payload content mismatch: " + item["path"])
        result = subprocess.run(["git", "hash-object", "-w", "--stdin"], input=raw,
                                cwd=CHECKOUT, env=env, capture_output=True, check=True)
        if result.stdout.decode().strip() != item["oid"]:
            raise RuntimeError("Git rejected the expected blob identity")
        admitted.append({key: value for key, value in item.items() if key != "data_base64"})
    receipt["admitted_missing_blob_originals"] = admitted
    receipt["source_transfer_identity"] = identity(source_payload)
    persist()
    command("sparse-init", ["git", "sparse-checkout", "init", "--cone"], CHECKOUT)
    command("sparse-set", ["git", "sparse-checkout", "set", "codex-rs", "scripts", ".cargo"], CHECKOUT)
    command("checkout", ["git", "checkout", "--detach", COMMIT], CHECKOUT)
    head = command("head", ["git", "rev-parse", "HEAD"], CHECKOUT, True).strip()
    tree = command("tree", ["git", "rev-parse", "HEAD^{tree}"], CHECKOUT, True).strip()
    if (head, tree) != (COMMIT, TREE):
        raise RuntimeError("checked-out source identity mismatch")
    if command("initial-status", ["git", "status", "--porcelain=v1"], CHECKOUT, True).strip():
        raise RuntimeError("initial checkout is dirty")
    receipt["observed_head"], receipt["observed_tree"] = head, tree
    work = CHECKOUT / "codex-rs"
    receipt["lock_before"] = identity(work / "Cargo.lock")
    receipt["instructions"] = {
        str(path.relative_to(CHECKOUT)): identity(path)
        for path in (CHECKOUT / "AGENTS.md", CHECKOUT / "justfile", work / "rust-toolchain.toml")
    }
    old_receipt = json.loads((OLD / "receipt.json").read_text())
    if receipt["instructions"] != old_receipt["instructions"]:
        raise RuntimeError("repository instructions changed; inspect before qualification")
    if receipt["lock_before"] != old_receipt["lock_after"]:
        raise RuntimeError("Cargo.lock differs from the qualified v3 source")
    receipt["baseline_receipt_identity"] = identity(OLD / "receipt.json")
    for label, args in (("rustc", ["rustc", "--version"]), ("cargo", ["cargo", "--version"]),
                        ("just", ["just", "--version"]), ("nextest", ["cargo", "nextest", "--version"])):
        command(label, args, work)
    cache = OLD / "target"
    if not cache.is_dir() or (ROOT / "target").exists():
        raise RuntimeError("warm cache missing or new isolated target is not fresh")
    receipt["warm_cache_source"] = str(cache)
    command("clone-target-cache", ["/bin/cp", "-cR", str(cache), str(ROOT / "target")], ROOT)
    command("test", ["just", "test", "--locked", "-p", "codex-hepta-ndu"], work)
    receipt["tests_passed"] = True
    raw = (LOGS / "test.stderr").read_text() + (LOGS / "test.stdout").read_text()
    raw = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw)
    summary = re.search(r"(\d+) tests run: ([^\n]+)", raw)
    if summary:
        counts = {"tests_run": int(summary.group(1)), "summary": summary.group(0)}
        for label in ("passed", "failed", "skipped", "timed out"):
            match = re.search(r"(\d+) " + label, summary.group(2))
            if match:
                counts[label.replace(" ", "_")] = int(match.group(1))
        receipt["test_summary"] = counts
    persist()
    command("fix", ["just", "fix", "--locked", "-p", "codex-hepta-ndu"], work)
    receipt["fix_passed"] = True
    command("diff-after-fix", ["git", "diff", "--binary"], CHECKOUT)
    command("fmt", ["just", "fmt", "--base", BASE], work)
    receipt["fmt_passed"] = True
    command("diff-after-fmt", ["git", "diff", "--binary"], CHECKOUT)
    command("final-status", ["git", "status", "--porcelain=v1"], CHECKOUT)
    receipt["lock_after"] = identity(work / "Cargo.lock")
    if receipt["lock_before"] != receipt["lock_after"]:
        raise RuntimeError("Cargo.lock changed")
    receipt["source_files_after"] = {
        path: identity(CHECKOUT / path)
        for path in ("codex-rs/hepta-ndu/src/feedback_generation_protocol.rs",
                     "codex-rs/hepta-ndu/src/feedback_generation_tests.rs")
    }
    receipt["passed"] = True
except BaseException as exc:
    receipt["passed"] = False
    receipt["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    raise
finally:
    receipt["finished_unix"] = time.time()
    receipt["launcher"] = identity(Path(__file__))
    persist()
