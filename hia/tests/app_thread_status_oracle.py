"""Compile and observe the literal f46 thread-status expressions.

Only the test watch sink and ABI transport are substituted. The native candidate
and its Rust transition implementation are never linked into this oracle.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[2]
REVISION = "f46cb805edc6235d354ec45ae23ee1a82d681cd7"
BLOB = "4f0a83e7056b987b52ae372a49ade989a5c527e6"
SOURCE_SHA = "bb89187e4e1cddf27e34bb49223bac046a07afaf54f40ab0e51824cf1c6716c8"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def original_inputs(contract):
    expected = contract["original_oracle"]
    source = ROOT / expected["path"]
    provenance_path = ROOT / expected["provenance_path"]
    raw = source.read_bytes()
    provenance_raw = provenance_path.read_bytes()
    require(len(raw) == expected["bytes"] and digest(raw) == expected["sha256"],
            "original source oracle differs")
    require(digest(provenance_raw) == expected["provenance_sha256"],
            "original expression provenance differs")
    provenance = json.loads(provenance_raw)
    authority = contract["source_authority"]
    require(provenance["schema"] == "codex.hia.app-thread-status-source-oracle.v1"
            and provenance["original_revision"] == authority["revision"] == REVISION
            and provenance["original_git_blob"] == authority["git_blob"] == BLOB
            and provenance["original_sha256"] == authority["sha256"] == SOURCE_SHA
            and provenance["original_path"] == authority["path"]
            == "codex-rs/app-server/src/thread_status.rs"
            and provenance["oracle_path"] == expected["path"]
            and provenance["oracle_sha256"] == expected["sha256"]
            and provenance["oracle_bytes"] == len(raw),
            "source oracle authority differs")
    fragments = provenance["source_fragments"]
    require(set(fragments) == {
        "state.upsert_thread", "state.remove_thread", "state.update_runtime",
        "state.status_for", "state.loaded_status_for_thread", "state.status_changed_notification",
        "RuntimeFacts", "loaded_thread_status", "resolve_thread_status", "pending_counter",
        "ThreadWatchActiveGuardType", "closure.started", "closure.stopped",
        "closure.shutdown", "closure.error", "closure.requested", "closure.released",
    }, "source oracle statement inventory differs")
    for name, row in fragments.items():
        fragment = row["original_text"].encode()
        require(len(fragment) == row["bytes"] and digest(fragment) == row["sha256"]
                and fragment in raw, "original expression was changed: " + name)
    return source, provenance, {
        str(source): digest(raw), str(provenance_path): digest(provenance_raw),
    }


def run_original(command, work, name, *, input_bytes=None, timeout=180):
    try:
        result = subprocess.run(command, cwd=ROOT / "codex-rs", input=input_bytes,
                                capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout or b""
        stderr = error.stderr or b""
        (work / (name + ".stdout")).write_bytes(stdout)
        (work / (name + ".stderr")).write_bytes(stderr)
        receipt = {
            "command": list(command), "returncode": None,
            "timeout_seconds": timeout, "timed_out": True, "passed": False,
            "stdout": {"bytes": len(stdout), "sha256": digest(stdout)},
            "stderr": {"bytes": len(stderr), "sha256": digest(stderr)},
        }
        (work / (name + ".timeout.json")).write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        raise
    (work / (name + ".stdout")).write_bytes(result.stdout)
    (work / (name + ".stderr")).write_bytes(result.stderr)
    require(result.returncode == 0,
            name + " exited nonzero: " + result.stderr.decode(errors="replace"))
    return result


def build_original(contract, work, report):
    source, provenance, bound = original_inputs(contract)
    rustc = os.environ.get("RUSTC")
    if rustc is None:
        rustup = shutil.which("rustup")
        require(rustup, "rustup is needed to resolve the real compiler")
        result = run_original([rustup, "which", "rustc"], work, "rustup-which")
        rustc = result.stdout.decode().strip()
    compiler = Path(rustc).resolve(strict=True)
    version = run_original([str(compiler), "-Vv"], work, "rustc-version").stdout.decode()
    toolchain = ROOT / "codex-rs/rust-toolchain.toml"
    channel = tomllib.loads(toolchain.read_text())["toolchain"]["channel"]
    require("release: " + channel + "\n" in version,
            "source oracle compiler differs from the current locked Rust toolchain")
    bound[str(toolchain)] = digest(toolchain.read_bytes())
    compiler_files = [
        compiler,
        *(compiler.parent.parent / "lib").glob("librustc_driver*.so"),
        *(compiler.parent.parent / "lib").glob("libLLVM*.so*"),
    ]
    require(len(compiler_files) >= 2, "real Rust compiler closure is incomplete")
    for path in compiler_files:
        bound[str(path)] = digest(path.read_bytes())
    binary = work / "original-thread-status"
    command = [str(compiler), "--edition=2024", str(source), "-o", str(binary)]
    run_original(command, work, "original-compilation")
    bound[str(binary)] = digest(binary.read_bytes())
    report["original_compilation"] = {
        "source_revision": REVISION, "source_fragments": {
            name: {key: row[key] for key in ("bytes", "sha256")}
            for name, row in provenance["source_fragments"].items()
        },
        "source_sha256": bound[str(source)],
        "command": command, "rustc": str(compiler), "rustc_version": version,
        "binary": str(binary), "binary_sha256": bound[str(binary)],
        "bindings": bound,
        "scope": "Literal original f46 state methods, event closures, projection and resolver; "
                 "test-only watch sink and equivalent enum transport. Actual watch/JSON-RPC "
                 "behavior requires the retained App product suites.",
        "Cargo_builds": 0,
    }
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in bound.items()),
            "original compiler or source changed during compilation")
    return binary, bound


def evaluate(binary, requests, work, report):
    unique = list(dict.fromkeys(requests))
    require(unique, "empty original request corpus")
    raw = b"".join(unique)
    (work / "original-inputs.bin").write_bytes(raw)
    result = run_original([str(binary)], work, "original-observations", input_bytes=raw)
    require(len(result.stdout) == len(unique) * 80, "incomplete original observations")
    expected = {request: result.stdout[index * 80:(index + 1) * 80]
                for index, request in enumerate(unique)}
    report["original_execution"] = {
        "cases": len(unique), "input_bytes": len(raw), "input_sha256": digest(raw),
        "output_bytes": len(result.stdout), "output_sha256": digest(result.stdout),
    }
    return expected
