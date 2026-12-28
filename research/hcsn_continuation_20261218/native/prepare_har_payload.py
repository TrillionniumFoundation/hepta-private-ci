"""Package frozen HAR source as one Python file; do not execute its science."""

import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zlib


HERE = Path(__file__).resolve().parent
SOURCE_LIMIT = 262144
ARCHIVE_BUDGET = 9 * 1048576


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def relative(name):
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("A relative POSIX source path is required")
    if PurePosixPath(name).is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError("All source paths must remain within the selected package root")
    return name


def build(arguments):
    root = arguments.package_root.resolve()
    files = {}

    def include(name, expected=None, external=None):
        name = relative(name)
        path = external if external is not None else root / name
        if path.stat().st_size > SOURCE_LIMIT:
            raise ValueError("An input is too large for the source-only bundle: " + name)
        content = path.read_bytes()
        text = content.decode("utf-8")
        observed = sha256(content)
        if expected is not None and observed != expected:
            raise ValueError("Frozen input changed before packaging: " + name)
        item = {"content": text, "bytes": len(content), "sha256": observed}
        if name in files and files[name] != item:
            raise ValueError("Conflicting source identity: " + name)
        if name.endswith(".py"):
            ast.parse(text, filename=name)
        elif name.endswith(".json"):
            json.loads(text)
        files[name] = item
        return item

    def include_manifest(name):
        content = include(name)["content"]
        manifest = json.loads(content)
        for row in manifest["files"]:
            if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
                raise ValueError("Manifest contains a non-SHA256 source identity")
            item = include(row["path"], expected=row["sha256"])
            if item["bytes"] != row["bytes"]:
                raise ValueError("Frozen input byte count differs: " + row["path"])

    protocol_name = relative(arguments.protocol)
    protocol = json.loads(include(protocol_name)["content"])
    if protocol.get("status") != "frozen":
        raise ValueError("Freeze the protocol and its source manifest before packaging")
    include_manifest(protocol["source_manifest"])
    required = ["model.py", "analytic.py", "qualification.py"]
    budget, seed = 480, None
    if arguments.mode == "seed":
        if arguments.seed not in protocol["training"]["seeds"]:
            raise ValueError("Seed is not in the frozen protocol")
        if arguments.qualification_summary is None:
            raise ValueError("Training requires the exact retained qualification summary")
        seed = arguments.seed
        budget = protocol["execution"]["science_budget_seconds"]
        if budget != 480 or protocol["execution"]["provider_budget_seconds"] != 600:
            raise ValueError("This wrapper is scoped to the frozen 480/600-second contract")
        required.extend(["runtime_common.py", "train_model.py", "ridge.py", "runner.py", "analyze.py",
                         "dataset/prepare_uci_har.py", "dataset/dataset_manifest.json", "dataset/subject_split.json"])
        gate = protocol["qualification"]
        include(gate["protocol"])
        include_manifest(gate["source_manifest"])
        summary_item = include("prior_qualification/summary.json", external=arguments.qualification_summary)
        summary = json.loads(summary_item["content"])
        required_cases = {"population_float32_cuda", "classifier_float32_cuda"}
        passed_cases = {row["case"] for row in summary["records"] if row["passed"]}
        if (summary.get("passed") is not True or summary.get("complete") is not True
                or not required_cases <= passed_cases
                or summary["model_sha256"] != sha256((root / "model.py").read_bytes())
                or summary["protocol_sha256"] != files[gate["protocol"]]["sha256"]
                or summary["source_manifest_sha256"] != files[gate["source_manifest"]]["sha256"]):
            raise ValueError("Qualification summary does not bind the frozen training sources")
    elif arguments.seed is not None or arguments.qualification_summary is not None:
        raise ValueError("Qualification mode accepts no seed or prior qualification")
    for name in required:
        include(name)
    archive_name = "har_qualification_v1.tar.gz" if seed is None else f"har_seed_{seed}_v1.tar.gz"
    bundle = {"schema": "hcsn.har.standalone-payload.v1", "mode": arguments.mode,
              "seed": seed, "protocol": protocol_name, "files": files,
              "science_budget_seconds": budget, "provider_budget_seconds": 600,
              "archive_name": archive_name, "archive_budget_bytes": ARCHIVE_BUDGET,
              "collection_budget_bytes": 10485760,
              "artifacts": ["har_wrapper_receipt.json", archive_name],
              "dataset_download": arguments.mode == "seed", "automatic_retries": 0,
              "budget_enforcement_scope": (
                  "Seed runner charges prior preparation against the shared 480-second budget, checked at declared boundaries; provider cap 600 seconds"
                  if arguments.mode == "seed" else
                  "480-second preparation guard only; qualification entry has no internal 480-second preemption and is bounded by the provider's 600-second cap"
              )}
    canonical = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    payload_hash = sha256(canonical)
    encoded = base64.b85encode(zlib.compress(canonical, level=9)).decode("ascii")
    bootstrap_path = HERE / "har_bootstrap.py"
    bootstrap = bootstrap_path.read_text()
    source = bootstrap + "\n\nif __name__ == \"__main__\":\n"
    source += f"    raise SystemExit(run_payload({encoded!r}, {payload_hash!r}))\n"
    content = source.encode("utf-8")
    if len(content) > SOURCE_LIMIT:
        raise ValueError(f"Standalone source is {len(content)} bytes, above {SOURCE_LIMIT}")
    ast.parse(source, filename=arguments.output.name)
    unpacked = json.loads(zlib.decompress(base64.b85decode(encoded)))
    if unpacked != bundle:
        raise ValueError("Packaged source round-trip verification failed")
    manifest = {"schema": "hcsn.har.payload-preparation.v1", "mode": arguments.mode, "seed": seed,
                "source_file": arguments.output.name, "source_bytes": len(content),
                "source_sha256": sha256(content), "payload_sha256": payload_hash,
                "bootstrap_sha256": sha256(bootstrap_path.read_bytes()),
                "builder_sha256": sha256(Path(__file__).read_bytes()),
                "files": {name: {key: value[key] for key in ["bytes", "sha256"]}
                          for name, value in files.items()},
                "artifacts": bundle["artifacts"], "artifact_count": len(bundle["artifacts"]),
                "archive_budget_bytes": ARCHIVE_BUDGET, "collection_budget_bytes": 10485760,
                "source_limit_bytes": SOURCE_LIMIT, "standalone_ast_valid": True,
                "all_packaged_sources_ast_valid": True, "payload_round_trip_equal": True,
                "numerical_or_scientific_execution": False,
                "publication_and_explicit_dispatch_freeze_still_required": True}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    if arguments.output.exists() and arguments.output.read_bytes() != content:
        raise FileExistsError("Use a new output identity instead of replacing a different payload")
    arguments.output.write_bytes(content)
    arguments.output.with_suffix(".preparation.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({key: manifest[key] for key in ["mode", "seed", "source_file", "source_bytes",
                                                   "source_sha256", "payload_sha256", "artifacts"]}))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, required=True)
    parser.add_argument("--protocol", required=True, help="Path relative to package root")
    parser.add_argument("--mode", choices=["qualification", "seed"], required=True)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--qualification-summary", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
