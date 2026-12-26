"""Bind exact final all8 arrays to HCSNO002 + separate HCSNC002; no forward pass."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

import numpy as np

SCIENCE_COMMIT = "47f47a91152ccacad4de113a776370326c1e2c13"
OUTPUT_LAYOUT = (("observed_fit_mean", (64,)), ("encoder_w", (64, 5)),
                 ("encoder_b", (5,)), ("body", (76,)), ("adapter", (8, 6)),
                 ("head_w", (8, 42)), ("head_b", (42,)))
CONTROL_LAYOUT = (("driver_raw", (2, 5)), ("actor_w", (15, 3)), ("actor_b", (3,)))
CONTROL_PROFILE = "hepta.hcsn.qvi.control.v2.HCSNC002.f64le.all-boundary-last8.actor15.AB16.budget38"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def words(array):
    value = np.asarray(array)
    if value.dtype != np.float64 or not np.isfinite(value).all():
        raise ValueError("existing finite F64 words are required")
    return np.asarray(value, dtype="<f8", order="C").tobytes()


def admitted_original(directory, segment):
    directory = Path(directory)
    receipt_raw = (directory/"PUBLIC_RUN_RECEIPT.json").read_bytes()
    receipt = json.loads(receipt_raw)
    archive = directory/receipt["archive_filename"]
    raw = archive.read_bytes()
    if (sha(raw) != receipt["archive_sha256"] or len(raw) != receipt["archive_bytes"]
            or receipt["science_source_commit"] != SCIENCE_COMMIT
            or not receipt["execution"]["passed"] or not receipt["cloud_execution_stopped"]
            or receipt["confirmation_evaluated"]):
        raise ValueError("original scientific archive or execution receipt differs")
    with zipfile.ZipFile(archive) as zipped:
        manifest = json.loads(zipped.read("MANIFEST.json"))
        if len(zipped.namelist()) != len(manifest["files"])+1:
            raise ValueError("archive count differs")
        for row in manifest["files"]:
            b = zipped.read(row["path"])
            if len(b) != row["bytes"] or sha(b) != row["sha256"]:
                raise ValueError("original archive entry differs")
        summary_raw = zipped.read("results/training/run_summary.json")
        checkpoint = zipped.read("results/training/checkpoint.npz")
    summary = json.loads(summary_raw)
    if (sha(summary_raw) != receipt["run_summary_sha256"]
            or sha(checkpoint) != receipt["checkpoint_sha256"]
            or summary["checkpoint_sha256"] != sha(checkpoint)
            or summary["segment"] != segment or summary["stop_step"] != 120*segment
            or summary["start_step"] != 120*(segment-1) or summary["status"] != "completed"
            or summary["validation_forward_examples"] != 0
            or summary["confirmation_forward_examples"] != 0
            or summary["confirmation_metrics_computed"]):
        raise ValueError("training-only summary or checkpoint differs")
    path = directory/"extracted/results/training/checkpoint.npz"
    if path.read_bytes() != checkpoint:
        raise ValueError("extracted checkpoint is not the original archived bytes")
    return path, receipt, summary, sha(receipt_raw)


def export(current, previous, study):
    path, receipt, summary, receipt_sha = admitted_original(current, 2)
    prior_path, prior_receipt, prior_summary, prior_receipt_sha = admitted_original(previous, 1)
    identity = study.run_identity(summary["panel"], summary["arm"], summary["seed"])
    if any(summary.get(k) != v or prior_summary.get(k) != v for k, v in identity.items()):
        raise ValueError("summary does not match the frozen scientific identity")
    state, mean, _, history, seconds, provenance = study.load_checkpoint(path, identity, receipt["checkpoint_sha256"])
    prior, prior_mean, _, prior_history, _, prior_provenance = study.load_checkpoint(
        prior_path, identity, prior_receipt["checkpoint_sha256"])
    if (state.step != 240 or prior.step != 120 or history[:120] != prior_history
            or words(mean) != words(prior_mean)
            or summary["previous_checkpoint_sha256"] != prior_receipt["checkpoint_sha256"]
            or provenance["previous_checkpoint_sha256"] != prior_receipt["checkpoint_sha256"]
            or prior_provenance["previous_checkpoint_sha256"] is not None
            or seconds != summary["cumulative_optimizer_seconds"]
            or receipt.get("previous_segment_summary_sha256") != prior_receipt["run_summary_sha256"]):
        raise ValueError("complete original 120-to-240 Adam history chain differs")
    arrays = dict(state.parameters, observed_fit_mean=mean)
    expected_arrays = {name for name, _ in OUTPUT_LAYOUT+CONTROL_LAYOUT}
    if set(arrays) != expected_arrays:
        raise ValueError("all nine trained arrays and one normalizer must be retained")
    current_sha, previous_sha = receipt["checkpoint_sha256"], prior_receipt["checkpoint_sha256"]
    output = b"HCSNO002"+struct.pack(">II", 2, 1)+bytes.fromhex(current_sha)+bytes.fromhex(previous_sha)
    fields = []
    for name, shape in OUTPUT_LAYOUT:
        raw = words(arrays[name])
        if arrays[name].shape != shape:
            raise ValueError("invalid output array shape: "+name)
        fields.append({"name": name, "envelope": "output", "shape": shape, "offset": len(output),
                       "bytes": len(raw), "f64le_sha256": sha(raw)})
        output += raw
    identity_raw = canonical(identity)
    binding = {"checkpoint_digest": current_sha, "previous_checkpoint_digest": previous_sha,
               "run_identity_digest": sha(identity_raw), "output_model_digest": sha(output)}
    control = b"HCSNC002"+struct.pack(">II", 2, 1)
    control += b"".join(bytes.fromhex(binding[k]) for k in binding)
    control += struct.pack(">IIII", 38, 16, 2, 0)+struct.pack("<ddd", .25, 4., .0005)
    for name, shape in CONTROL_LAYOUT:
        raw = words(arrays[name])
        if arrays[name].shape != shape:
            raise ValueError("invalid control array shape: "+name)
        fields.append({"name": name, "envelope": "control", "shape": shape, "offset": len(control),
                       "bytes": len(raw), "f64le_sha256": sha(raw)})
        control += raw
    if len(output) != 7208 or len(control) != 648:
        raise AssertionError("invalid new envelope lengths")
    for field in fields:
        blob = output if field["envelope"] == "output" else control
        raw = blob[field["offset"]:field["offset"]+field["bytes"]]
        if raw != words(arrays[field["name"]]):
            raise AssertionError("exact original F64 word changed")
    manifest = {"schema": "hepta.hcsn.qvi.all-boundary-control-export.v2", "profile": CONTROL_PROFILE,
                "binding": binding, "identity": identity, "control_sha256": sha(control),
                "output_sha256": sha(output), "model_bytes": 7208, "control_bytes": 648,
                "fields": fields, "trained_parameter_words": 885, "normalizer_words": 64,
                "f64_word_roundtrip": True, "original_complete_adam_checkpoints_verified": True,
                "current_original_zip_sha256": receipt["archive_sha256"],
                "previous_original_zip_sha256": prior_receipt["archive_sha256"],
                "current_public_receipt_sha256": receipt_sha, "previous_public_receipt_sha256": prior_receipt_sha,
                "source_commit": SCIENCE_COMMIT, "model_scope": "actual trained all8 final step 240",
                "input_scope": "synthetic observed-only checkerboard images; no dataset rows or targets",
                "authority": "deny_all", "training_performed": False, "forward_passes": 0,
                "source_checkpoint_field_semantics": "immediate original 120-step predecessor; warm direct lineage is in the bound run identity"}
    return output, control, binding, identity_raw, manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--previous-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.study.resolve()))
    import all_boundary_study as study
    output, control, binding, identity, manifest = export(args.run, args.previous_run, study)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, raw in (("model.hcsno", output), ("control.hcsnc", control), ("run_identity.json", identity)):
        (args.output/name).write_bytes(raw)
    (args.output/"expected_binding.json").write_text(json.dumps(binding, indent=2)+"\n")
    visible = (np.arange(64)//8+np.arange(64)%8) % 2 == 0
    rows = np.zeros((4, 64), dtype=np.float64)
    rows[1, visible] = (np.arange(64)[visible] % 17)/16.
    rows[2, visible] = 1.
    rows[3, visible] = np.linspace(0, 1, 32)
    rows[3, 0], rows[3, 2] = .5/255., 1.5/255.
    requests = []
    (args.output/"requests").mkdir()
    for index, pixels in enumerate(rows):
        raw = words(pixels)
        source = hashlib.sha256(b"hepta.synthetic.observed-image.v1"+raw).digest()
        for mode in range(9):
            draws = (.37, .73) if mode == 0 else (0., 0.)
            request = b"HCSNI002"+struct.pack(">I", mode)+source+raw+struct.pack("<ddd", .37, *draws)
            name = f"case{index:02d}_mode{mode:02d}.hcsni"
            (args.output/"requests"/name).write_bytes(request)
            requests.append({"name": name, "bytes": len(request), "sha256": sha(request), "mode": mode})
    manifest["requests"] = requests
    manifest["exporter_sha256"] = sha(Path(__file__).read_bytes())
    (args.output/"EXPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({"output_sha256": sha(output), "control_sha256": sha(control), "forward_passes": 0, "requests": len(requests)}))


if __name__ == "__main__":
    main()
