"""Compile actual four-crate source and both Agentd helpers; never run qualification."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import time
import traceback


def identity(path):
    path = Path(path)
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cargo", required=True, type=Path)
    parser.add_argument("--toolchain", required=True)
    parser.add_argument("--allow-reviewed-draft", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    bundle = Path(__file__).resolve().parent
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    operations = []
    env = os.environ.copy()
    env.update({"RUSTUP_TOOLCHAIN": args.toolchain, "CARGO_TARGET_DIR": str(out / "target"), "CARGO_BUILD_JOBS": "2", "GIT_TERMINAL_PROMPT": "0", "RUSTFLAGS": "", "CARGO_ENCODED_RUSTFLAGS": ""})

    def run(argv, cwd):
        stamp = time.monotonic()
        completed = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=300, check=False)
        prefix = f"operation_{len(operations):02d}"
        (out / (prefix + ".stdout.txt")).write_text(completed.stdout)
        (out / (prefix + ".stderr.txt")).write_text(completed.stderr)
        operations.append({"argv": [str(item) for item in argv], "returncode": completed.returncode, "wall_seconds": time.monotonic() - stamp, "stdout": prefix + ".stdout.txt", "stderr": prefix + ".stderr.txt"})
        if completed.returncode != 0:
            raise RuntimeError(f"build command failed: {argv[0]}")
        return completed.stdout

    try:
        if run(["git", "rev-parse", "HEAD"], source).strip() != args.source_commit:
            raise ValueError("source commit mismatch")
        if run(["git", "status", "--porcelain"], source).strip() and not args.allow_reviewed_draft:
            raise ValueError("source checkout must be clean")
        manifest = json.loads((bundle / "SOURCE_MANIFEST.json").read_text())
        for name, expected in manifest["production_files"].items():
            if identity(source / name) != expected:
                raise ValueError(f"production source mismatch: {name}")
        for name, expected in manifest["crate_files"].items():
            if identity(source / "codex-rs" / name) != expected:
                raise ValueError(f"actual crate source mismatch: {name}")
        for name, expected in manifest["qualification_files"].items():
            if identity(bundle / name) != expected:
                raise ValueError(f"qualification source mismatch: {name}")
        work = out / "codex-rs"
        work.mkdir()
        for crate in ["hepta-types", "hepta-learning-artifacts", "hepta-infer-core", "hepta-neuron"]:
            shutil.copytree(source / "codex-rs" / crate, work / crate)
        adapter = work / "hepta-agentd" / "src"
        adapter.mkdir(parents=True)
        for name in ["pft_vocabulary_shard_adapter.rs", "pft_vocabulary_feature_adapter.rs"]:
            shutil.copyfile(source / "codex-rs/hepta-agentd/src" / name, adapter / name)
        shutil.copytree(bundle / "typed-consumer-qualification", work / "typed-consumer-qualification")
        shutil.copyfile(bundle / "slice.Cargo.toml", work / "Cargo.toml")
        shutil.copyfile(bundle / "slice.Cargo.lock", work / "Cargo.lock")
        copied_sources = {p.relative_to(work).as_posix(): identity(p) for p in sorted(work.rglob("*")) if p.is_file()}
        write_json(out / "COPIED_SOURCE_MANIFEST.json", {"schema": "pft.typed-hidden.copied-build-sources.v1", "files": copied_sources})
        version = run([str(args.cargo), "--version"], out).strip()
        rustc_version = run([str(args.cargo.parent / "rustc"), "--version", "--verbose"], out).strip()
        run([str(args.cargo), "build", "--offline", "--locked", "--release", "-p", "codex-pft-typed-consumer-qualification"], work)
        binary = out / "target/release/codex-pft-typed-consumer-qualification"
        write_json(out / "BINARY_IDENTITY.json", identity(binary))
        write_json(out / "BUILD_RESULT.json", {
            "schema": "pft.typed-hidden.build-only-result.v1", "status": "compiled",
            "source_commit": args.source_commit, "toolchain": args.toolchain, "cargo_version": version,
            "rustc_verbose": rustc_version, "reviewed_draft_before_git_freeze": args.allow_reviewed_draft,
            "native_producer_schema_sha256": json.loads((bundle / "profile/VERIFICATION_PROTOCOL.json").read_text())["native_producer_schema_sha256"],
            "effective_rustflags": env["RUSTFLAGS"], "effective_cargo_encoded_rustflags": env["CARGO_ENCODED_RUSTFLAGS"],
            "binary": identity(binary), "source_manifest": identity(bundle / "SOURCE_MANIFEST.json"),
            "full_agentd_built": False, "actual_agentd_adapter_compiled": True, "actual_agentd_feature_adapter_compiled": True,
            "mock_loader": False, "scientific_execution": False,
        })
    except BaseException as error:
        write_json(out / "BUILD_FAILURE.json", {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()})
        raise
    finally:
        own = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        write_json(out / "BUILD_EXECUTION.private.json", {
            "schema": "pft.typed-hidden.build-execution.v1", "source_commit": args.source_commit,
            "operations": operations, "wall_seconds": time.monotonic() - started,
            "self_cpu_seconds": own.ru_utime + own.ru_stime,
            "children_cpu_seconds": children.ru_utime + children.ru_stime,
            "self_peak_rss_kib": own.ru_maxrss, "max_child_peak_rss_kib": children.ru_maxrss,
            "rss_scope": "separate process maxima, not simultaneous aggregate memory",
            "scientific_execution": False,
        })


if __name__ == "__main__":
    main()
