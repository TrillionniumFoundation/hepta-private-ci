"""Build the new review/sealed bundle from preserved draft and actual qualification receipts.

Pure stdlib only. No provider call, Torch import, mount, generation or optimizer.
The original DRAFT bundle is read-only and every output path must be new.
"""

import argparse
import ast
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile

import paired_diagnostic_contract_v1 as c
from paired_diagnostic_admission_v1 import admit_qualification, artifact_index


ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
DRAFT = WORKSPACE / "paired_diagnostic_training_draft_v1_bundle"
DRAFT_PROTOCOL = "4d300561f99731b7104244e2d0949fd3b31cb55be74abb27027284ea44135d36"
ANCHORS = WORKSPACE / "cloud_evidence/paired_qualification_initial_anchors/INITIAL_PRIVATE_ANCHORS.json"
ANCHORS_PIN = "951c502c3b8feb26b39b30596558b5a68157e9561907a3b5e7f944961a56cf8a"
GATES = WORKSPACE / "cloud_evidence/paired_kaggle_operations_v1/final_collection_original"
GATE_PINS = {
    "qualified_sha256": "dd1163b1081d53585dbd94505109ddad2a4e771c674019ce5043beddc86a868f",
    "official_all_attempts_sha256": "4e38cd601758b706633f44a570c7e61ae1b55842051d4dad7ba02e9b702e05b5",
    "scientific_five_part_sha256": "dd0ba399f268f8b6e41f8308b5be6bd2a0ae443e168402338d9bbca99bc2348f",
}


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    c.write_json(path, value)


def verify_anchors():
    data = c.read_pinned(ANCHORS, ANCHORS_PIN)
    c.require(data["qualification_admission"] == GATE_PINS and data["no_actual_versioned_input_mount_claimed"]
              and data["new_neural_calls"] == data["new_optimizer_updates"] == data["new_provider_calls"] == 0
              and set(data["anchors"]) == set(c.ANCESTORS), "Initial anchor population or evidence boundary changed")
    official = c.read_pinned(GATES / "OFFICIAL_ATTEMPTED_LEDGER.json", GATE_PINS["official_all_attempts_sha256"])
    for ancestor, anchor in data["anchors"].items():
        row = next(r for r in official["tasks"] if r["execution_key"] == anchor["original_task_key"])
        c.require(anchor["ancestor"] == ancestor and anchor["original_notebook_version"] == 1
            and anchor["kind"] == "initial_qualification_model_anchor_not_an_Adam_checkpoint"
            and anchor["artifact_scope"] == c.MOUNT_ARTIFACT_SCOPE
            and anchor["intended_version_evidence"] == c.MOUNT_VERSION_EVIDENCE
            and anchor["actual_successor_mount_observed"] is False and anchor["provider_reported_mount_version"] is None
            and row["binding"]["notebook_ref"] == anchor["original_notebook_ref"]
            and row["binding"]["notebook_version"] == anchor["original_notebook_version"]
            and row["binding"]["kernel_id"] == anchor["original_kernel_id"]
            and row["archive_sha256"] == anchor["complete_archive_sha256"]
            and row["complete_tree_sha256"] == anchor["complete_tree_sha256"]
            and row["verified"]["sha256"] == anchor["predecessor_full_retention_verified_sha256"],
            "Anchor differs from its actual admitted original qualification task")
        original = c.read_pinned(anchor["original_router_collect_path"], anchor["original_router_collect_sha256"])
        outputs = original["result"]["outputs"]; artifact_root = PurePosixPath(outputs["directory"]) / "artifacts"
        rows = sorted([{"path": str(PurePosixPath(r["path"]).relative_to(artifact_root)),
                        "bytes": r["bytes"], "sha256": r["sha256"]} for r in outputs["files"]
                       if PurePosixPath(r["path"]).is_relative_to(artifact_root)], key=lambda r: r["path"])
        c.require(rows == anchor["registered_working_artifacts"] and len(rows) == 30
            and artifact_index(rows) == anchor["registered_working_artifacts_sha256"]
            and sum(r["bytes"] for r in rows) == anchor["registered_working_artifacts_bytes"],
            "Initial mount anchor must name every actual original working artifact")
        part = row["part"]
        result = c.read_pinned(ANCHORS.parent / f"part-{part}_D_RESULT.json", anchor["D_result_sha256"])
        model = result["files"]["MODEL_BEFORE.pt"]
        c.require(result["status"] == "complete" and result["optimizer_updates"] == 0
            and result["condition"]["model_execution_sha256"] == anchor["model_execution_sha256"]
            and model == {"sha256": anchor["checkpoint_file_sha256"], "bytes": anchor["checkpoint_bytes"]},
            "Initial qualified model packet/execution identity differs")
    return data["anchors"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True); parser.add_argument("--archive", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--status", choices=("review", "sealed"), default="review")
    args = parser.parse_args()
    output, archive_path, report = map(lambda p: Path(p).resolve(), (args.output, args.archive, args.report))
    c.require(not output.exists() and not archive_path.exists() and not report.exists(), "Every build output must be new")
    original = c.read_pinned(DRAFT / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json", DRAFT_PROTOCOL)
    protocol = json.loads(json.dumps(original)); anchors = verify_anchors()
    protocol["qualification_admission"] = GATE_PINS
    admit_qualification(GATES, protocol)
    output.mkdir(); (output / "source").mkdir(); (output / "inputs").mkdir()
    pins = {}
    for name, old_pin in original["source_files"].items():
        data = (ROOT / name).read_bytes(); ast.parse(data)
        c.require(len(data.splitlines()) < 500, "Diagnostic source module exceeds the review limit")
        pin = hashlib.sha256(data).hexdigest()
        if name not in ("paired_diagnostic_contract_v1.py", "paired_diagnostic_admission_v1.py"):
            c.require(pin == old_pin, "Scope repair changed a mathematical/optimizer/readout/outer module")
        (output / "source" / name).write_bytes(data); pins[name] = pin
    manifest = output / "source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json"
    put(manifest, {"schema": c.PROFILE + ".source", "files": pins})
    for name in ("CHECKPOINTS.json", "PUBLIC_SOURCES.json", "KAGGLE_ENVIRONMENT_PROBE.json"):
        shutil.copyfile(DRAFT / "inputs" / name, output / "inputs" / name)
    shutil.copyfile(ANCHORS, output / "inputs/INITIAL_PRIVATE_ANCHORS.json")
    for name in ("QUALIFIED.json", "OFFICIAL_ATTEMPTED_LEDGER.json", "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json"):
        destination = output / "inputs/qualification" / name
        destination.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(GATES / name, destination)
    protocol.update({"status": "sealed_before_scientific_execution" if args.status == "sealed" else "draft_not_executable",
        "source_manifest_sha256": c.sha(manifest), "source_files": pins,
        "initial_transport_anchors": anchors, "initial_transport_anchors_receipt_sha256": ANCHORS_PIN})
    del protocol["prerequisites_pending"]
    protocol["execution_admission_requirements"] = ["reviewed_original_operational_producer_and_complete_retainer",
        "each_original_task_zero_neural_cold_input_admission_before_its_first_model_construction",
        "all_original_provider_scientific_resource_and_retention_gates_before_successor_or_readout"]
    protocol["transport"].update({"mounted_artifact_scope": c.MOUNT_ARTIFACT_SCOPE,
        "mount_version_evidence": c.MOUNT_VERSION_EVIDENCE, "provider_reported_mounted_version_claimed": False,
        "provider_stdout_and_router_sidecars_preserved_at_predecessor_not_required_in_mount": True,
        "post_collection_ADMITTED_TASK_and_COHORT_READY_transport":
            "complete_original_bytes_and_SHA256_embedded_in_next_original_source_CONFIG_not_from_mount",
        "checkpoint_STEP_TASK_and_checkpoint_sidecar_transport": "extract_only_from_original_version_mounted_complete_archive",
        "unknown_files_in_selected_source_mount_block_admission": True,
        "unknown_mount_files_are_inventoried_and_charged_before_failure": True,
        "registered_artifact_sets_come_from_complete_original_provider_collect_receipts": True})
    protocol_path = output / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json"; put(protocol_path, protocol)
    pin = c.sha(protocol_path); tasks = c.task_rows(pin)
    updates = [r["logical_task_id"] for r in tasks if r["mode"] == "step"]
    for task in tasks:
        task["dependencies"] = updates if task["mode"] == "readout" else ([] if task["step"] == 1 else [next(
            r["logical_task_id"] for r in tasks if (r["mode"], r["ancestor"], r["arm"], r["step"])
            == ("step", task["ancestor"], task["arm"], task["step"] - 1))])
    plan = c.read_pinned(DRAFT / "EXECUTION_PLAN.json", "414c2ac8d2652fe7ab82cf54c8988e606e4e5186588bf0efd2d828bdaadcd337")
    plan.update({"status": protocol["status"], "protocol_sha256": pin, "tasks": tasks})
    put(output / "EXECUTION_PLAN.json", plan)
    shutil.copyfile(ROOT / "DRAFT_DESIGN.zh-CN.md", output / "README.md")
    members = {}
    with archive_path.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    data = path.read_bytes(); relative = path.relative_to(output).as_posix()
                    member = tarfile.TarInfo("paired-diagnostic-v1/" + relative)
                    member.size = len(data); member.mode = 0o644; member.mtime = 0
                    archive.addfile(member, io.BytesIO(data))
                    members[relative] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    with tarfile.open(archive_path) as archive:
        c.require(len(archive.getmembers()) == len(members) == 17, "Unexpected archive member population")
        for member in archive.getmembers():
            relative = str(PurePosixPath(member.name).relative_to("paired-diagnostic-v1"))
            c.require(member.isfile() and archive.extractfile(member).read() == (output / relative).read_bytes(),
                      "Archive differs from the complete immutable source/evidence tree")
    check = """import sys,json;from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/'source'))
import paired_diagnostic_contract_v1 as c
from paired_diagnostic_admission_v1 import verify_source,admit_qualification
r=Path(sys.argv[1]);pin=c.sha(r/'PAIRED_DIAGNOSTIC_PROTOCOL_V1.json');p=json.loads((r/'PAIRED_DIAGNOSTIC_PROTOCOL_V1.json').read_bytes())
verify_source(r/'source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json',p);admit_qualification(r/'inputs/qualification',p)
if sys.argv[2]=='sealed': c.read_protocol(r/'PAIRED_DIAGNOSTIC_PROTOCOL_V1.json',pin)
else:
 try: c.read_protocol(r/'PAIRED_DIAGNOSTIC_PROTOCOL_V1.json',pin)
 except ValueError as e: assert str(e)=='The diagnostic draft cannot execute or collect science'
 else: raise AssertionError('draft admitted')
assert 'torch' not in sys.modules
print('source/actual-qualification/protocol stdlib admission passed')
"""
    result = subprocess.run([sys.executable, "-B", "-c", check, str(output), args.status], text=True, capture_output=True, check=True)
    c.require("torch" not in sys.modules, "A pure-file build imported Torch")
    put(report, {"status": protocol["status"], "source_manifest_sha256": c.sha(manifest), "protocol_sha256": pin,
        "execution_plan_sha256": c.sha(output / "EXECUTION_PLAN.json"), "archive_sha256": c.sha(archive_path),
        "archive_bytes": archive_path.stat().st_size, "members": members, "stdlib_admission_stdout": result.stdout,
        "original_draft_protocol_sha256": DRAFT_PROTOCOL, "actual_initial_anchor_receipt_sha256": ANCHORS_PIN,
        "qualification_admission": GATE_PINS, "actual_mount_performed": False,
        "Torch_imports": 0, "neural_calls": 0, "optimizer_updates": 0, "provider_calls": 0})
    print(json.dumps({k: v for k, v in json.loads(report.read_bytes()).items() if k != "members"}, sort_keys=True))


if __name__ == "__main__":
    main()
