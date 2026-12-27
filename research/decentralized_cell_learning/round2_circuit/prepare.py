"""Freeze all train/dev choices before any new test correctness is computed."""
import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import copy
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
Q = 1 << 24
BLOCKS = ((0, 16), (16, 32), (32, 48), (48, 60))
FIXTURE_SHA = "283d0babce51352df0674f2f6b1416375a7c8d05c8a7c3347f4497b94504378b"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def bucket(domain, source, count):
    return int.from_bytes(hashlib.sha256(f"{domain}:41:{source}".encode()).digest()[:8], "big") % count


def integer_scores(x, weights):
    """Python unbounded-integer dot, signed division toward zero, no float inference."""
    totals = x.astype(object) @ weights.astype(object)
    values = np.where(totals >= 0, totals // Q, -((-totals) // Q))
    return np.asarray(values, dtype=np.int64)


def fit(x, target):
    return np.linalg.solve(x.T @ x + 4.0 * np.eye(x.shape[1]), x.T @ target)


def make_head(name, weights, encoder):
    width, actions = weights.shape[0] - 1, weights.shape[1]
    values = np.vstack((weights[:-1].T, np.zeros((2, width), dtype=np.int64))).astype(np.int64)
    biases = weights[-1].tolist() + [0, 0]
    head = {"cell_id": name, "action_width": actions,
            "weights_q24": values.ravel().tolist(), "bias_q24": biases}
    u64 = lambda x: int(x).to_bytes(8, "big")
    frame = lambda xs: u64(len(xs)) + b"".join(int(x).to_bytes(8, "big", signed=True) for x in xs)
    raw = b"hepta.neuron.cell-head.v1" + u64(len(name.encode())) + name.encode()
    raw += u64(1) + bytes.fromhex(encoder) + u64(width) + u64(actions) + bytes(8)
    raw += frame(head["weights_q24"]) + frame(head["bias_q24"])
    head["head_digest"] = sha(raw)
    if max(abs(v) for v in head["weights_q24"] + biases) > 8 * Q:
        raise ValueError("native head parameter range exceeded")
    return head


def controls(output, encoder):
    good = make_head("control-good", np.array([[Q], [0]], dtype=np.int64), encoder)
    poison = make_head("control-poison", np.array([[8 * Q], [0]], dtype=np.int64), encoder)
    router = make_head("control-router", np.array([[0, 0], [Q, 0]], dtype=np.int64), encoder)
    payload = {"profile": "hepta.cell-route-physical.v1", "encoder_digest": encoder,
               "generation": 1, "feature_width": 1, "action_ids": ["action"],
               "router": router, "experts": [{"expert_id": "good", "heads": [good]},
                                                {"expert_id": "poison", "heads": [poison]}],
               "fixed_expert": 0, "queries": [{"request_id": "control-query", "source_id": "control",
                                                "features_q24": [2 * Q]}]}
    save(output / "poison_unselected.json", payload)
    selected = copy.deepcopy(payload)
    selected["router"] = make_head("control-router", np.array([[0, 0], [0, Q]], dtype=np.int64), encoder)
    save(output / "poison_selected.json", selected)
    wrong = copy.deepcopy(payload)
    wrong["experts"][0]["heads"][0]["head_digest"] = "01" * 32
    save(output / "wrong_head_digest.json", wrong)


def main():
    started = time.perf_counter_ns()
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    fixture = ROOT.parent / "massive_fixture.npz"
    if sha(fixture.read_bytes()) != FIXTURE_SHA:
        raise ValueError("fixture pin changed")
    with np.load(fixture, allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    train = np.flatnonzero((data["split"] == 0) & (data["support"] != 0))
    dev = np.flatnonzero(data["split"] == 1)
    test = np.flatnonzero((data["split"] == 2) & ~data["repeated"])
    assert (len(train), len(dev), len(test)) == (114, 472, 2318)
    features = np.rint(data["features_int8"].astype(float) / 31 * Q).astype(np.int64)
    xq = np.column_stack((features, np.full(len(features), Q, dtype=np.int64)))
    x = xq.astype(float) / Q
    y_train = np.eye(60)[data["labels"][train]]
    y_dev = data["labels"][dev]
    languages = data["language"][train]
    folds = np.array([bucket("hepta-circuit-fold-v1", int(data["source_id"][i]), 5) for i in train])
    utility = np.zeros((len(train), 5))
    for fold in range(5):
        held = folds == fold
        for expert in range(5):
            admitted = (folds != fold) & ((expert == 0) | (languages == expert - 1))
            weights = np.rint(fit(x[train[admitted]], y_train[admitted]) * Q).astype(np.int64)
            scores = integer_scores(xq[train[held]], weights).astype(float) / Q
            utility[held, expert] = -np.square(scores - y_train[held]).sum(axis=1)
    experts = []
    for expert in range(5):
        admitted = np.full(len(train), True) if expert == 0 else languages == expert - 1
        experts.append(np.rint(fit(x[train[admitted]], y_train[admitted]) * Q).astype(np.int64))
    router = np.rint(fit(x[train], utility) * Q).astype(np.int64)
    dev_scores = np.stack([integer_scores(xq[dev], weights) for weights in experts], axis=1)
    dev_correct = [int((dev_scores[:, i].argmax(axis=1) == y_dev).sum()) for i in range(5)]
    fixed = max(range(5), key=lambda i: (dev_correct[i], -i))
    candidates = []
    for bonus in (0, 0.01, 0.03, 0.1, 0.3):
        candidate = router.copy()
        candidate[-1, 0] += round(bonus * Q)
        selected = integer_scores(xq[dev], candidate).argmax(axis=1)
        correct = int((dev_scores[np.arange(len(dev)), selected].argmax(axis=1) == y_dev).sum())
        candidates.append({"pooled_bonus": bonus, "correct": correct,
                           "choice_counts": np.bincount(selected, minlength=5).tolist()})
    chosen = max(candidates, key=lambda record: (record["correct"], record["pooled_bonus"]))
    router[-1, 0] += round(chosen["pooled_bonus"] * Q)
    provenance = json.loads((ROOT.parent / "fixture_provenance.json").read_text())
    encoder = sha(json.dumps([provenance["encoder_source"], provenance["feature_axes"]],
                             sort_keys=True, separators=(",", ":")).encode())
    payload = {"profile": "hepta.cell-route-physical.v1", "encoder_digest": encoder,
        "generation": 1, "feature_width": 63, "action_ids": data["action_ids"].tolist(),
        "router": make_head("crossfit-router", router, encoder), "fixed_expert": fixed,
        "experts": [{"expert_id": "pooled" if i == 0 else str(data["locales"][i-1]),
                     "heads": [make_head(f"expert-{i}-block-{j}", w[:, lo:hi], encoder)
                               for j, (lo, hi) in enumerate(BLOCKS)]}
                    for i, w in enumerate(experts)]}
    # No test correctness or expert selection uses test labels before this file.
    save(output / "FROZEN_CHOICES.json", {
        "protocol_sha256": sha((ROOT / "PROTOCOL.md").read_bytes()), "fixture_sha256": FIXTURE_SHA,
        "preparer_sha256": sha(Path(__file__).read_bytes()), "numpy_version": np.__version__,
        "training_indices": train.tolist(), "dev_indices": dev.tolist(), "test_indices": test.tolist(),
        "folds": folds.tolist(), "fold_source_ids": data["source_id"][train].tolist(),
        "expert_dev_correct": dev_correct, "router_dev_candidates": candidates,
        "chosen_router": chosen, "fixed_expert": fixed,
        "adopted": "learned_lazy" if chosen["correct"] >= dev_correct[0] + 1 else "pooled",
        "frozen_model_sha256": sha(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()),
        "test_labels_used_for_selection": False,
        "training_and_dev_selection_ns": time.perf_counter_ns() - started})
    save(output / "model.json", payload)
    payload["queries"] = [{"request_id": f"massive-{int(data['source_id'][i])}-row-{i}",
                            "source_id": str(int(data["source_id"][i])),
                            "features_q24": features[i].tolist()} for i in test]
    save(output / "test_request.json", payload)
    np.savez_compressed(output / "reference_weights.npz", experts=np.stack(experts), router=router,
                        xq=xq[test], oof_utility=utility)
    controls(output, encoder)
    save(output / "PREPARATION_RECEIPT.json", {
        "full_preparation_ns": time.perf_counter_ns() - started,
        "files": {path.name: sha(path.read_bytes()) for path in sorted(output.iterdir())},
        "test_labels_scored": False})
    print(json.dumps({"status": "frozen", "chosen": chosen, "fixed_expert": fixed,
                      "pooled_dev_correct": dev_correct[0], "output": str(output)}))


if __name__ == "__main__":
    main()
