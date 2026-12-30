"""Five frozen input groups; train-only selection and honest exposure labels."""
import hashlib
import json
from pathlib import Path
import struct

from capture_io import read_exact, read_original, require, tensor_identity

SPLITS = ("train", "validation", "test", "lineage_unseen", "external")


def read_pin(row):
    return read_exact(Path(row["path"]), row, row["label"])


def prepare(torch, a_inputs, protocol):
    rows = {r["relative_path"].split("/")[-1]: r for r in a_inputs["original_files"]}
    original = json.loads(read_original(a_inputs, rows["INPUT_MANIFEST.json"])[0])
    normalized = json.loads(read_original(a_inputs, rows["NORMALIZED_INPUT_IDENTITIES.json"])[0])
    lineage = json.loads(read_pin(protocol["lineage_manifest"])[0])
    external = json.loads(read_pin(protocol["external_manifest"])[0])
    require(original["validation_test_previously_exposed"] is True and original["pristine_confirmation"] is False,
            "original development exposure")
    require(lineage["schema"] == "hepta.speech-stage-d-lineage-unseen64.v1" and lineage["cross_project_exposed_count"] == 3000
            and lineage["cross_project_unexposed_count"] == 0 and lineage["lineage_exposure_count"] == 384
            and lineage["frozen_before_model_evaluation"] is True, "lineage-only FSDD novelty")
    require(external["schema"] == "hepta.speech-stage-e.inputs.v1" and external["selected_count"] == 64
            and external["speaker_ids"] == [1272] and external["global_historical_nonexposure_proven"] is False
            and external["model_calls_before_input_freeze"] == 0 and external["selection_uses_model_quality"] is False,
            "frozen single-speaker cross-corpus scope")
    data, identities = {}, {}
    for split in SPLITS:
        source_manifest = external if split == "external" else lineage if split == "lineage_unseen" else original
        records = source_manifest["records"] if split in ("lineage_unseen", "external") else original["speech"]["split_records"][split]["selected_records"]
        pcm_pin, length_pin = (protocol["datasets"][split][k] for k in ("pcm", "lengths"))
        pcm, pcm_id = read_pin(pcm_pin)
        raw_lengths, length_id = read_pin(length_pin)
        require(len(pcm) == 524288 and len(raw_lengths) == 256 and len(records) == 64, "exact five 64-row groups")
        for row in (pcm_pin, length_pin):
            require(source_manifest["files"][Path(row["path"]).name] == {k: row[k] for k in ("bytes", "sha256")}, "source manifest bytes")
        lengths_tuple = struct.unpack("<64I", raw_lengths)
        for i, record in enumerate(records):
            block, n = pcm[8192 * i:8192 * (i + 1)], lengths_tuple[i]
            key = "padded_4096_PCM16_8k_sha256" if split == "external" else "pcm_prefix_sha256"
            require(0 < n <= 4096 and n == record["valid_samples"] and hashlib.sha256(block).hexdigest() == record[key]
                    and block[2 * n:] == bytes(8192 - 2 * n), "every selected row and valid mask")
        source = torch.frombuffer(bytearray(pcm), dtype=torch.int16).reshape(64, 4096).float().div(32768).double()
        target, lengths = source.clone(), torch.tensor(lengths_tuple, dtype=torch.int64)
        ids = {"speech.source": tensor_identity(torch, source), "speech.target": tensor_identity(torch, target),
               "speech.lengths": tensor_identity(torch, lengths)}
        if split in ("train", "validation", "test"):
            require(all(ids[k] == normalized[split][k] for k in ids), "original normalized tensor bytes")
        if split == "external":
            require(ids == external["normalized"], "external normalized tensor bytes")
        data[split] = {"source": source, "target": target, "lengths": lengths, "exposure": protocol["datasets"][split]["exposure"]}
        identities[split] = {"pcm": pcm_id, "lengths": length_id, "normalized": ids}
    return data, identities


def original_values(torch, arm, split):
    anchor = "test" if split in ("lineage_unseen", "external") else split
    if anchor == "train":
        record = arm["final_train"]
        require(record["reused_last_actual_same_value_generation"] is True and record["new_forward_for_this_summary"] is False,
                "original same-generation TRAIN values")
    else:
        record = arm["final"][anchor]
        require(record["heldout_kind"] == "development_heldout" and record["used_for_step_selection"] is False,
                "original exposed development values")
    values = torch.tensor(record["content"]["continuation"], dtype=torch.float64)
    losses = torch.tensor(record["content"]["speech"]["per_example_mse"], dtype=torch.float64)
    require(values.shape == (128,) and losses.shape == (64,) and bool(torch.isfinite(values).all())
            and bool(torch.isfinite(losses).all()) and bool(((values >= -2.25) & (values <= -.25)).all()), "original finite image/speech marginal")
    return values[:64].clone(), values[64:].clone(), losses, anchor
