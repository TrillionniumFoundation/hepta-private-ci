"""Derive an independent owner-consumer fixture from the executed native ridge head."""
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

ROOT = Path(__file__).resolve().parent
PANEL = ROOT.parent
Q24 = 1 << 24
TRAINER_SHA256 = "9848d0faaa660adf49aefbe072d62326e0f15087ba5f14bb875f268436be3890"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def u64(value):
    return int(value).to_bytes(8, "big")


def text_frame(value):
    raw = value.encode()
    return u64(len(raw)) + raw


def vector_frame(values):
    return u64(len(values)) + b"".join(int(x).to_bytes(8, "big", signed=True) for x in values)


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    fixture_path = PANEL / "massive_fixture.npz"
    provenance_path = PANEL / "fixture_provenance.json"
    receipt_path = PANEL / "results/native/centralized_0.json"
    provenance = json.loads(provenance_path.read_text())
    if sha(fixture_path.read_bytes()) != provenance["fixture_sha256"]:
        raise ValueError("public feature fixture digest changed")
    with np.load(fixture_path, allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    receipt = json.loads(receipt_path.read_text())
    if receipt["status"] != "passed" or receipt["binary"]["sha256"] != TRAINER_SHA256:
        raise ValueError("input is not the qualified native ridge receipt")
    native = receipt["native"]
    actions = data["action_ids"][:16].tolist()
    prior_bytes = (b"hepta.head-ridge.prior.binary64.v1\0" + u64(63)
                   + struct.pack(">d", 4.0) + u64(len(actions)))
    for action in sorted(actions):
        prior_bytes += text_frame(action) + bytes(64 * 8)
    contract = {
        "encoder_digest": json_digest([provenance["encoder_source"], provenance["feature_axes"]]),
        "feature_schema_digest": json_digest(["MASSIVE-m-frozen-PCA", 63]),
        "normalization_digest": json_digest(["int8/31 -> Q24 nearest even", 1]),
        "target_units_digest": json_digest("one-hot action utility in common score units"),
        "objective_digest": sha(b"hepta.head-ridge.sum-squared.unit-weight.bias-regularized.v1\0"),
        "prior_digest": sha(prior_bytes), "generation": 1, "feature_width": 63,
        "action_ids": actions}
    pins = ("encoder_digest", "feature_schema_digest", "normalization_digest",
            "target_units_digest", "objective_digest", "prior_digest")
    contract_bytes = b"hepta.head-learning.q24.unit-weight.bias-one.v1\0"
    contract_bytes += b"".join(bytes.fromhex(contract[key]) for key in pins)
    contract_bytes += u64(1) + u64(63) + u64(len(actions))
    contract_bytes += b"".join(text_frame(action) for action in actions)
    contract_digest = sha(contract_bytes)
    if contract_digest != native["contract_digest"]:
        raise ValueError("independent contract and native ridge contract disagree")
    head = {"cell_id": "massive-block-0", "generation": 1,
            "encoder_digest": contract["encoder_digest"], "input_width": 63,
            "action_width": 16, "weights_q24": native["weights_q24"],
            "bias_q24": native["bias_q24"], "abstain_threshold_q24": 0}
    head_bytes = b"hepta.neuron.cell-head.v1" + text_frame(head["cell_id"])
    head_bytes += u64(1) + bytes.fromhex(head["encoder_digest"]) + u64(63) + u64(16)
    head_bytes += (0).to_bytes(8, "big", signed=True)
    head_bytes += vector_frame(head["weights_q24"]) + vector_frame(head["bias_q24"])
    if sha(head_bytes) != native["head_digest"]:
        raise ValueError("independent numerical head framing and native digest disagree")
    indices = [0, int(np.flatnonzero(data["split"] == 1)[0]),
               int(np.flatnonzero(data["split"] == 2)[0]), len(data["split"]) - 1]
    cases = []
    for index in indices:
        features = np.rint(data["features_int8"][index].astype(float) / 31 * Q24).astype(np.int64).tolist()
        outputs = []
        for row in range(18):
            total = head["bias_q24"][row] * Q24
            total += sum(int(x) * int(w) for x, w in zip(features, head["weights_q24"][row * 63:(row + 1) * 63]))
            outputs.append(total // Q24 if total >= 0 else -((-total) // Q24))
        if outputs[:16] != native["query_action_scores_q24"][index]:
            raise ValueError("integer reference differs from the previously executed native query")
        cases.append({"features_q24": features, "expected_action_logits_q24": outputs[:16],
                      "expected_value_q24": outputs[16], "expected_uncertainty_q24": outputs[17],
                      "expected_abstain": outputs[17] > head["abstain_threshold_q24"]})
    trusted = ROOT / "trusted_fixture.json"
    save(trusted, {"contract": contract, "head": head, "cases": cases})
    save(ROOT / "fixture_provenance.json", {
        "profile": "hepta.ridge-owner-integration.fixture.v1", "source_receipt": str(receipt_path.relative_to(PANEL)),
        "source_receipt_sha256": sha(receipt_path.read_bytes()), "source_trainer_sha256": TRAINER_SHA256,
        "source_request_sha256": receipt["request_sha256"], "source_sample_count": native["sample_count"],
        "panel_sha256": provenance["panel_sha256"], "panel_fixture_sha256": provenance["fixture_sha256"],
        "source_provenance_sha256": sha(provenance_path.read_bytes()),
        "primary_runner_sha256": sha((PANEL / "run_experiment.py").read_bytes()),
        "preparer_sha256": sha(Path(__file__).read_bytes()),
        "protocol_sha256": sha((ROOT / "PROTOCOL.md").read_bytes()),
        "expected_contract_derivation": "independent frozen declarations and canonical byte framing",
        "expected_contract_digest": contract_digest, "numeric_head_digest": native["head_digest"],
        "trusted_fixture_sha256": sha(trusted.read_bytes()), "case_row_indices": indices,
        "case_selection_uses_labels_or_correctness": False,
        "native_action_queries_equal_python_integer_reference": True,
        "source_head_actually_compiled": True, "new_training_or_quality_evaluation": False,
        "production_training_lineage_complete": False})
    print(json.dumps({"status": "prepared", "cases": len(cases), "indices": indices,
                      "head_digest": native["head_digest"], "contract_digest": contract_digest}))


if __name__ == "__main__":
    main()
