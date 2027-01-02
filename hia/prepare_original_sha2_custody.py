"""Restore and admit the exact original SHA2 dependency custody before CI.

This prepares the existing oracle's byte-bound dependency input. It runs no
Cargo command, original Rust oracle, HIA compiler or product test. The original
custody admission remains authoritative and is executed without substitutions.
"""

import argparse
import hashlib
import importlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile


ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = Path("hia/tests/fixtures/original_sha2_dependency_custody.tar.gz")
ARCHIVE_BYTES = 5_935_735
ARCHIVE_SHA256 = "e33dad0bd14d3f4579f8ead18533809aa16d62b3efa06c6f737da6f48f76de3f"
ARCHIVE_FILES = 681
ARCHIVE_EXPANDED_BYTES = 19_779_121
ENVIRONMENT = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
HOST = "x86_64-unknown-linux-gnu"


def archive_bytes(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("original custody archive must be a distinct regular file")
    if info.st_size != ARCHIVE_BYTES:
        raise ValueError("original custody archive length differs")
    raw = path.read_bytes()
    if len(raw) != ARCHIVE_BYTES or hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("original custody archive bytes differ")
    return raw


def restore_archive(raw, destination):
    # Hash the exact compressed transport before interpreting any archive path.
    if len(raw) != ARCHIVE_BYTES or hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("original custody archive bytes differ")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        members = archive.getmembers()
        names = set()
        if (len(members) != ARCHIVE_FILES
                or sum(member.size for member in members) != ARCHIVE_EXPANDED_BYTES):
            raise ValueError("original custody archive inventory differs")
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.isfile() or path.is_absolute() or ".." in path.parts
                    or not path.parts or path.as_posix() != member.name
                    or member.name in names):
                raise ValueError("original custody archive path or type differs")
            names.add(member.name)
        destination.mkdir(mode=0o700)
        for member in members:
            path = destination / member.name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with archive.extractfile(member) as stream:
                raw_file = stream.read(member.size + 1)
            if len(raw_file) != member.size:
                raise ValueError("original custody archive member length differs")
            with path.open("xb") as output:
                output.write(raw_file)
            path.chmod(0o644)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def prepare(repo, archive, output, rustc):
    repo = repo.resolve(strict=True)
    output = output.absolute()
    if output.is_relative_to(repo) or any(character in str(output) for character in "\r\n"):
        raise ValueError("preparation output must be outside the checkout with a single-line path")
    if output.exists() or output.is_symlink():
        raise FileExistsError("preparation output already exists; preserve prior evidence")
    output = output.resolve(strict=False)
    if output.is_relative_to(repo):
        raise ValueError("preparation output resolves inside the checkout")
    raw = archive_bytes(archive)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(mode=0o700)
    report = {
        "schema": "codex.hia.original-sha2-custody-preparation.v1",
        "status": "failed", "inputs": {}, "cargo_commands": 0,
        "original_rust_executions": 0, "native_compiler_commands": 0,
        "whole_product_qualified": False,
    }
    before = None
    try:
        sys.path.insert(0, str(repo / "hia/tests"))
        dependency = importlib.import_module("intuition_request_admission_dependencies")
        oracle = importlib.import_module("prompt_local_shadow_encoding_oracle")
        original = importlib.import_module("intuition_request_admission_oracle")
        custody = importlib.import_module("prompt_local_shadow_encoding_dependency_custody")
        for module in (dependency, oracle, original, custody):
            dependency.track(report, Path(module.__file__).resolve(strict=True))
        dependency.track(report, Path(__file__).resolve(strict=True))
        dependency.track(report, archive, {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA256})
        destination = output / "custody"
        restore_archive(raw, destination)
        work = output / "admission"
        work.mkdir(mode=0o700)
        rustc = rustc.resolve(strict=True)
        if rustc.name != "rustc":
            raise ValueError("an explicit actual rustc executable is required")
        manifest = oracle.admit_originals(report)
        before = original.original_toolchain_snapshot(rustc, HOST, report, record_inputs=True)
        before_path = work / "toolchain-before.json"
        write_json(before_path, before)
        report["original_toolchain"] = {"before": dependency.track(report, before_path)}
        sha2, closure = custody.admit_sha2_custody(
            destination, work, rustc, HOST, oracle.FIXTURE, manifest, report,
        )
        report.update(
            status="prepared", directory=str(destination), sha2=str(sha2), closure=str(closure),
            archive_sha256=ARCHIVE_SHA256, archive_bytes=ARCHIVE_BYTES,
        )
    except Exception as error:
        report["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        try:
            if before is not None:
                after = original.original_toolchain_snapshot(rustc, HOST, report, record_inputs=False)
                after_path = output / "admission/toolchain-after.json"
                write_json(after_path, after)
                report["original_toolchain"]["after"] = dependency.track(report, after_path)
                if before != after:
                    raise ValueError("current compiler or complete standard library changed")
                report["original_toolchain"]["unchanged"] = True
            for path, digest in list(report["inputs"].items()):
                current = dependency.identity(Path(path))
                if current["sha256"] != digest:
                    raise ValueError("preparation input changed: " + path)
            report["inputs_unchanged"] = True
        except Exception as error:
            report["status"] = "failed"
            report["final_error"] = type(error).__name__ + ": " + str(error)
            raise
        finally:
            write_json(output / "preparation.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--github-env", type=Path)
    args = parser.parse_args(argv)
    try:
        report = prepare(args.repo, args.archive or args.repo / ARCHIVE, args.output, args.rustc)
        # Publish the selector only after complete original admission and posthash.
        if args.github_env is not None:
            with args.github_env.open("a", encoding="utf-8") as stream:
                stream.write(ENVIRONMENT + "=" + report["directory"] + "\n")
        print(json.dumps({"status": report["status"], "directory": report["directory"],
                          "report": str(args.output / "preparation.json")}, sort_keys=True))
        return 0
    except Exception as error:
        print(json.dumps({"status": "failed", "error": type(error).__name__ + ": " + str(error),
                          "report": str(args.output / "preparation.json")}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
