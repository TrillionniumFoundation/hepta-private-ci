"""Seal a transport-only prospective revision after both old failures are retained."""

import ast
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
ORIGINAL = WORKSPACE / "paired_diagnostic_training_v1_bundle"
OUTPUT = HERE / "paired_diagnostic_training_v2_bundle"
ARCHIVE = HERE / "paired_diagnostic_training_v2.tar.gz"
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / "source"))
import paired_diagnostic_contract_v1 as c


def copy_exact(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(source.read_bytes())
    assert destination.read_bytes() == source.read_bytes()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")


def main():
    original_protocol = ORIGINAL / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json"
    assert c.sha(original_protocol) == "858cd3ef9a903cb9be227c6352f245ffe238066ded0350ac5355309805b68443"
    OUTPUT.mkdir(exist_ok=False)
    for path in sorted((ORIGINAL / "inputs").rglob("*")):
        if path.is_file():
            copy_exact(path, OUTPUT / "inputs" / path.relative_to(ORIGINAL / "inputs"))
    for path in sorted((HERE / "source").glob("*.py")):
        ast.parse(path.read_bytes())
        assert b"from __future__" not in path.read_bytes()
        copy_exact(path, OUTPUT / "source" / path.name)
    source_files = {p.name: c.sha(p) for p in sorted((OUTPUT / "source").glob("*.py"))}
    assert len(source_files) == 6
    for name, pin in c.UNCHANGED_NUMERICAL_MODULES.items():
        assert source_files[name] == c.sha(ORIGINAL / "source" / name) == pin
    source_manifest = OUTPUT / "source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json"
    write(source_manifest, {"schema": c.PROFILE + ".source", "files": source_files})

    history = OUTPUT / "inputs/transport_revision"
    copy_exact(original_protocol, history / "ORIGINAL_STUDY_PROTOCOL.json")
    copy_exact(ORIGINAL / "README.md", history / "ORIGINAL_STUDY_README.md")
    previous = WORKSPACE / "cloud_evidence/paired_diagnostic_operations_draft_v1"
    summary_pins = {}
    expected_summary_pins = {"task-00": "c4e48bdc2c4dc7a054d8c62e2b14fab1ae6c6e679e5c33651a1de4dd45dce6e0",
        "task-13": "444a47b5f74b9ba38b06780de1a4457bb88ab05aead81a62530894c2df87704b"}
    for label, expected in expected_summary_pins.items():
        summary_file = previous / label / "ORIGINAL_FAILURE_COMPLETE_SUMMARY.json"
        assert c.sha(summary_file) == expected
        summary = json.loads(summary_file.read_bytes())
        assert summary["full_retention_verified"] is True and summary["sealed_science_attempt_started"] is False
        copy_exact(summary_file, history / label / summary_file.name)
        for row in summary["small_original_files"]:
            path = previous / label / "retained_original_small" / row["path"]
            assert path.stat().st_size == row["bytes"] and c.sha(path) == row["sha256"]
            copy_exact(path, history / label / "retained_original_small" / row["path"])
        summary_pins[label] = expected

    protocol = copy.deepcopy(json.loads(original_protocol.read_bytes()))
    protocol.update(schema=c.PROFILE, source_files=source_files, source_manifest_sha256=c.sha(source_manifest))
    protocol["transport"]["provider_auxiliary_policy"] = c.PROVIDER_AUXILIARY_POLICY
    protocol["transport_revision"] = {
        "reason": "Both old submissions stopped before science because five provider-added auxiliary files were outside the registered working set",
        "previous_protocol_sha256": c.sha(original_protocol),
        "previous_source_manifest_sha256": "38fcd59c668c58d621a9d42460949e6c6f687f8ddb29cd42a4d743b4c9e4a9f2",
        "previous_archive_sha256": "45a6dc7f64e7d99eed5d53d8ecb4c8e332fedc7d7f94d154e68e40827b1070e5",
        "previous_study_complete": False, "previous_attempts_preserved": True,
        "previous_scientific_processes_started": 0, "previous_submitted_task_indices": [0, 13],
        "previous_not_submitted_task_indices": [n for n in range(26) if n not in (0, 13)],
        "original_failure_summary_sha256": summary_pins,
        "four_numerical_module_bytes_unchanged": True,
        "original_objective_data_seeds_optimizer_and_population_unchanged": True,
        "old_results_or_checkpoints_admitted_as_new_tasks": False,
        "new_protocol_and_execution_keys_required": True,
        "legacy_source_filenames_retained_to_preserve_four_numerical_modules": True,
        "previous_failure_archive_bytes": 107148763,
        "previous_complete_raw_regular_files": 322,
        "previous_complete_raw_bytes": 110961444}
    protocol_path = OUTPUT / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json"
    write(protocol_path, protocol)
    protocol_pin = c.sha(protocol_path)
    original_plan = json.loads((ORIGINAL / "EXECUTION_PLAN.json").read_bytes())
    tasks = c.task_rows(protocol_pin)
    mapping = {old["logical_task_id"]: new["logical_task_id"]
        for old, new in zip(original_plan["tasks"], tasks, strict=True)}
    for current, old in zip(tasks, original_plan["tasks"], strict=True):
        current["dependencies"] = [mapping[dependency] for dependency in old["dependencies"]]
        assert {k: v for k, v in current.items() if k not in ("execution_key", "logical_task_id")} == {
            k: ([mapping[dependency] for dependency in v] if k == "dependencies" else v)
            for k, v in old.items() if k not in ("execution_key", "logical_task_id")}
        assert current["execution_key"] != old["execution_key"]
    plan = {**copy.deepcopy(original_plan), "schema": c.PROFILE + ".execution-plan",
        "protocol_sha256": protocol_pin, "tasks": tasks}
    assert set(plan) == set(original_plan)
    write(OUTPUT / "EXECUTION_PLAN.json", plan)
    (OUTPUT / "README.md").write_text(
        "# Proper-pair diagnostic v2: provider auxiliary input correction\n\n"
        "This separate prospective protocol preserves the original objective, seed streams, "
        "six runs, 18 updates, 8 readouts, optimizer, exact ancestors and numerical environment. "
        "The four numerical modules are byte-identical; their legacy filenames remain to preserve imports.\n\n"
        "The original v1 cohort had two submitted tasks and 24 unsubmitted tasks. Both submissions "
        "failed the input-mount gate before the scientific subprocess started; both complete failures "
        "are retained and bound here. It did not complete training or readout and is not relabeled.\n\n"
        "Registered working artifacts still require exact complete byte identity. Only the five "
        "observed provider auxiliary basenames may additionally occur, with a total bound of 2 MiB. "
        "Every observed auxiliary byte is copied, hashed and charged to mounted input, retained raw "
        "and complete export storage. These files establish neither checkpoint nor submitted-source identity.\n\n"
        "The new protocol has its own 26 execution keys. All immediate predecessors and the complete "
        "18-update gate remain mandatory. No old failed result is a new scientific task. "
        "This metadata seal is not a provider dispatch or a scientific result.\n")
    assert c.read_protocol(protocol_path, protocol_pin) == protocol
    gate = subprocess.run([sys.executable, "-B", "-c",
        "import sys,json; from pathlib import Path; p=Path(sys.argv[1]); "
        "sys.path.insert(0,str(p/'source')); import paired_diagnostic_contract_v1 as c; "
        "import paired_diagnostic_admission_v1 as a; "
        "v=c.read_protocol(p/'PAIRED_DIAGNOSTIC_PROTOCOL_V1.json',sys.argv[2]); "
        "a.verify_source(p/'source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json',v); "
        "a.admit_qualification(p/'inputs/qualification',v); "
        "assert 'torch' not in sys.modules; print(json.dumps({'status':'passed','Torch_imports':0},sort_keys=True))",
        str(OUTPUT), protocol_pin], capture_output=True, text=True, check=False)
    (HERE / "BUNDLED_SOURCE_GATE_STDOUT.txt").write_text(gate.stdout)
    (HERE / "BUNDLED_SOURCE_GATE_STDERR.txt").write_text(gate.stderr)
    assert gate.returncode == 0 and json.loads(gate.stdout)["status"] == "passed", gate.stderr

    paths = sorted(p for p in OUTPUT.rglob("*") if p.is_file())
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as stream:
        with tarfile.open(fileobj=stream, mode="w|", format=tarfile.USTAR_FORMAT) as archive:
            for path in paths:
                body = path.read_bytes()
                member = tarfile.TarInfo("paired-diagnostic-v2/" + path.relative_to(OUTPUT).as_posix())
                member.size = len(body); member.mode = 0o644; member.mtime = 0
                archive.addfile(member, io.BytesIO(body))
    with ARCHIVE.open("xb") as stream:
        stream.write(raw.getvalue())
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == len(paths) == 45 and all(m.isfile() for m in members)
        assert len({m.name for m in members}) == len(members)
        for member in members:
            relative = member.name.removeprefix("paired-diagnostic-v2/")
            assert archive.extractfile(member).read() == (OUTPUT / relative).read_bytes()
    assert "torch" not in sys.modules
    result = {"schema": c.PROFILE + ".transport-revision-seal", "status": "sealed_not_executed",
        "source_manifest_sha256": c.sha(source_manifest), "protocol_sha256": protocol_pin,
        "execution_plan_sha256": c.sha(OUTPUT / "EXECUTION_PLAN.json"),
        "archive_sha256": c.sha(ARCHIVE), "archive_bytes": ARCHIVE.stat().st_size, "archive_regular_members": len(paths),
        "archive_root": "paired-diagnostic-v2", "original_failure_summary_sha256": summary_pins,
        "original_inputs_and_failure_bytes_verified": True, "four_numerical_module_bytes_unchanged": True,
        "all_26_task_scientific_population_fields_unchanged": True,
        "actual_read_protocol_source_and_qualification_gates_passed": True,
        "source_files": source_files, "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0,
        "Torch_imports": 0, "dispatch_authorized_by_seal": False,
        "files": {p.relative_to(OUTPUT).as_posix(): {"bytes": p.stat().st_size, "sha256": c.sha(p)} for p in paths}}
    write(HERE / "FINAL_REVISION_STATIC_ADMISSION.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("files", "source_files")}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
