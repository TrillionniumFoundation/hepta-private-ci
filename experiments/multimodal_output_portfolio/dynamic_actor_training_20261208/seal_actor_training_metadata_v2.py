"""Metadata-only scientific seal after root/independent draft approval; no dispatch."""
import copy
import gzip
import io
import json
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
DRAFT = HERE / "actor_training_draft_v2_bundle"
FINAL = HERE / "actor_training_v1_bundle"
sys.dont_write_bytecode = True
sys.path.insert(0, str(DRAFT / "source"))
import actor_training_admission_v1 as a
import actor_training_contract_v1 as c

DRAFT_RECEIPT = "03fdab8c53d9945b76ba2a01211e28e54d7d452a7f5baea4829f92dcc06c9c08"
DRAFT_PROTOCOL = "2637d428fd4cb1e959433a1c0929eea03f0606cd5206745dadad3afab50758d5"
DRAFT_SOURCE = "d8ed3edb2b9d42a9b2e4528fe1daa036559758d3c903f58964c3899ab7406361"


def main():
    receipt = a.read_pinned(HERE / "DRAFT_BUNDLE_V2_STATIC_ADMISSION.json", DRAFT_RECEIPT)
    old = a.read_pinned(DRAFT / "ACTOR_TRAINING_PROTOCOL_V1.json", DRAFT_PROTOCOL)
    c.require(old["status"] == "draft_not_sealed_not_executable" and old["source_manifest_sha256"] == DRAFT_SOURCE
              and a.inventory(DRAFT) == receipt["files"]
              and c.sha(HERE / "actor_training_draft_v2.tar.gz") == receipt["archive_sha256"],
              "The independently reviewed draft changed before sealing")
    a.verify_source(DRAFT / "source/ACTOR_TRAINING_SOURCE_MANIFEST_V1.json", old); a.verify_inputs(DRAFT / "inputs", old)
    FINAL.mkdir(exist_ok=False)
    metadata = {"ACTOR_TRAINING_PROTOCOL_V1.json", "EXECUTION_PLAN.json", "README.md"}
    for row in receipt["files"]:
        if row["path"] in metadata:
            continue
        target = FINAL / row["path"]; target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write((DRAFT / row["path"]).read_bytes())
        c.require(c.sha(target) == row["sha256"], "A scientific source or original input changed during copy")
    protocol = copy.deepcopy(old); protocol["status"] = "sealed_before_scientific_execution"
    c.write_json(FINAL / "ACTOR_TRAINING_PROTOCOL_V1.json", protocol)
    protocol_sha = c.sha(FINAL / "ACTOR_TRAINING_PROTOCOL_V1.json")
    plan = {"schema": c.PROFILE + ".execution-plan", "protocol_sha256": protocol_sha,
            "source_manifest_sha256": DRAFT_SOURCE, "tasks": c.task_rows(protocol_sha)}
    c.write_json(FINAL / "EXECUTION_PLAN.json", plan)
    (FINAL / "README.md").write_text("# Actor SGD 16 + 6 scientific profile\n\nScientific source, inputs and population are sealed. Two ancestors, two gradient arms, four SGD updates per chain; two independent H3/N8 estimates per update. Six fixed eight-pair validation readouts open only after all sixteen original updates are admitted. Provider execution additionally requires the independently reviewed original operational plan and root GO. No model or provider executed during this seal.\n")
    a.read_protocol(FINAL / "ACTOR_TRAINING_PROTOCOL_V1.json", protocol_sha)
    a.verify_source(FINAL / "source/ACTOR_TRAINING_SOURCE_MANIFEST_V1.json", protocol); a.verify_inputs(FINAL / "inputs", protocol)
    rows = a.inventory(FINAL)
    before = {row["path"]: row for row in receipt["files"]}
    c.require(len(rows) == len(before) == 29 and {row["path"] for row in rows} == set(before), "Scientific seal added or removed a member")
    changed = [row["path"] for row in rows if row != before[row["path"]]]
    c.require(set(changed) == metadata, "Scientific seal changed more than the three approved metadata members")
    archive = HERE / "actor_training_v1.tar.gz"
    with archive.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped, tarfile.open(fileobj=zipped, mode="w") as tar:
        for row in rows:
            data = (FINAL / row["path"]).read_bytes()
            info = tarfile.TarInfo("actor-training-v1/" + row["path"]); info.size = len(data); info.mode = 0o644; info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers(); c.require(len(members) == 29 and all(member.isfile() for member in members), "Sealed archive differs")
        for member, row in zip(members, rows, strict=True):
            c.require(member.name == "actor-training-v1/" + row["path"]
                      and tar.extractfile(member).read() == (FINAL / row["path"]).read_bytes(), "Sealed archive member bytes differ")
    c.require("torch" not in sys.modules, "Metadata seal imported Torch")
    result = {"schema": c.PROFILE + ".final-scientific-seal", "status": "sealed_not_dispatched",
        "source_manifest_sha256": DRAFT_SOURCE, "protocol_sha256": protocol_sha,
        "execution_plan_sha256": c.sha(FINAL / "EXECUTION_PLAN.json"), "archive_sha256": c.sha(archive),
        "archive_bytes": archive.stat().st_size, "archive_regular_members": 29, "scientific_source_count": 14,
        "fixed_input_count": 11, "changed_draft_members": changed,
        "draft_receipt_sha256": DRAFT_RECEIPT, "draft_protocol_sha256": DRAFT_PROTOCOL,
        "original_logical_tasks": 22, "optimizer_updates_planned": 16, "readouts_planned": 6,
        "Torch_imports": 0, "data_constructor_calls": 0, "native_calls": 0, "optimizer_updates": 0, "provider_calls": 0,
        "read_protocol_verify_source_verify_inputs_and_full_tar_bytes_passed": True, "files": rows}
    c.write_json(HERE / "ACTOR_TRAINING_FINAL_SCIENCE_SEAL.json", result)
    print(json.dumps({key: value for key, value in result.items() if key != "files"}, sort_keys=True))


if __name__ == "__main__":
    main()
