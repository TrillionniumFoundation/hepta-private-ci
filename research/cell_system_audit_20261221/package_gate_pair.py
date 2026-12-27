"""Archive exact inputs, execution and verifier evidence in bounded Git blobs."""

import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path
import tarfile
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--code-root", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--parts-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.archive.exists() or args.parts_dir.exists():
        raise ValueError("create-only archive and parts directory")
    started = time.perf_counter_ns()
    run = read(args.run_root / "RUN.json")
    qualification = read(args.run_root / "VERIFICATION_CORRECTED.json")
    correction = read(args.run_root / "VERIFIER_CORRECTION.json")
    if run["status"] != "COMPLETED_PENDING_INDEPENDENT_VERIFICATION" or qualification["status"] != "PASS_INDEPENDENT_NATIVE_GATE_PAIR_QUALIFICATION":
        raise ValueError("requires complete original execution and independent saved verification")
    freeze = read(args.run_root / "SOURCE_FREEZE.json")
    if digest((args.run_root / "VERIFICATION.json").read_bytes()) != correction["original_failure_report_sha256"]:
        raise ValueError("original independent verification failure changed")
    for name, pin in correction["evidence_before"].items():
        if digest((args.run_root / name).read_bytes()) != pin["sha256"]:
            raise ValueError("raw execution evidence changed during verifier correction")
    files = []
    for path in sorted(args.run_root.rglob("*")):
        if path.is_file():
            files.append(("run/" + str(path.relative_to(args.run_root)), path))
    for name, pin in freeze["source_files"].items():
        path = args.source_root / name
        raw = path.read_bytes()
        if len(raw) != pin["bytes"] or digest(raw) != pin["sha256"]:
            raise ValueError("original input changed: " + name)
        files.append(("source/" + name, path))
    files.append(("source/MATERIALIZATION.json", args.source_root / "MATERIALIZATION.json"))
    for name, pin in freeze["driver_files"].items():
        path = args.code_root / name
        if digest(path.read_bytes()) != pin["sha256"]:
            raise ValueError("executed source changed: " + name)
        files.append(("code/" + name, path))
    corrected = args.code_root / correction["corrected_verifier"]
    if digest(corrected.read_bytes()) != correction["corrected_verifier_sha256"] or qualification["verifier_sha256"] != correction["corrected_verifier_sha256"]:
        raise ValueError("corrected verifier source binding")
    files.append(("code/" + corrected.name, corrected))
    manifest = []
    args.archive.parent.mkdir(parents=True, exist_ok=True)
    with lzma.open(args.archive, "xb", preset=6) as compressed:
        with tarfile.open(fileobj=compressed, mode="w|") as archive:
            for name, path in sorted(files):
                if path.is_symlink() or not path.is_file() or ".." in Path(name).parts:
                    raise ValueError("regular bounded artifact path required")
                raw = path.read_bytes()
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(raw), 0o644, 0
                archive.addfile(info, io.BytesIO(raw))
                manifest.append(dict(path=name, bytes=len(raw), sha256=digest(raw)))
            raw = (json.dumps(dict(files=manifest), indent=2) + "\n").encode()
            info = tarfile.TarInfo("FILES.json")
            info.size, info.mode = len(raw), 0o644
            archive.addfile(info, io.BytesIO(raw))
    archive_ns = time.perf_counter_ns() - started
    raw = args.archive.read_bytes()
    args.parts_dir.mkdir(parents=True, exist_ok=False)
    parts = []
    for index, start in enumerate(range(0, len(raw), 256 * 1024)):
        piece = raw[start:start + 256 * 1024]
        name = f"evidence.tar.xz.part{index:03d}"
        with (args.parts_dir / name).open("xb") as stream:
            stream.write(piece)
        parts.append(dict(path=name, bytes=len(piece), sha256=digest(piece)))
    report = dict(schema="hepta.native-gate-pair.archive.v1", archive_filename=args.archive.name,
                  archive_bytes=len(raw), archive_sha256=digest(raw), archive_wall_ns=archive_ns,
                  raw_files=len(files), raw_bytes=sum(row["bytes"] for row in manifest),
                  source_freeze_sha256=run["source_freeze_sha256"], parts=parts,
                  first_verifier_failure_retained=True, verifier_correction="one original string-schema assertion",
                  archive_contains=["original pinned inputs and native libraries", "frozen driver and independent verifier",
                                    "all native frames, original SQLite owners and cold replay", "process reports and verification"],
                  parts_are_lossless=True, maximum_part_bytes=256 * 1024)
    (args.parts_dir / "ARCHIVE.json").write_text(json.dumps(report, indent=2) + "\n")
    # Read the completed compressed archive, independently from its creation.
    with tarfile.open(args.archive, "r:xz") as archive:
        index = json.load(archive.extractfile("FILES.json"))
        for row in index["files"]:
            saved = archive.extractfile(row["path"]).read()
            if len(saved) != row["bytes"] or digest(saved) != row["sha256"]:
                raise ValueError("completed archive readback failed")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
