"""Verify a pinned public-source successor before retained-image Q30 replay.

The successor is repository evidence, not an HIA issuer artifact or deployment.
The historical binding is retained unchanged and still rejects the public receipt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

BINDING_SHA256 = "a6f62430fbdd281fcd2aefe08db50c616b898a483f2a44cfaa8e76709d42f3e2"
MAX_FILE_BYTES = 1048576


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_file(root, relative):
    """Read a bounded regular file without following any path component."""
    directory = root.absolute()
    if directory.resolve(strict=True) != directory:
        raise ValueError("symlink in source directory")
    parts = Path(relative).parts
    if not parts or Path(relative).is_absolute() or ".." in parts:
        raise ValueError("unsafe relative source path")
    descriptors = []
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        descriptors.append(fd)
        for part in parts[:-1]:
            fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            descriptors.append(fd)
        opened = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        descriptors.append(opened)
        before = os.fstat(opened)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size > MAX_FILE_BYTES):
            raise ValueError("source must be a small, single-link regular file")
        chunks, total = [], 0
        while True:
            block = os.read(opened, 65536)
            if not block:
                break
            total += len(block)
            if total > MAX_FILE_BYTES:
                raise ValueError("source grew beyond byte limit")
            chunks.append(block)
        after = os.fstat(opened)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                before.st_ctime_ns, before.st_nlink) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                after.st_ctime_ns, after.st_nlink):
            raise ValueError("source changed while reading")
        return b"".join(chunks)
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def validate(source, binding_path):
    binding_bytes = read_file(binding_path.parent, binding_path.name)
    if digest(binding_bytes) != BINDING_SHA256:
        raise ValueError("successor manifest differs from pinned public schema")
    binding = json.loads(binding_bytes)
    predecessor = binding["predecessor"]
    snapshot = {predecessor["path"]: read_file(source, predecessor["path"])}
    if digest(snapshot[predecessor["path"]]) != predecessor["sha256"]:
        raise ValueError("historical predecessor changed")
    old = json.loads(snapshot[predecessor["path"]])
    receipt_path = binding["public_receipt"]["path"]
    if (old["files"][receipt_path] != predecessor["recorded_build_receipt_sha256"]
            or old["build_receipt"]["sha256"] != predecessor["recorded_build_receipt_sha256"]):
        raise ValueError("historical receipt identity differs")
    for relative, expected in binding["files"].items():
        data = read_file(source, relative)
        if digest(data) != expected:
            raise ValueError("frozen byte identity mismatch: " + relative)
        snapshot[relative] = data
    changed = {path: digest(snapshot[path]) for path, expected in old["files"].items()
               if digest(snapshot[path]) != expected}
    if changed != {receipt_path: binding["public_receipt"]["sha256"]}:
        raise ValueError("unexpected predecessor differences")
    receipt = json.loads(snapshot[receipt_path])
    core, obj, image = (binding["files"][key] for key in (
        "canonical_program.json", "native/program.o", "native/program.so"))
    if (receipt["core_sha256"] != core or receipt["candidate"]["sha256"] != core
            or receipt["object_sha256"] != obj or receipt["object_artifact"]["sha256"] != obj
            or receipt["native_artifact"]["sha256"] != image
            or receipt["native_build"]["core_sha256"] != core
            or receipt["native_build"]["object_sha256"] != obj
            or receipt["native_build"]["artifact_sha256"] != image):
        raise ValueError("public receipt core/object/image links differ")
    return binding_bytes, snapshot


def replay(source, binding_path, out):
    binding_bytes, snapshot = validate(source, binding_path)
    binding = json.loads(binding_bytes)
    if sys.platform != "linux":
        raise ValueError("frozen qualification requires Linux x86-64")
    out.mkdir(parents=False, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="hcsn-public-q30-") as temporary:
        staging = Path(temporary)
        for relative, data in snapshot.items():
            path = staging / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        successor = staging / "PUBLIC_BINDING.json"
        successor.write_bytes(binding_bytes)
        environment = dict(os.environ)
        environment.pop("PYTHONPATH", None)
        environment.pop("PYTHONHOME", None)
        result = subprocess.run(
            [sys.executable, "-B", str(staging / "qualify_native.py"),
             "--directory", str(staging), "--binding", str(successor),
             "--out", str(out / "replay")],
            capture_output=True, text=True, timeout=60, env=environment, cwd=staging,
        )
        (out / "stdout.txt").write_text(result.stdout)
        (out / "stderr.txt").write_text(result.stderr)
        if result.returncode:
            raise RuntimeError("frozen qualifier failed; inspect retained logs")
    qualified_path = out / "replay/QUALIFICATION.json"
    qualified = json.loads(qualified_path.read_bytes())
    if (qualified["status"] != "passed" or not qualified["complete"]
            or not qualified["native_code_executed"] or qualified["native_calls"] != 28672
            or any(qualified[key] != 0 for key in (
                "integer_mismatches", "box_failures", "float_bound_failures"))
            or not qualified["all_frozen_files_unchanged"]):
        raise ValueError("incomplete native replay or mismatches")
    trace = out / "replay/TRACE.csv.gz"
    if digest(trace.read_bytes()) != qualified["trace"]["sha256"]:
        raise ValueError("trace identity differs")
    after_binding, after_snapshot = validate(source, binding_path)
    if after_binding != binding_bytes or after_snapshot != snapshot:
        raise ValueError("input evidence changed during replay")
    report = {
        "schema": "hepta.hcsn.q30.public-source-successor-verification.v1",
        "status": "passed",
        "predecessor_status_on_public_source": "rejected",
        "predecessor_sha256": binding["predecessor"]["sha256"],
        "public_receipt_sha256": binding["public_receipt"]["sha256"],
        "successor_binding_sha256": digest(binding_bytes),
        "verifier_sha256": digest(Path(__file__).read_bytes()),
        "source_files_sha256": binding["files"],
        "snapshot_execution": True,
        "original_sources_unchanged": True,
        "qualification_sha256": digest(qualified_path.read_bytes()),
        "trace_sha256": digest(trace.read_bytes()),
        "native_calls": qualified["native_calls"],
        "integer_mismatches": qualified["integer_mismatches"],
        "box_failures": qualified["box_failures"],
        "float_bound_failures": qualified["float_bound_failures"],
        "claims": binding["claims"],
    }
    (out / "VERIFY_REPORT.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=here.parent / "hia_q30_boundary_20261222")
    parser.add_argument("--binding", type=Path, default=here / "PUBLIC_BINDING.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = replay(args.source.absolute(), args.binding.absolute(), args.out.absolute())
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
