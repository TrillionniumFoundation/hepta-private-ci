"""Prepare the frozen phase-ablation input bundle and plan arguments.

This creates files only. It never calls HeptaRuntime or runs the Rust program.
The private transport declaration does not change the public dataset's origin.
"""

import argparse
import json
from pathlib import Path
import re

from run_private import MAX_FILE, MAX_INPUT, PREDICTION_BYTES, ROWS, TRACE_ROW_BYTES
from run_private import create, digest, read_regular, static_elf


DATA_SHA256 = "8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015"
DATA_BYTES = 234366
PROFILE = "private-ml-cpu600-as16g-art96m-v1"


def prepare(args):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", args.request_id):
        raise ValueError("request identity must be an explicit stable task key")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", args.account):
        raise ValueError("account must be an explicit configured account name")
    for value in (args.model_sha256, args.build_receipt_sha256, args.provenance_sha256):
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("each external pin must be a lowercase SHA256")
    build_raw = read_regular(Path(args.build_receipt))
    if digest(build_raw) != args.build_receipt_sha256:
        raise ValueError("build receipt identity differs")
    build = json.loads(build_raw)
    if (build.get("schema") != "hepta.hcsn-pen-phase.static-gnu-build.v1"
            or build.get("status") != "built_static_binary"
            or build.get("formal_data_executions") != 0):
        raise ValueError("this bundle requires a successful build-only receipt")
    binary_raw = read_regular(Path(args.binary), expected=build["binary"])
    elf = static_elf(binary_raw)
    model_raw = read_regular(Path(args.model))
    if not model_raw or digest(model_raw) != args.model_sha256:
        raise ValueError("model identity differs from the caller's frozen pin")
    data_raw = read_regular(Path(args.test_csv), expected={"bytes": DATA_BYTES, "sha256": DATA_SHA256})
    provenance_raw = read_regular(Path(args.provenance))
    if digest(provenance_raw) != args.provenance_sha256:
        raise ValueError("provenance identity differs")
    provenance = json.loads(provenance_raw)
    if (provenance.get("schema") != "hepta.hcsn-pen-phase.input-provenance.v1"
            or provenance.get("bundle_visibility") != "private_task_bundle"
            or provenance.get("dataset", {}).get("classification") != "public_source"
            or provenance.get("dataset", {}).get("sha256") != DATA_SHA256
            or provenance.get("dataset", {}).get("bytes") != DATA_BYTES
            or not provenance.get("dataset", {}).get("source_url")
            or not provenance.get("dataset", {}).get("license_evidence")
            or provenance.get("model", {}).get("sha256") != args.model_sha256
            or provenance.get("program", {}).get("sha256") != digest(binary_raw)):
        raise ValueError("explicit public data and private task provenance are required")
    payloads = {"program.bin": binary_raw, "model.bin": model_raw,
                "pendigits.tes": data_raw, "INPUT_PROVENANCE.json": provenance_raw,
                "BUILD_RECEIPT.json": build_raw}
    total = sum(len(raw) for raw in payloads.values())
    if total > MAX_INPUT or any(not raw or len(raw) > MAX_FILE for raw in payloads.values()):
        raise ValueError("input bytes exceed the unchanged private CPU600 contract")
    outputs = {"results/RESULT.json": None, "results/PREDICTIONS.bin": PREDICTION_BYTES}
    for part in range(7):
        outputs["results/TRACES.part%03d.bin" % part] = 12 + min(512, ROWS - part * 512) * TRACE_ROW_BYTES
    inputs = {name: {"bytes": len(raw), "sha256": digest(raw)} for name, raw in payloads.items()}
    config = {"schema": "hepta.hcsn-pen-phase.private-run-config.v1", "request_id": args.request_id,
              "inputs": inputs, "outputs": outputs}
    loader_path = Path(__file__).with_name("run_private.py").absolute()
    loader = read_regular(loader_path)
    source = loader + ("\n\nCONFIG = json.loads(" + repr(json.dumps(config, sort_keys=True, allow_nan=False))
                       + ")\nif __name__ == '__main__':\n    raise SystemExit(run(CONFIG))\n").encode()
    if len(source) > 262144:
        raise ValueError("source exceeds the installed Colab provider limit")
    compile(source, "submission.py", "exec")
    out = Path(args.output)
    if not out.is_absolute() or any(parent.is_symlink() for parent in (out, *out.parents)):
        raise ValueError("output must be a new ordinary absolute directory")
    out.mkdir(mode=0o700)
    inputs_dir = out / "inputs"
    inputs_dir.mkdir(mode=0o700)
    rows = []
    for name, raw in payloads.items():
        path = inputs_dir / name
        create(path, raw)
        read_regular(path, expected=inputs[name])
        rows.append({"name": name, "path": str(path), **inputs[name]})
    manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": args.request_id,
                "is_private": True, "license_name": "mixed-see-INPUT_PROVENANCE.json",
                "total_bytes": total, "files": rows}
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    create(out / "PRIVATE_INPUT_MANIFEST.json", manifest_raw)
    create(out / "submission.py", source)
    artifacts = ["EXECUTION.json", "program.stdout.txt", "program.stderr.txt", *outputs]
    argv = ["/home/qian-qi/.local/bin/hepta-compute", "plan", "--provider", "colab",
            "--account", args.account, "--accelerator", "cpu", "--timeout", "600",
            "--request-id", args.request_id, "--source", str(out / "submission.py"),
            "--colab-resource-profile", PROFILE, "--colab-private-inputs-cpu600-v1",
            "--private-input-manifest", str(out / "PRIVATE_INPUT_MANIFEST.json")]
    for artifact in artifacts:
        argv.extend(["--artifact", artifact])
    argv.append("--json")
    plan = {"schema": "hepta.hcsn-pen-phase.prepared-plan-arguments.v1", "executed": False,
            "argv": argv, "required_next_step": "Commit and freeze this exact source, inputs and protocol before plan or execution."}
    create(out / "PREPARED_PLAN_ARGS.json", (json.dumps(plan, indent=2) + "\n").encode())
    package = {"schema": "hepta.hcsn-pen-phase.prepared-package.v1", "request_id": args.request_id,
               "formal_data_executions": 0, "cloud_plan_executions": 0,
               "scope": "Input materialization and plan arguments only; the program was not run.",
               "source": {"bytes": len(source), "sha256": digest(source)},
               "loader": {"bytes": len(loader), "sha256": digest(loader)},
               "private_input_manifest": {"bytes": len(manifest_raw), "sha256": digest(manifest_raw)},
               "inputs": inputs, "total_input_bytes": total, "elf": elf,
               "artifacts": artifacts, "automatically_added_artifacts": ["hepta-input-attestation.json", "hepta-process-resources.json"],
               "maximum_scientific_output_file_bytes": max(value for value in outputs.values() if value is not None),
               "declared_binary_output_bytes": sum(value for value in outputs.values() if value is not None),
               "runtime_profile": PROFILE,
               "origin_note": "The dataset retains its public source classification. is_private describes the task bundle containing project program and model bytes."}
    create(out / "PACKAGE.json", (json.dumps(package, indent=2, allow_nan=False) + "\n").encode())
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("request-id", "account", "binary", "model", "model-sha256", "test-csv",
                 "build-receipt", "build-receipt-sha256", "provenance", "provenance-sha256", "output"):
        parser.add_argument("--" + flag, required=True)
    args = parser.parse_args()
    result = prepare(args)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
