"""Prepare an immutable SHD target cache using the original pinned implementation."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

import torch

from real_compare import digest, file_digest, groups, panel, registrations

PIN = "59031e4f17081770275c27619b8ca7d8d5ef52ab"


def prepare(source_root, mass_path, destination):
    source_root = Path(source_root).resolve()
    mass_path = Path(mass_path).resolve()
    destination = Path(destination).resolve()
    if mass_path.name != "mass.npz":
        raise ValueError("original loader selects its manifest by the mass.npz filename")
    if destination.exists() or destination.with_suffix(".receipt.json").exists():
        raise FileExistsError("use a fresh immutable cache destination")
    started = perf_counter()
    manifest = json.loads((source_root / "source_manifest.json").read_text())
    if manifest["commit"] != PIN:
        raise ValueError("wrong preprocessing/model source commit")
    for name, record in manifest["files"].items():
        if file_digest(source_root / name) != record["sha256"]:
            raise ValueError("pinned source changed: " + name)
    verification_seconds = perf_counter() - started
    at = perf_counter()
    sys.path[:0] = [str(source_root / "active"), str(source_root)]
    module = importlib.import_module("price_targets")
    if Path(module.__file__).resolve() != source_root / "active" / "price_targets.py":
        raise ValueError("unexpected target-generator module")
    import_seconds = perf_counter() - at
    at = perf_counter()
    cache = module.prepare(str(mass_path))
    preparation_seconds = perf_counter() - at
    registered, registration_hashes = registrations(source_root / "active")
    comparisons = []
    for group in groups(cache, registered):
        result = panel(*group["query"], cache["w0"])
        comparisons.append(dict(
            **{k: group["metadata"][k] for k in ("k", "seed", "shots", "support")},
            query_n=len(group["query"][1]), expected_hits=group["expected_hits"],
            actual_hits=result["hits"], match=result["hits"] == group["expected_hits"],
        ))
    if digest(cache["target"]) != cache["setup"]["sha"]:
        raise ValueError("target identity")
    # Preserve the expensive generated cache even if a historical score audit fails.
    destination.parent.mkdir(parents=True, exist_ok=True)
    at = perf_counter()
    with destination.open("xb") as stream:
        torch.save(cache, stream)
    write_seconds = perf_counter() - at
    result = dict(
        source_commit=PIN, source_manifest_sha256=file_digest(source_root / "source_manifest.json"),
        source_files=manifest["files"], mass_sha256=file_digest(mass_path),
        cache_sha256=file_digest(destination), cache_bytes=destination.stat().st_size,
        python=sys.version, torch=torch.__version__, platform=platform.platform(),
        registration_sha256=registration_hashes, historical_baselines=comparisons,
        all_historical_baselines_match=all(row["match"] for row in comparisons),
        source_verification_seconds=verification_seconds, import_seconds=import_seconds,
        preparation_seconds=preparation_seconds, cache_write_seconds=write_seconds,
        total_seconds=perf_counter()-started, setup=cache["setup"],
        teacher_total_seconds=sum(row["teacher"] for row in cache["rows"]),
        raw_data_not_committed=True,
    )
    destination.with_suffix(".receipt.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
    if not result["all_historical_baselines_match"]:
        raise ArithmeticError("historical baseline differs; cache retained for diagnosis")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--mass", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = prepare(args.source_root, args.mass, args.out)
    print(json.dumps({
        "cache_sha256":result["cache_sha256"],
        "all_historical_baselines_match":result["all_historical_baselines_match"],
        "preparation_seconds":result["preparation_seconds"],
    }, allow_nan=False))
