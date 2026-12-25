"""Package immutable external evaluation outputs without fitting or re-scoring."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
from datetime import datetime, timezone


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def usable(path: Path) -> bool:
    return path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"


def dump(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def archive(path: Path, base: Path, members: list[Path]) -> dict:
    if path.exists():
        raise FileExistsError(path)
    with tarfile.open(path, "w:xz", preset=4) as target:
        for member in members:
            target.add(member, arcname=str(Path(base.name) / member.relative_to(base)),
                       recursive=False)
    return {"filename": path.name, "bytes": path.stat().st_size, "sha256": sha(path),
            "file_count": len(members)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--raw-archive", type=Path, required=True)
    args = parser.parse_args()
    run, evidence = args.run.resolve(), args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    args.raw_archive.parent.mkdir(parents=True, exist_ok=True)
    for source, name in [(args.audit, "independent_audit"),
                         (args.replay / "verification", "clean_reproduction_verification")]:
        shutil.copytree(source, run / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    execution = run / "clean_reproduction_execution"
    execution.mkdir()
    for source in sorted(args.replay.iterdir()):
        if usable(source):
            shutil.copy2(source, execution / source.name)
    files = sorted(p for p in run.rglob("*") if usable(p))
    entries = [{"path": str(p.relative_to(run)), "bytes": p.stat().st_size,
                "sha256": sha(p)} for p in files]
    manifest = {"schema": "hepta.external-writers.complete-run.v1",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "archive_root": run.name,
                "file_count": len(entries), "total_bytes": sum(x["bytes"] for x in entries),
                "excluded": ["__pycache__", "*.pyc", "RAW_FILES.json (this manifest)"],
                "replayed_data_are_not_independent_samples": True, "files": entries}
    dump(run / "RAW_FILES.json", manifest)
    shutil.copy2(run / "RAW_FILES.json", evidence / "COMPLETE_RUN_FILES.json")
    files.append(run / "RAW_FILES.json")
    compact_dirs = {"reproduce", "independent_audit", "clean_reproduction_verification",
                    "clean_reproduction_execution", "compatibility", "compatibility_v2"}
    compact = [p for p in files if p.relative_to(run).parts[0] in compact_dirs
               or len(p.relative_to(run).parts) == 1
               or (p.parent.name in {"law_analysis", "path_analysis", "cohort"}
                   and p.name in {"manifest.json", "summary.json", "acquisition_receipt.json"})
               or (p.parent.name == "acquisition" and p.name != "source.zip")]
    compact_info = archive(evidence / "external_reproduction_and_results.tar.xz", run, compact)
    print(json.dumps({"compact": compact_info}), flush=True)
    raw_info = archive(args.raw_archive, run, files)
    for entry in entries:
        path = run / entry["path"]
        if path.stat().st_size != entry["bytes"] or sha(path) != entry["sha256"]:
            raise RuntimeError(f"Input changed while packaging: {entry['path']}")
    result = {"schema": "hepta.external-writers.archives.v1", "compact": compact_info,
              "full": raw_info, "complete_manifest_sha256": sha(run / "RAW_FILES.json"),
              "inputs_unchanged": True, "finished_utc": datetime.now(timezone.utc).isoformat()}
    dump(evidence / "ARCHIVES.json", result)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
