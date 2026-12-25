"""Create the fixed 512 requests for two original models, without a model forward."""
import argparse
import json
from pathlib import Path
import re
import zipfile
import numpy as np
from replay_inputs import COUNT, HERE, MODES, PANELS, identity, load_originals, pins, request_bytes, source_identity, write_json


def main():
    parser = argparse.ArgumentParser()
    for name in ("validation-archive", "exports-root", "source-freeze-commit", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_freeze_commit):
        raise ValueError("Published replay source commit required")
    source_sha, declared = source_identity(), pins()
    inputs, _, provenance = load_originals(args.validation_archive)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    package = output/"native_package"
    package.mkdir()
    (package/"requests").mkdir()
    files, models, requests = {}, {}, []

    def retain(name, raw):
        path = package/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        files[name] = identity(raw)

    for panel in PANELS:
        export = Path(args.exports_root)/(panel+"_joint_seed17")
        manifest_raw = (export/"EXPORT_MANIFEST.json").read_bytes()
        expected = declared["models"][panel]
        if identity(manifest_raw)["sha256"] != expected["export_manifest_sha256"]:
            raise ValueError("Previously qualified model export changed")
        manifest = json.loads(manifest_raw)
        binding = json.loads((export/"expected_binding.json").read_bytes())
        if manifest["binding"] != expected["binding"] or binding != expected["binding"]:
            raise ValueError("Independent expected model binding differs")
        names = {"model.hcsno": (7208, expected["output_sha256"]),
                 "control.hcsnc": (648, expected["control_sha256"]),
                 "expected_binding.json": (380, expected["expected_binding_sha256"])}
        for name, (size, digest) in names.items():
            raw = (export/name).read_bytes()
            if identity(raw) != {"bytes": size, "sha256": digest}:
                raise ValueError("Previously qualified model artifact differs: "+name)
            retain("models/"+panel+"/"+name, raw)
        models[panel] = expected
    for row in range(COUNT):
        for mode in MODES:
            raw = request_bytes(inputs, row, mode)
            if len(raw) != 580:
                raise AssertionError("Exact HCSNI002 extent required")
            name = f"requests/case{row:03d}_mode{mode}.hcsni"
            retain(name, raw)
            requests.append({"row": row, "index": int(inputs["indices"][row]), "mode": mode,
                             "path": name, **identity(raw)})
    retain("run_native_replay.py", (HERE/"run_native_replay.py").read_bytes())
    descriptor = {"schema": "hepta.native-validation-replay.payload.v1", "source_freeze_commit": args.source_freeze_commit,
        "replay_source_manifest_sha256": source_sha, "binary_sha256": declared["native_binary_sha256"],
        "panel_order": list(PANELS), "models": models, "requests": requests,
        "planned_native_calls": 1024, "validation_archive": declared["validation_archive"],
        "validation_member_identities": declared["members"],
        "scope": "all 256 retained seed17 validation observations; original common uniforms; sampled and greedy only",
        "request_input_fields": "visible observed F64 words, source identity, mode, token uniform, two policy uniforms",
        "labels_targets_rewards_in_native_inputs": False, "confirmation_dataset_opened": False,
        "native_core_or_weights_changed": False, "new_training_or_selection": False,
        "scientific_forward_calls_during_preparation": 0}
    retain("PAYLOAD.json", (json.dumps(descriptor, sort_keys=True, indent=2)+"\n").encode())
    write_json(package/"FILE_MANIFEST.json", {"files": files, "payload_sha256": files["PAYLOAD.json"]["sha256"]})
    np.savez_compressed(output/"reference_inputs.npz", **inputs)
    write_json(output/"OBSERVATION_PROVENANCE.json", {"records": provenance, "pngs": 1024,
        "visible_recovery": "exact inverse of the injective integer RNE(255*k/16), k=0..16; no approximate acceptance",
        "cross_model_and_mode_visible_words_equal": True, "missing_input_coordinates": "exact positive zero",
        "common_uniforms_copied_word_exact": True, "targets_labels_rewards_arrays_loaded": False})
    with zipfile.ZipFile(output/"native_package.zip", "x", zipfile.ZIP_DEFLATED) as archive:
        for name in [*sorted(files), "FILE_MANIFEST.json"]:
            archive.write(package/name, name)
    receipt = {"schema": "hepta.native-validation-replay.preparation.v1", "source_freeze_commit": args.source_freeze_commit,
        "source_manifest_sha256": source_sha, "package_archive": identity((output/"native_package.zip").read_bytes()),
        "package_file_manifest": identity((package/"FILE_MANIFEST.json").read_bytes()),
        "payload": files["PAYLOAD.json"], "reference_inputs": identity((output/"reference_inputs.npz").read_bytes()),
        "observation_provenance": identity((output/"OBSERVATION_PROVENANCE.json").read_bytes()),
        "fixed_requests": 512, "planned_native_calls": 1024, "unchanged_model_exports": models,
        "scientific_forward_calls": 0, "native_executions": 0, "confirmation_rows_read": 0}
    if source_identity() != source_sha:
        raise ValueError("Frozen preparation source changed")
    write_json(output/"PREPARATION.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
