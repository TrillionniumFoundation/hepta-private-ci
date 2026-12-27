"""Join collected provider records to frozen capsules and original raw archives."""

import argparse
import ast
import base64
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import subprocess
import zipfile
import zlib


ROOT = Path(__file__).resolve().parents[3]
RESEARCH = ROOT / "research/hcsn_boundary_only_20261219"
GENERATOR = RESEARCH / "qvi_unknown_state_v1/cloud/prepare_capsules.py"
GENERATOR_SHA256 = "20bfeb8a5c767d0cbb67dc5e10c3329f69edda790df282e46b56891c03fbc9f6"
FREEZE_COMMIT = "d20a502a01a18cb7c8b9f10096d9db206c5aa7a9"


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def admit(directory, output):
    identity = json.loads((directory / "CASE_IDENTITY.json").read_text())
    provider = json.loads((directory / "COLLECTION_RECEIPT.json").read_text())
    require(identity["mode"] in ("development", "qualification") and identity["freeze_commit"] == FREEZE_COMMIT, "Unfrozen case identity")
    manifest_path = "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/cloud/capsules_8ed2a476e0b3_" + identity["mode"] + "_r2/manifest.json"
    frozen_manifest = json.loads(subprocess.check_output(["git", "show", FREEZE_COMMIT + ":" + manifest_path], cwd=ROOT))
    selected = [entry for entry in frozen_manifest["cases"] if (entry["seed"], entry["level"]) == (identity["seed"], identity["level"])]
    require(len(selected) == 1 and all(identity[key] == value for key, value in selected[0].items()), "Case differs from the pre-execution published manifest")
    capsule = (ROOT / identity["local_source"]).read_bytes()
    require(len(capsule) == identity["bytes"] and digest(capsule) == identity["sha256"], "Capsule identity differs")
    require(provider["request_id"] == identity["request_id"] and provider["source_sha256"] == identity["sha256"], "Provider/source join differs")
    require(provider["provider"] == "colab" and provider["submit_attempts"] == 1, "Unexpected provider or repeated submit")
    require(provider["cloud_execution_stopped"] is True and provider["release"]["phase"] == "released", "Original execution is not reconciled and released")
    require(not provider["outputs"]["missing_expected_artifacts"], "Declared provider artifacts are missing")
    constants = {}
    for statement in ast.parse(capsule).body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
            if statement.targets[0].id in ("PAYLOAD_BASE64", "WORKER_SOURCE"):
                constants[statement.targets[0].id] = ast.literal_eval(statement.value)
    raw_payload = zlib.decompress(base64.b64decode(constants["PAYLOAD_BASE64"], validate=True))
    require(digest(raw_payload) == identity["payload_sha256"], "Capsule payload differs")
    payload = json.loads(raw_payload)
    require(digest(constants["WORKER_SOURCE"].encode()) == frozen_manifest["worker_source_sha256"], "Worker differs from the pre-execution publication")
    require(digest(GENERATOR.read_bytes()) == GENERATOR_SHA256, "Frozen admission dependency changed")
    specification = importlib.util.spec_from_file_location("_frozen_cloud_generator", GENERATOR)
    generator = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(generator)
    sources, protocol = generator.verify_payload(payload)
    require(payload["source_commit"] == identity["source_commit"] == "8ed2a476e0b334a78713bdf7a38d16776d40b95e", "Science commit differs")
    for name in ("seed", "level", "noise_std"):
        require(payload["case"][name] == identity[name], "Case differs: " + name)
    require(payload["mode"] == identity["mode"], "Case mode differs")
    for item in provider["outputs"]["files"]:
        require(PurePosixPath(item["name"]).name == item["name"], "Unsafe provider artifact name")
        raw = (directory / item["name"]).read_bytes()
        require(len(raw) == item["bytes"] and digest(raw) == item["sha256"], "Provider artifact bytes differ")
    for channel in ("stdout", "stderr"):
        record = provider["outputs"]["logs"][channel]
        raw = (directory / ("provider_" + channel + ".log")).read_bytes()
        require(record["complete"] is True and len(raw) == record["bytes"] and digest(raw) == record["sha256"], "Provider log differs")
    archive_name = next(name for name in identity["declared_artifacts"] if name.endswith(".zip"))
    receipt_name = next(name for name in identity["declared_artifacts"] if name.endswith(".json"))
    receipt = json.loads((directory / receipt_name).read_text())
    require(receipt["source_commit"] == payload["source_commit"] and receipt["payload_sha256"] == digest(raw_payload), "External receipt/payload join differs")
    require(receipt["generator_sha256"] == GENERATOR_SHA256 and receipt["worker_source_sha256"] == digest(constants["WORKER_SOURCE"].encode()), "Worker/generator identity differs")
    members = {}
    with zipfile.ZipFile(directory / archive_name) as archive:
        information = archive.infolist()
        require(len({entry.filename for entry in information}) == len(information), "Duplicate ZIP members")
        require(sum(entry.file_size for entry in information) <= 128 * 1024 ** 2, "Archive exceeds declared admission bound")
        require(archive.testzip() is None, "ZIP CRC failure")
        for entry in information:
            name = PurePosixPath(entry.filename)
            require(not name.is_absolute() and ".." not in name.parts and str(name) == entry.filename and not entry.is_dir(), "Unsafe ZIP member")
            require((entry.external_attr >> 16) & 0o170000 != 0o120000, "ZIP symlink rejected")
            members[entry.filename] = archive.read(entry)
    inventory = json.loads(members["FILES.json"])
    require({entry["path"] for entry in inventory["files"]} == set(members) - {"FILES.json"}, "Archive inventory is incomplete")
    for entry in inventory["files"]:
        raw = members[entry["path"]]
        require(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "Archive member identity differs")
    require(json.loads(members["source_manifest.json"]) == payload["source_manifest"], "Scientific manifest differs")
    require(json.loads(members["git_object_proof.json"]) == payload["git_proof"], "Git provenance differs")
    require(members["worker_source.py"] == constants["WORKER_SOURCE"].encode(), "Executed worker bytes differ")
    for name, raw in sources.items():
        require(members["source_snapshot/" + name] == raw, "Archived scientific source differs")
    worker = json.loads(members["worker_receipt.json"]) if "worker_receipt.json" in members else {}
    if worker:
        require(worker.get("source_commit") == payload["source_commit"] and worker.get("case") == payload["case"], "Worker source/case differs")
    complete = receipt.get("worker_exit_code") == 0 and not receipt.get("timed_out") and worker.get("run_case_returned") is True
    if complete:
        require(worker.get("source_guard_validated") is True and worker.get("sources_unchanged_after_case") is True, "Complete run lacks source admission")
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in members.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw)
    admission = {"schema": "hcsn.main-cloud-admission.v1", "case_id": identity["case_id"],
                 "source_and_provider_join": "passed", "source_commit": payload["source_commit"],
                 "request_id": identity["request_id"], "provider": provider["provider"],
                 "archive_sha256": digest((directory / archive_name).read_bytes()),
                 "archive_bytes": (directory / archive_name).stat().st_size, "files": len(members),
                 "case_returned": complete, "worker_seconds": worker.get("run_case_elapsed_seconds"),
                 "protocol_schema": protocol["schema"], "scientific_gate_used_for_admission": False,
                 "cost_scope": "Provider lifecycle and worker wall times are separate; arithmetic and endpoint review follows."}
    with (output / "MAIN_ADMISSION.json").open("x") as stream:
        json.dump(admission, stream, indent=2)
        stream.write("\n")
    return admission


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-directories", type=Path, nargs="+", required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    arguments = parser.parse_args()
    for directory in arguments.case_directories:
        identity = json.loads((directory / "CASE_IDENTITY.json").read_text())
        print(json.dumps(admit(directory, arguments.output_root / identity["case_id"])), flush=True)


if __name__ == "__main__":
    main()
