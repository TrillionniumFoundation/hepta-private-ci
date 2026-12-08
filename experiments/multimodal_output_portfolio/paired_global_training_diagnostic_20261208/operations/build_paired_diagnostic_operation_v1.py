"""Freeze one original source/request without dispatching or importing Torch.

Each successor requires its complete actual predecessor. Readouts additionally
require the complete eighteen-update gate. Actual execution remains outside
this builder; six independent chains have a conservative maximum of two
provider jobs whose actual original acknowledgements determine admission.
"""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PROTOCOL = "858cd3ef9a903cb9be227c6352f245ffe238066ded0350ac5355309805b68443"
SOURCE = "38fcd59c668c58d621a9d42460949e6c6f687f8ddb29cd42a4d743b4c9e4a9f2"
PLAN = "0331525329bedaf21f038a6b2be8cc0e6490f52e2b5355066cd4f34d528807e9"
ARCHIVE = "45a6dc7f64e7d99eed5d53d8ecb4c8e332fedc7d7f94d154e68e40827b1070e5"
TEMPLATE = "e0ce78fd684c01b44261750ada5f930dbced1728954c09150980b54262ff3175"
COLD = "b0d863bf07dcdef07a34dc36b3f2117bd70e32dd8d0dcbf382d4d39c6d6e588a"
REPOSITORY = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
STUDY_URL = REPOSITORY + "1c018f414ebe11d6f227ef5d06c9a7f72ed73791/experiments/multimodal_output_portfolio/paired_global_training_diagnostic_20261208/bundles/paired_diagnostic_training_v1.tar.gz"
BASE_URL = REPOSITORY + "74f68a1dcb60fead29fe9354e439cfbc4bb63375/experiments/multimodal_output_portfolio/temporal_logmass_20261208/bundles/temporal_logmass_v2_candidate.tar.gz"
QUALIFIED_URL = REPOSITORY + "e515ec71bcfe187962a146d704e3f234e10b622b/experiments/multimodal_output_portfolio/paired_global_qualification_20261208/bundles/paired_global_qualification_v1.tar.gz"
REMOTE = "/home/qian-qi/HeptaRuntimeTasks/ndu-proper-diag-88bf-858cd3ef9a90"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def packet(path):
    body = Path(path).read_bytes()
    require(len(body) <= 262144, "Controller/source packet exceeds its fixed bound")
    return {"data_base64": base64.b64encode(body).decode(), "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest()}


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")


def prepare(args):
    study = Path(args.study_root).resolve()
    require(sha(study / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json") == PROTOCOL
        and sha(study / "source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json") == SOURCE
        and sha(study / "EXECUTION_PLAN.json") == PLAN, "Frozen scientific bundle changed")
    require(sha(ROOT / "paired_diagnostic_kaggle_envelope_v1.py.in") == TEMPLATE
        and sha(ROOT / "paired_diagnostic_cold_input_v1.py") == COLD, "Reviewed original operational sources changed")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(study / "source"))
    import paired_diagnostic_contract_v1 as c
    import paired_diagnostic_admission_v1 as admission
    protocol = c.read_protocol(study / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json", PROTOCOL)
    admission.verify_source(study / "source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json", protocol)
    admission.admit_qualification(study / "inputs/qualification", protocol)
    task = c.task_rows(PROTOCOL)[args.task_index]
    completed = task["step"] - 1 if task["mode"] == "step" else task["step"]
    require(bool(args.parent_root) == bool(args.parent_admission_sha256) == bool(completed)
        and bool(args.cohort_gate) == bool(args.cohort_gate_sha256) == (task["mode"] == "readout"),
        "Original task lacks its complete predecessor or full-cohort input")
    predecessor_packet = None
    if completed:
        parent_root = Path(args.parent_root).resolve()
        parent_task = next(r for r in c.task_rows(PROTOCOL) if (r["mode"], r["ancestor"], r["arm"], r["step"])
            == ("step", task["ancestor"], task["arm"], completed))
        admitted = admission.official_task_admission(parent_root / "ADMITTED_TASK.json", args.parent_admission_sha256,
            protocol, PROTOCOL, parent_task)
        previous, step = admission.verify_task(parent_root / "raw/scientific_result", admitted["scientific_task_sha256"], protocol, PROTOCOL)
        checkpoint = step["after_checkpoint"]
        require(previous["execution_key"] == parent_task["execution_key"]
            and previous["logical_task_id"] == parent_task["logical_task_id"]
            and admitted["checkpoint_file_sha256"] == checkpoint["file_sha256"]
            and sha(parent_root / "raw/scientific_result/UPDATE/COMPLETE_CHECKPOINT.pt.json")
                == admitted["checkpoint_receipt_sha256"], "Official and scientific parent/task/checkpoint pins differ")
        parent = {"kind": "complete_diagnostic_training_checkpoint", "original_task_key": parent_task["execution_key"],
            "original_task_sha256": admitted["scientific_task_sha256"],
            "original_notebook_ref": admitted["provider_binding"]["notebook_ref"], "original_notebook_version": 1,
            "original_router_collect_sha256": admitted["original_router_collect_sha256"],
            "registered_working_artifacts": admitted["registered_working_artifacts"],
            "registered_working_artifacts_sha256": admitted["registered_working_artifacts_sha256"],
            "complete_archive_sha256": admitted["complete_archive_sha256"], "complete_tree_sha256": admitted["complete_tree_sha256"],
            "checkpoint_member": "scientific_result/UPDATE/COMPLETE_CHECKPOINT.pt",
            "checkpoint_file_sha256": checkpoint["file_sha256"], "checkpoint_bytes": checkpoint["bytes"]}
        provider_id = admitted["provider_binding"]["request_id"]
        predecessor_packet = packet(parent_root / "ADMITTED_TASK.json")
    else:
        parent = protocol["initial_transport_anchors"][task["ancestor"]]
        provider_id = parent["original_provider_request_id"]
    cohort = None
    if args.cohort_gate:
        from run_paired_diagnostic_v1 import read_cohort_gate
        read_cohort_gate(args.cohort_gate, args.cohort_gate_sha256, protocol, PROTOCOL)
        cohort = packet(args.cohort_gate)
    config = {**task, "logical_label": f"task-{args.task_index:02d}", "protocol_sha256": PROTOCOL,
        "source_manifest_sha256": SOURCE, "execution_plan_sha256": PLAN,
        "study_archive_url": STUDY_URL, "study_archive_sha256": ARCHIVE, "study_archive_bytes": 56056,
        "base_archive_url": BASE_URL, "qualification_archive_url": QUALIFIED_URL,
        "runner_sha256": protocol["source_files"]["run_paired_diagnostic_v1.py"],
        "public_sources_sha256": sha(study / "inputs/PUBLIC_SOURCES.json"),
        "expected_parent": parent, "kernel_source": parent["original_notebook_ref"] + "/1",
        "parent_provider_request_id": provider_id, "cold_helper": packet(ROOT / "paired_diagnostic_cold_input_v1.py"),
        "controller_predecessor_admission": predecessor_packet, "controller_cohort_gate": cohort}
    text = (ROOT / "paired_diagnostic_kaggle_envelope_v1.py.in").read_text().replace("__FINAL_SEALED_CONFIG__", repr(config))
    ast.parse(text)
    output = Path(args.output).resolve(); output.mkdir(parents=True, exist_ok=False)
    (output / "source.py").write_text(text)
    write_json(output / "CONFIG.json", config)
    source_path = REMOTE + "/" + task["execution_key"] + ".py"
    common = {"host": "rog", "executable": "/home/qian-qi/.local/bin/hepta-compute", "timeout_seconds": 600, "nice": 10}
    plan_args = ["plan", "--provider", "kaggle", "--account", "qiqian", "--accelerator", "cpu", "--timeout", "600",
        "--internet", "--kernel-source", config["kernel_source"], "--request-id", task["execution_key"], "--source", source_path]
    for name in ["PROVIDER_INTENT.json", "ARCHIVE_MANIFEST.json", "PAIRED_RESULT.json", *[f"PAIRED.part{i:02d}" for i in range(26)]]:
        plan_args.extend(["--artifact", name])
    requests = {"ORIGINAL_PLAN_REQUEST.json": {**common, "args": plan_args, "idempotency_key": task["execution_key"] + "-plan"},
        "ORIGINAL_EXECUTE_REQUEST.json": {**common, "args": ["execute", "--request-id", task["execution_key"]],
            "idempotency_key": task["execution_key"] + "-execute"},
        "FIRST_READONLY_COLLECT_REQUEST.json": {**common, "args": ["collect", "--request-id", task["execution_key"]],
            "idempotency_key": task["execution_key"] + "-collect-000"}}
    for name, value in requests.items(): write_json(output / name, value)
    receipt = {"schema": "hepta.paired-diagnostic.original-operation-preparation.v1", "task": task,
        "template_sha256": TEMPLATE, "cold_source_sha256": COLD, "source_sha256": sha(output / "source.py"),
        "source_bytes": (output / "source.py").stat().st_size, "remote_source_path": source_path,
        "original_request_pins": {name: sha(output / name) for name in requests},
        "private_original_kernel_source": config["kernel_source"], "new_provider_calls": 0, "Torch_imports": 0,
        "new_neural_calls": 0, "new_optimizer_updates": 0, "dispatch_authorized_by_this_file": False}
    require("torch" not in sys.modules, "Operational preparation imported Torch")
    write_json(output / "PREPARED.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", required=True); parser.add_argument("--task-index", type=int, choices=range(26), required=True)
    parser.add_argument("--output", required=True)
    for name in ("parent-root", "parent-admission-sha256", "cohort-gate", "cohort-gate-sha256"):
        parser.add_argument("--" + name)
    prepare(parser.parse_args())
