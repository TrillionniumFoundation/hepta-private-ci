"""Reconstruct recorded replay bytes from original archives and new timing overlays.

This is evidence reconstruction, not model training or another confirmation run.
The manifest's hash must be checked against the published evidence inventory.
"""

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import time


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(data, expected):
    if len(data) != expected["bytes"] or digest(data) != expected["sha256"]:
        raise ValueError("evidence byte count or SHA256 mismatch")
    return data


def unpack(data):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        result = {}
        for member in archive.getmembers():
            path = Path(member.name)
            if not member.isfile() or path.is_absolute() or ".." in path.parts:
                raise ValueError("only relative regular-file evidence is admitted")
            if member.name in result:
                raise ValueError("duplicate archive member")
            result[member.name] = archive.extractfile(member).read()
        return result


def reconstruct(args):
    start = time.perf_counter()
    raw_manifest = args.manifest.read_bytes()
    manifest = json.loads(gzip.decompress(raw_manifest))
    overlay_path = args.overlay or args.repo / manifest["overlay"]["path"]
    overlay = unpack(checked(overlay_path.read_bytes(), manifest["overlay"]))
    if set(overlay) != set(manifest["overlay"]["members"]):
        raise ValueError("overlay membership differs from the frozen inventory")
    for name, data in overlay.items():
        checked(data, manifest["overlay"]["members"][name])
    args.output.mkdir(parents=True, exist_ok=False)
    records, total_bytes, total_files = [], 0, 0
    for condition in manifest["conditions"]:
        name = condition["condition"]
        if not re.fullmatch(r"(?:constant_mode|observed_switch|hidden_goal|hidden_mode)-\d+", name):
            raise ValueError("unexpected condition identifier")
        base = condition["base_archive"]
        if base["source"] == "retained_original_archive":
            env = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
            object_sha = subprocess.check_output(
                ["git", "rev-parse", f"{base['commit']}:{base['path']}"],
                cwd=args.repo, env=env, text=True,
            ).strip()
            if object_sha != base["sha"]:
                raise ValueError("original archive differs from pinned commit")
            data = subprocess.check_output(
                ["git", "cat-file", "blob", base["sha"]], cwd=args.repo, env=env,
            )
            if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != base["sha"]:
                raise ValueError("original Git blob SHA mismatch")
        elif base["source"] == "new_replay_archive":
            path = (args.new_archives / Path(base["path"]).name
                    if args.new_archives else args.repo / base["path"])
            data = path.read_bytes()
        else:
            raise ValueError("unknown archive provenance")
        values = unpack(checked(data, base))
        expected = condition["expected_members"]
        if set(values) != set(expected):
            raise ValueError("base archive membership mismatch")
        for timing in ("TRAINING.json", "confirmation_8.json", "confirmation_16.json"):
            values[timing] = overlay[f"{name}/{timing}"]
        with tempfile.TemporaryDirectory(prefix="condition-", dir=args.output) as temp:
            destination = Path(temp) if args.verify_only else args.output / name
            if not args.verify_only:
                destination.mkdir()
            for member_name, value in values.items():
                if Path(member_name).name != member_name:
                    raise ValueError("condition member must have a flat name")
                path = destination / member_name
                path.write_bytes(value)
                checked(path.read_bytes(), expected[member_name])
                total_files += 1
                total_bytes += len(value)
            if {x.name for x in destination.iterdir()} != set(expected):
                raise ValueError("materialized directory membership mismatch")
        records.append({"condition": name, "files": len(expected),
                        "base_source": base["source"], "exact": True})
    report = {
        "schema": "hepta.cell.mask-replay-materialization.v1",
        "manifest_sha256": digest(raw_manifest),
        "overlay_sha256": manifest["overlay"]["sha256"],
        "conditions": records, "files": total_files, "bytes": total_bytes,
        "timing_reports_overlaid": len(overlay),
        "all_materialized_files_exact": True,
        "verification_temporary_directories_removed": args.verify_only,
        "original_missing_containers_recovered": False,
        "independent_confirmation": False,
        "wall_seconds": time.perf_counter() - start,
    }
    (args.output / "RECONSTRUCTION_CHECK.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps({k: v for k, v in report.items() if k != "conditions"}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--overlay", type=Path)
    parser.add_argument("--new-archives", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    reconstruct(parser.parse_args())
