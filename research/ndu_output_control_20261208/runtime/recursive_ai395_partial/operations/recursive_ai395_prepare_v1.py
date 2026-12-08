"""Create new pinned two-step inputs; no model load or scientific generation."""

import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import ssl
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request


ROOT = Path("/home/qq/HeptaRuntimeTasks/ndu-recursive-harmonic-two-step-20261208-88bf4ebef313")
CACHE = Path("/home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313/candidates/harmonic_qualification_ai395_v1")
BASE_NAME = "temporal_logmass_v2_candidate.tar.gz"
BASE_SHA = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
RUNNER_SHA = "5609d10609533708949618649997de6fc30ae5bc47cee86ed12c9eb136837357"
PROTOCOL_SHA = "ed1d7397af34013ffeca208f7d15ae418f358d6f9fabb4018e66c3b6f783a4e0"
ARCHIVE_SHA = "92ae8a8166785363d35c929d0aafbb9c7db95623d266aca518e3b1b16805927b"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def extract(raw, expected_root, count):
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        members, names = archive.getmembers(), set()
        require(len(members) == count, "Wrong immutable archive population")
        for member in members:
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute() and ".." not in path.parts
                    and path.parts[0] == expected_root and str(path) == member.name
                    and member.name not in names, "Unsafe or duplicate immutable archive member")
            names.add(member.name)
            destination = ROOT / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source, destination.open("xb") as target:
                shutil.copyfileobj(source, target)
            require(destination.stat().st_size == member.size, "Extracted immutable file length differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-url", required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--archive-bytes", required=True, type=int)
    parser.add_argument("--archive-members", required=True, type=int)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    address = urllib.parse.urlsplit(args.archive_url)
    require(address.scheme == "https" and address.netloc == "raw.githubusercontent.com"
            and not address.query and not address.fragment
            and re.match(r"^/TrillionniumFoundation/hepta-private-ci/[0-9a-f]{40}/", address.path),
            "Only the exact published task-owned repository archive is allowed")
    for pin in (args.archive_sha256, args.protocol_sha256):
        require(re.fullmatch("[0-9a-f]{64}", pin), "Invalid immutable identity")
    require(0 < args.archive_bytes <= 1048576 and 1 <= args.archive_members <= 64,
            "Unexpected small source-bundle size")
    require(args.protocol_sha256 == PROTOCOL_SHA and args.archive_sha256 == ARCHIVE_SHA
            and args.archive_bytes == 77585 and args.archive_members == 24,
            "Different final sealed source/protocol/archive")
    started = time.perf_counter()
    ROOT.mkdir(parents=True, exist_ok=False)
    write_json(ROOT / "PREPARATION_CLAIM.json", {
        "schema": "hepta.recursive-ai395.immutable-preparation.v1", "protocol_sha256": args.protocol_sha256,
        "archive_url": args.archive_url, "archive_sha256": args.archive_sha256,
        "generator_calls": 0, "optimizer_updates": 0, "prior_scientific_trees_modified": False})
    try:
        require(shutil.disk_usage(ROOT).free >= 8 * 1024**3, "Insufficient preregistered free disk")
        request = urllib.request.Request(args.archive_url, headers={"User-Agent": "HeptaRecursiveQualification/immutable-v1"})
        with urllib.request.urlopen(request, timeout=45, context=ssl.create_default_context()) as response:
            require(response.geturl().startswith("https://"), "Insecure immutable-source redirect")
            raw = response.read(args.archive_bytes + 1)
        require(len(raw) == args.archive_bytes and hashlib.sha256(raw).hexdigest() == args.archive_sha256,
                "Published source archive identity differs")
        source_archive = ROOT / "recursive_two_step_qualification_v1.tar.gz"
        with source_archive.open("xb") as stream:
            stream.write(raw)
        extract(raw, "recursive-harmonic-two-step-v1", args.archive_members)
        base_cache = CACHE / BASE_NAME
        require(base_cache.is_file() and not base_cache.is_symlink()
                and base_cache.stat().st_size == 279759 and sha(base_cache) == BASE_SHA,
                "Byte-exact retained base archive missing")
        with base_cache.open("rb") as source, (ROOT / BASE_NAME).open("xb") as target:
            shutil.copyfileobj(source, target)
        require(sha(ROOT / BASE_NAME) == BASE_SHA, "Copied base archive differs")
        extract((ROOT / BASE_NAME).read_bytes(), "temporal-logmass-v2", 79)
        study = ROOT / "recursive-harmonic-two-step-v1"
        runner_path = study / "source/run_recursive_qualification_v1.py"
        require(sha(runner_path) == RUNNER_SHA, "New reviewed runner differs")
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("sealed_recursive_runner", runner_path)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        protocol = runner.read_protocol(study / "RECURSIVE_PROTOCOL_V1.json", args.protocol_sha256)
        runner.verify_source(study / "source/RECURSIVE_SOURCE_MANIFEST_V1.json", protocol)
        require(protocol["selected_complete_cohort_profile"] == "ai395", "Different complete profile selected")
        tree = json.loads((study / "BUNDLE_TREE.json").read_bytes())["files"]
        actual = {p.relative_to(study).as_posix() for p in study.rglob("*") if p.is_file()}
        require(actual == set(tree) | {"BUNDLE_TREE.json"}, "Bundle exact set differs")
        for name, row in tree.items():
            path = runner.regular_file(study, name)
            require(sha(path) == row["sha256"] and path.stat().st_size == row["bytes"], "Bundle member differs")
        plan = json.loads((study / "EXECUTION_PLAN.json").read_bytes())
        require(plan["task_owned_root"] == str(ROOT) and plan["protocol_sha256"] == PROTOCOL_SHA
                and plan["source_manifest_sha256"] == protocol["source_manifest_sha256"]
                and plan["resource_limits"] == protocol["resource_limits"]
                and plan["selected_host"] == "ai395", "Final execution plan differs")
        ancestors = []
        for entry in protocol["immutable_dependencies"]["ancestors"]:
            source = CACHE / "original_ancestors" / entry["path"]
            require(source.is_file() and not source.is_symlink() and sha(source) == entry["file_sha256"],
                    "Original retained ancestor differs: " + entry["label"])
            destination = ROOT / "original_ancestors" / entry["path"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            with source.open("rb") as src, destination.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            require(sha(destination) == entry["file_sha256"], "Copied ancestor differs")
            ancestors.append({"label": entry["label"], "path": str(destination), "cache": str(source),
                              "file_sha256": sha(destination), "bytes": destination.stat().st_size,
                              "model_sha256_checked_by_scientific_loader": entry["model_sha256"]})
        require("torch" not in sys.modules, "Pure source preparation imported Torch")
        receipt = {"schema": "hepta.recursive-ai395.immutable-preparation.v1", "status": "ready_inputs",
                   "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
                   "archive": str(source_archive), "archive_sha256": sha(source_archive),
                   "archive_bytes": source_archive.stat().st_size, "base_archive_sha256": sha(ROOT / BASE_NAME),
                   "ancestors": ancestors, "selected_profile": "ai395", "runtime_rechecked_in_each_original_task": True,
                   "torch_imports": 0, "neural_model_loads": 0, "generator_calls": 0, "random_draws": 0,
                   "optimizer_updates": 0, "wall_seconds": time.perf_counter() - started}
        write_json(ROOT / "PREPARATION.json", receipt)
        print(json.dumps({"status": "ready_inputs", "root": str(ROOT),
                          "preparation_sha256": sha(ROOT / "PREPARATION.json"), "ancestors": len(ancestors)}))
    except BaseException as exc:
        write_json(ROOT / "PREPARATION_FAILED.json", {"exception": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc(), "generator_calls": 0, "new_scientific_dispatch": False})
        raise


if __name__ == "__main__":
    main()
