"""Exact predeclared development and lineage-only unseen speech inputs."""
import hashlib
import json
from pathlib import Path
import struct

from capture_io import read_exact, read_original, require, tensor_identity

SPLITS = ("validation", "test", "lineage_unseen")


def read_pin(row):
    return read_exact(Path(row["path"]), row, row["label"])


def prepare(torch, a_inputs, protocol):
    rows = {r["relative_path"].split("/")[-1]: r for r in a_inputs["original_files"]}
    manifest = json.loads(read_original(a_inputs, rows["INPUT_MANIFEST.json"])[0])
    require(manifest["validation_test_previously_exposed"] is True
            and manifest["pristine_confirmation"] is False, "honest development split status")
    normalized = json.loads(read_original(a_inputs, rows["NORMALIZED_INPUT_IDENTITIES.json"])[0])
    lineage = json.loads(read_pin(protocol["lineage_manifest"])[0])
    require(lineage["schema"] == "hepta.speech-stage-d-lineage-unseen64.v1"
            and lineage["cross_project_exposed_count"] == 3000
            and lineage["cross_project_unexposed_count"] == 0
            and lineage["lineage_exposure_count"] == 384
            and lineage["frozen_before_model_evaluation"] is True
            and len(lineage["records"]) == 64, "lineage-only novelty boundary")
    data, input_ids = {}, {}
    for split in SPLITS:
        pcm_pin, length_pin = protocol["datasets"][split]["pcm"], protocol["datasets"][split]["lengths"]
        pcm, pcm_identity = read_pin(pcm_pin)
        raw_lengths, length_identity = read_pin(length_pin)
        require(len(pcm) == 524288 and len(raw_lengths) == 256, "exact 64 speech rows")
        selected = (lineage["records"] if split == "lineage_unseen"
                    else manifest["speech"]["split_records"][split]["selected_records"])
        source_manifest = lineage if split == "lineage_unseen" else manifest
        for row in (pcm_pin, length_pin):
            require(source_manifest["files"][Path(row["path"]).name]
                    == {k: row[k] for k in ("bytes", "sha256")}, "dataset manifest identity")
        lengths_tuple = struct.unpack("<64I", raw_lengths)
        for index, record in enumerate(selected):
            piece = pcm[index * 8192:(index + 1) * 8192]
            n = lengths_tuple[index]
            require(0 < n <= 4096 and record["valid_samples"] == n
                    and hashlib.sha256(piece).hexdigest() == record["pcm_prefix_sha256"]
                    and piece[n * 2:] == bytes((4096 - n) * 2), "every actual row/mask/padding identity")
        source = torch.frombuffer(bytearray(pcm), dtype=torch.int16).reshape(64, 4096).float().div(32768).double()
        target, lengths = source.detach().clone(), torch.tensor(lengths_tuple, dtype=torch.int64)
        identity = {"speech.source": tensor_identity(torch, source), "speech.target": tensor_identity(torch, target),
                    "speech.lengths": tensor_identity(torch, lengths)}
        if split != "lineage_unseen":
            require(all(identity[k] == normalized[split][k] for k in identity), "exact original normalized development bytes")
        data[split] = {"source": source, "target": target, "lengths": lengths, "identities": identity,
                       "exposure": protocol["datasets"][split]["exposure"]}
        input_ids[split] = {"pcm": pcm_identity, "lengths": length_identity, "normalized": identity}
    return data, input_ids


def original_values(torch, arm, split):
    # New speech rows retain the existing TEST image marginal: explicitly a
    # mixed empirical law, never paired or jointly unseen multimodal examples.
    anchor = "test" if split == "lineage_unseen" else split
    record = arm["final"][anchor]
    require(record["heldout_kind"] == "development_heldout"
            and record["used_for_step_selection"] is False, "original split metadata")
    values = record["content"]["continuation"]
    losses = record["content"]["speech"]["per_example_mse"]
    require(len(values) == 128 and len(losses) == 64, "original 64+64 finite law")
    yi = torch.tensor(values, dtype=torch.float64)
    mse = torch.tensor(losses, dtype=torch.float64)
    require(bool(torch.isfinite(yi).all()) and bool(((yi >= -2.25) & (yi <= -.25)).all())
            and bool(torch.isfinite(mse).all()), "original finite metadata")
    return yi[:64].clone(), yi[64:].clone(), mse, anchor
