"""Pinned training teachers, admitted parameters, and label separation for endpoint scoring."""
import numpy as np
from forward_ledger import need
from pinned_inputs import arrays, identity_file, load_model, public_rows
from weight_witness import check_set

SEEDS = (7103, 8207, 9301)


def inputs_snapshot(bindings):
    need(bindings["schema"] == "hepta.image-bias-proposal.sources.v1"
         and set(bindings["models"]) == {str(s) for s in SEEDS}
         and bindings["scope"]["actor_role"] == "original_STEP600_no_scalar_c"
         and bindings["scope"]["unexposed_holdout_pins"] == [], "fixed_input_scope")
    pins = {"data": bindings["data"]}
    for seed in SEEDS:
        need(set(bindings["models"][str(seed)]) == {"actor", "generator", "checkpoint"}, "model_input_roles")
        for role, pin in bindings["models"][str(seed)].items():
            pins[str(seed) + "/" + role] = pin
    observed = {}
    for role, pin in pins.items():
        actual = identity_file(pin["path"])
        need(actual == {k: pin[k] for k in ("bytes", "sha256")}, "actual_input_pin:" + role)
        observed[role] = dict(path=pin["path"], **actual)
    need(len(observed) == 10, "ten_existing_input_files")
    return observed


def public_and_targets(pin, records):
    public, identifiers = public_rows(pin, records)
    data = arrays(pin, records, "offline_fit_target", ("target",), ("x", "id", "target", "label"))
    target = data["target"]
    need(target.shape == (512, 64) and target.dtype == np.float32
         and np.isfinite(target).all() and ((0 <= target) & (target <= 1)).all(), "training_target_layout")
    return public, identifiers, target.astype(np.float64)


def scoring_labels(pin, records, witnesses):
    check_set(witnesses)
    data = arrays(pin, records, "post_thirty_paths_scoring_label", ("label",), ("x", "id", "target", "label"))
    label = data["label"]
    need(label.shape == (512,) and label.dtype == np.int64
         and ((0 <= label) & (label < 10)).all(), "scoring_label_layout")
    return label


def admitted_model(bindings, seed, records):
    need(seed in SEEDS, "fixed_model_seed")
    return load_model(bindings["models"][str(seed)], seed, records)
