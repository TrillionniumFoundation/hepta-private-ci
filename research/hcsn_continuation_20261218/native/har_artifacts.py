"""Verify and unpack retained HAR artifacts without importing scientific code."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def unpack(artifacts, preparation_path, destination):
    preparation = json.loads(preparation_path.read_text())
    receipt_path = artifacts / "har_wrapper_receipt.json"
    receipt = json.loads(receipt_path.read_text())
    if (receipt["payload_sha256"] != preparation["payload_sha256"]
            or receipt["source_files"] != preparation["files"]
            or receipt["mode"] != preparation["mode"] or receipt["seed"] != preparation["seed"]):
        raise ValueError("Returned wrapper identity differs from frozen packaging")
    if receipt["artifacts"] != preparation["artifacts"]:
        raise ValueError("Returned artifact names differ from the frozen payload")
    name = receipt["archive"]["file"]
    if name not in preparation["artifacts"] or "/" in name or "\\" in name:
        raise ValueError("Unexpected top-level archive identity")
    archive_path = artifacts / name
    archive_bytes = archive_path.read_bytes()
    if (len(archive_bytes) != receipt["archive"]["bytes"]
            or sha256(archive_bytes) != receipt["archive"]["sha256"]):
        raise ValueError("Returned archive bytes differ from the wrapper receipt")
    if len(archive_bytes) > preparation["archive_budget_bytes"]:
        raise ValueError("The actual archive exceeded its frozen budget; raw bytes remain retained")
    content = {}
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) > 128 or sum(member.size for member in members) > 64 * 1048576:
            raise ValueError("Archive exceeded the qualified output structure bound")
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.isfile() or member.name in content or path.is_absolute()
                    or "\\" in member.name
                    or any(part in ("", ".", "..") for part in member.name.split("/"))):
                raise ValueError("Archive contains a duplicate, nonregular, or invalid member")
            with archive.extractfile(member) as stream:
                data = stream.read()
            if len(data) != member.size:
                raise ValueError("Archive member byte count is inconsistent")
            content[member.name] = data
    manifest = json.loads(content["artifact_manifest.json"])
    if manifest["source_files"] != preparation["files"]:
        raise ValueError("Archive source manifest differs from frozen packaging")
    if manifest["files"] != receipt["archive"]["files"]:
        raise ValueError("Archive member manifest differs from the wrapper receipt")
    expected = {row["path"] for row in manifest["files"]}
    if len(expected) != len(manifest["files"]) or set(content) != expected | {"artifact_manifest.json"}:
        raise ValueError("Archive member set differs from the retained manifest")
    for row in manifest["files"]:
        data = content[row["path"]]
        if len(data) != row["bytes"] or sha256(data) != row["sha256"]:
            raise ValueError("Scientific output member identity mismatch: " + row["path"])
    if destination.exists():
        raise FileExistsError("Use a new output directory; raw results are never overwritten")
    destination.mkdir(parents=True)
    for member, data in content.items():
        path = destination.joinpath(*PurePosixPath(member).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    observation = receipt.get("outer_file_observation", {})
    return {
        "schema": "hcsn.har.collected-archive-integrity.v1", "integrity_passed": True,
        "payload_sha256": preparation["payload_sha256"],
        "frozen_source_sha256": preparation["source_sha256"],
        "wrapper_receipt_sha256": sha256(receipt_path.read_bytes()),
        "archive_sha256": sha256(archive_bytes), "archive_bytes": len(archive_bytes),
        "members_verified": manifest["files"],
        "source_identity_after": receipt["source_identity_after"],
        "wrapper_status": receipt["status"], "mode": receipt["mode"], "seed": receipt["seed"],
        "outer_file_observation_status": observation.get("status"),
        "outer_observed_hash_matches_frozen_source": (
            observation.get("sha256") == preparation["source_sha256"]
            if observation.get("status") == "observed-regular-file" else None
        ),
        "numerical_validation": "Separate independent numerical review is required",
        "scientific_execution_repeated": False,
        "verifier_sha256": sha256(Path(__file__).read_bytes()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--preparation", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    arguments = parser.parse_args()
    report = unpack(arguments.artifacts, arguments.preparation, arguments.destination)
    arguments.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
