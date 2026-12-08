"""Authorized final metadata seal; never executes scientific/provider work."""

import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile


HERE = Path(__file__).resolve().parent
DRAFT = HERE / "dynamic_actor_qualification_draft_v1_bundle"
FINAL = HERE / "dynamic_actor_qualification_v1_bundle"
ARCHIVE = HERE / "dynamic_actor_qualification_v1.tar.gz"
DRAFT_PROTOCOL = "09be0a62cadf1c533978c9de59f80b2e73afd3a1e1720188486a23d31cd35091"
SOURCE = "90319d0a0ab6e9fe45d895832a2ec359cc4a6cd252bb234e7483d24338e92381"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    assert sha(DRAFT / "DYNAMIC_ACTOR_PROTOCOL_V1.json") == DRAFT_PROTOCOL
    assert sha(DRAFT / "source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json") == SOURCE
    shutil.copytree(DRAFT, FINAL)
    path = FINAL / "DYNAMIC_ACTOR_PROTOCOL_V1.json"
    original = json.loads(path.read_bytes())
    assert original["status"] == "draft_not_authorized_for_scientific_execution"
    protocol = dict(original); protocol["status"] = "sealed_before_scientific_execution"
    write(path, protocol); protocol_pin = sha(path)
    spec = importlib.util.spec_from_file_location("sealed_contract", FINAL / "source/dynamic_actor_qualification_contract_v1.py")
    c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
    write(FINAL / "EXECUTION_PLAN.json", {"schema": c.PROFILE + ".execution-plan",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": SOURCE, "tasks": c.task_rows(protocol_pin)})
    readme = (FINAL / "README.md").read_text()
    readme = readme.replace("unexecuted draft", "sealed, not yet scientifically executed")
    readme = readme.replace("The draft read_protocol gate must refuse execution.",
        "The final protocol and four original execution keys are fixed; provider execution still requires a separate root GO.")
    (FINAL / "README.md").write_text(readme)
    actual = c.read_protocol(path, protocol_pin)
    c.verify_source(FINAL / "source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json", actual)
    c.verify_inputs(FINAL / "inputs", actual)
    before, after = c.inventory(DRAFT), c.inventory(FINAL)
    assert set(before) == set(after)
    changed = [name for name in before if before[name] != after[name]]
    assert changed == ["DYNAMIC_ACTOR_PROTOCOL_V1.json", "EXECUTION_PLAN.json", "README.md"]
    assert {k: v for k, v in original.items() if k != "status"} == {k: v for k, v in protocol.items() if k != "status"}
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as zipped:
        with tarfile.open(fileobj=zipped, mode="w|", format=tarfile.USTAR_FORMAT) as tar:
            for name in after:
                data = (FINAL / name).read_bytes()
                member = tarfile.TarInfo("dynamic-actor-qualification-v1/" + name)
                member.size = len(data); member.mode = 0o644; member.mtime = 0
                tar.addfile(member, io.BytesIO(data))
    with ARCHIVE.open("xb") as stream:
        stream.write(raw.getvalue())
    with tarfile.open(ARCHIVE, "r:gz") as tar:
        members = tar.getmembers()
        assert len(members) == len(after) == 20
        names = []
        for member in members:
            assert member.isfile()
            name = member.name.removeprefix("dynamic-actor-qualification-v1/")
            names.append(name)
            assert tar.extractfile(member).read() == (FINAL / name).read_bytes()
        assert set(names) == set(after)
    assert "torch" not in sys.modules
    receipt = {"schema": c.PROFILE + ".final-metadata-seal", "status": "sealed_not_scientifically_executed",
        "source_manifest_sha256": SOURCE, "protocol_sha256": protocol_pin,
        "execution_plan_sha256": sha(FINAL / "EXECUTION_PLAN.json"), "archive_sha256": sha(ARCHIVE),
        "archive_bytes": ARCHIVE.stat().st_size, "archive_regular_members": 20, "files": after,
        "changed_members_from_preserved_draft": changed, "protocol_changed_fields": ["status"],
        "all_nine_scientific_sources_byte_identical": True, "all_original_inputs_byte_identical": True,
        "read_protocol_verify_source_verify_inputs_actual_passed": True,
        "declared_distinct_owned_seeds": len(c.all_stream_seeds()), "original_execution_plan": c.task_rows(protocol_pin),
        "Torch_imports": 0, "neural_calls": 0, "optimizer_updates": 0, "random_draws": 0, "provider_calls": 0,
        "provider_dispatch_authorized_by_this_seal": False}
    write(HERE / "FINAL_STATIC_ADMISSION.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k not in ("files", "original_execution_plan")}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
