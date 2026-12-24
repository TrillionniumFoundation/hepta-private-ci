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
    epoch=json.loads((root/"execution/EPOCH_BINDINGS.json").read_bytes())
    need(epoch["schema"]=="hepta.e96.explicit-physical-epoch-binding.v1"
         and epoch["actual"] is True
         and epoch["epoch_source_manifest"]==dict(bytes=987,
             sha256="4463d4d1b3f53ac05c7b71fb767b550d0c371b78cd1a0a5417ca96d9ae82bf1b"),
         "new_runtime_epoch_identity_not_original_mechanical_bytes")
    changed={"execution/RUNTIME.json":epoch["files"]["RUNTIME_EPOCH.json"],
        "execution/runtime_extra.py":dict(bytes=2989,
            sha256="6d8e3f0a258973410982161796dd95cc266934e473061ef33d77ebde9f2d604c")}
    need(len(mapping["files"])==24 and set(changed)<=set(mapping["files"]),
         "all_24_historical_relations_two_explicit_epoch_replacements")
    observed,historical,new_epoch={},{},{}
    for name, row in mapping["files"].items():
        original = Path(row["path"])
        need(original.is_relative_to(parent.parent), "mechanical_parent_scope")
        pin = {k: row[k] for k in ("bytes", "sha256")}
        need(frozen["files"][str(original.relative_to(parent.parent))] == pin
             and identity(original) == pin,"historical_reference:" + name)
        historical[name]=dict(original=row,identity=pin)
        actual=identity(root/name)
        if name in changed:
            need(actual==changed[name],"explicit_new_epoch_reference:" + name)
            new_epoch[name]=dict(original_identity=pin,actual=actual,
                original_bytes_reused=False)
        else:
            need(actual==pin,"unchanged_reference:" + name)
            observed[name]=dict(original=row,actual=pin)
    need(len(observed)==22 and set(new_epoch)==set(changed),"exact_22_plus_2_runtime_boundary")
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
    return dict(parent_source_freeze=pid,mechanical_sources=observed,
                historical_mechanical_sources=historical,new_epoch_sources=new_epoch,
                historical_relations=24,unchanged_mechanical_sources=22,new_epoch_sources_count=2,
                actual_training_inputs=actual_inputs, phase=phase,
                training_inputs_consumed=phase == "science")
