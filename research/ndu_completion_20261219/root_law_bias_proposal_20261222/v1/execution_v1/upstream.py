"""Original fixed source and models; qualification hashes no checkpoint or training dataset."""
import json
from pathlib import Path
from bootstrap import identity, inventory, need

PARENT = "82a5a6a41519e2356634ab5581c535e49716730f"
PARENT_FREEZE = "/home/qian-qi/.cache/ndu-image-head-weight-proposal-282018167c22-v1/frozen_v1/SOURCE_FREEZE.json"
PARENT_SHA = "efbfae444f74b1f22197d2e469211c94d023293fa09134dedcc846e0b2e17070"


def upstream(root, bindings, phase):
    parent = Path(PARENT_FREEZE)
    pid = identity(parent)
    need(pid == dict(bytes=8304, sha256=PARENT_SHA), "parent_frozen_source")
    frozen = json.loads(parent.read_bytes())
    need(frozen["schema"] == "hepta.image-bias-proposal.freeze.v1"
         and inventory(parent.parent) == frozen["files"] | {"SOURCE_FREEZE.json": pid},
         "complete_original_source_tree")
    mapping = json.loads((root / "MECHANICAL_REFERENCES.json").read_bytes())
    need(mapping["schema"] == "hepta.root-law-bias.mechanical.v1"
         and mapping["parent_commit"] == PARENT and mapping["parent_freeze_sha256"] == PARENT_SHA,
         "mechanical_reference_contract")
    observed = {}
    for name, row in mapping["files"].items():
        original = Path(row["path"])
        need(original.is_relative_to(parent.parent), "mechanical_parent_scope")
        pin = {k: row[k] for k in ("bytes", "sha256")}
        need(frozen["files"][str(original.relative_to(parent.parent))] == pin
             and identity(original) == pin and identity(root / name) == pin, "unchanged_reference:" + name)
        observed[name] = dict(original=row, actual=pin)
    need(identity(root / "SOURCE_BINDINGS.json") == frozen["files"]["SOURCE_BINDINGS.json"]
         and bindings["schema"] == "hepta.image-bias-proposal.sources.v1"
         and bindings["scope"]["actor_role"] == "original_STEP600_no_scalar_c"
         and bindings["scope"]["unexposed_holdout_pins"] == [], "unchanged_original_model_pins")
    pins = {"data": bindings["data"]}
    need(set(bindings["models"]) == {"7103", "8207", "9301"}, "three_original_seeds")
    for seed, members in bindings["models"].items():
        need(set(members) == {"actor", "generator", "checkpoint"}, "three_model_file_roles")
        pins.update({seed + "/" + name: row for name, row in members.items()})
    actual_inputs = {}
    if phase == "science":
        for name, pin in pins.items():
            found = identity(Path(pin["path"]))
            need(found == {k: pin[k] for k in ("bytes", "sha256")}, "retained_training_input:" + name)
            actual_inputs[name] = dict(path=pin["path"], **found)
        need(len(actual_inputs) == 10, "ten_original_inputs")
    else:
        need(phase == "qualification", "fixed_upstream_phase")
    need(identity(parent) == pid, "unchanged_parent_freeze")
    return dict(parent_source_freeze=pid, mechanical_sources=observed,
                actual_training_inputs=actual_inputs, phase=phase,
                training_inputs_consumed=phase == "science")
