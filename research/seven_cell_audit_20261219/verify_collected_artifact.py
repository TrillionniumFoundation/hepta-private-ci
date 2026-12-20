"""Verify and compact collected cloud artifacts without retraining or relabeling."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
    return value.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "output", "verifier", "compact-output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    require(sha(args.archive) == args.expected_sha256, "collected archive differs")
    root.mkdir(parents=True, exist_ok=False)
    with tarfile.open(args.archive, "r:gz") as archive:
        for member in archive.getmembers():
            path = Path(member.name)
            require(
                not path.is_absolute()
                and ".." not in path.parts
                and path.parts[0] in ("source", "evidence")
                and (member.isfile() or member.isdir()),
                "unexpected archive entry",
            )
        archive.extractall(root, filter="data")
    source_manifest = json.loads((root / "source/SOURCE_MANIFEST.json").read_text())
    evidence_manifest = json.loads((root / "evidence/MANIFEST.json").read_text())
    for name, expected in source_manifest["files"].items():
        path = (root / "source" / name).resolve()
        require(
            path.is_relative_to(root / "source") and sha(path) == expected,
            "source bytes differ: " + name,
        )
    for name, expected in evidence_manifest.items():
        path = (root / name).resolve()
        require(
            path.is_relative_to(root / "evidence") and sha(path) == expected,
            "evidence bytes differ: " + name,
        )
    actual = {
        str(p.relative_to(root)) for p in (root / "evidence").rglob("*") if p.is_file()
    }
    require(
        actual == set(evidence_manifest) | {"evidence/MANIFEST.json"},
        "unindexed evidence",
    )
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    command = [
        sys.executable,
        "-B",
        str(args.verifier.resolve()),
        "--run",
        str(root / "evidence/joint_continual"),
        "--source",
        str(root / "source"),
        "--output",
        str(root / "COLD_VERIFICATION.json"),
        "--require-confirmation",
    ]
    started = time.perf_counter()
    with (
        (root / "verification.stdout").open("xb") as out,
        (root / "verification.stderr").open("xb") as err,
    ):
        process = subprocess.run(command, stdout=out, stderr=err, env=env, timeout=240)
    verification_wall = time.perf_counter() - started
    verification = json.loads((root / "COLD_VERIFICATION.json").read_text())
    require(
        process.returncode == 0 and verification["status"] == "VERIFIED",
        "cold verification failed",
    )
    result = json.loads((root / "evidence/joint_continual/RESULT.json").read_text())
    run = json.loads((root / "evidence/run.json").read_text())
    require(
        run["status"] == "COMPLETED" and run["source_manifest"] == source_manifest,
        "runner or source identity differs",
    )
    summary = dict(
        status="VERIFIED",
        archive_sha256=args.expected_sha256,
        original_archive_bytes=args.archive.stat().st_size,
        source_files=len(source_manifest["files"]),
        evidence_files=len(evidence_manifest),
        source_commit=source_manifest["base_commit"],
        seed_groups=result["seed_groups"],
        cases=len(verification["cases"]),
        interaction_panels=verification["interaction_panels"],
        study=result,
        runner_wall_seconds=run["wall_seconds"],
        stages=run["stages"],
        verification_wall_seconds=verification_wall,
        verification_sha256=sha(root / "COLD_VERIFICATION.json"),
        verifier_sha256=sha(args.verifier),
        primary_verifier_sha256=verification["primary_verifier_sha256"],
        limits=verification["limits"],
    )
    with (root / "REVIEW.json").open("x") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
    require(
        all(sha(root / name) == value for name, value in evidence_manifest.items()),
        "raw artifacts changed",
    )
    with tarfile.open(args.compact_output, "x:xz", preset=6) as compact:
        for name in (
            "source",
            "evidence",
            "COLD_VERIFICATION.json",
            "REVIEW.json",
            "verification.stdout",
            "verification.stderr",
        ):
            compact.add(root / name, arcname=name)
    print(
        json.dumps(
            dict(
                summary=summary,
                compact=dict(
                    path=str(args.compact_output),
                    bytes=args.compact_output.stat().st_size,
                    sha256=sha(args.compact_output),
                ),
            ),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
