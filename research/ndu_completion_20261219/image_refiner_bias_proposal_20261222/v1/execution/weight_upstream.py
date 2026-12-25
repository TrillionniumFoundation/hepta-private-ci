"""Retained source and ten exact inputs; no old law/reward arrays or scientific imports."""
import json
from pathlib import Path
from bootstrap import identity, inventory, need

PARENT = "a10a55064b6d37ef92f18e2956ec3f0d1670b9f1"


def upstream(root, bindings):
    need(bindings["schema"] == "hepta.image-bias-proposal.sources.v1"
         and bindings["parent_source_publication"] == PARENT
         and bindings["scope"]["actor_role"] == "original_STEP600_no_scalar_c"
         and bindings["scope"]["unexposed_holdout_pins"] == [], "retained_training_scope")
    pin = bindings["parent_source_freeze"]
    path = Path(pin["path"])
    before = identity(path)
    need(before == {k: pin[k] for k in ("bytes", "sha256")}, "parent_source_freeze_bytes")
    previous = json.loads(path.read_bytes())
    need(previous["schema"] == "hepta.rowwise-qplus-bridge.freeze.v1"
         and previous["locations"]["frozen_root"] == str(path.parent)
         and inventory(path.parent) == previous["files"] | {"SOURCE_FREEZE.json": before}
         and identity(path) == before, "retained_parent_source_tree")
    mapping = json.loads((root / "MECHANICAL_REFERENCES.json").read_bytes())
    need(mapping["schema"] == "hepta.image-bias.mechanical-references.v1"
         and mapping["parent_source_publication"] == PARENT and len(mapping["files"]) == 15,
         "declared_mechanical_subset")
    reference_names, references = {}, {}
    for name, row in mapping["files"].items():
        original = Path(row["path"])
        need(original.is_relative_to(path.parent), "mechanical_parent_scope")
        expected = {k: row[k] for k in ("bytes", "sha256")}
        need(previous["files"][str(original.relative_to(path.parent))] == expected
             and identity(original) == expected and identity(root / name) == expected,
             "mechanical_source_bytes:" + name)
        references[name] = dict(original=row, actual=expected)
        need(Path(name).name not in reference_names, "unique_reference_basename")
        reference_names[Path(name).name] = row
    need(all(reference_names[name] == row for name, row in bindings["references"].items()),
         "stage_A_reference_pins_preserved")
    pins = {"data": bindings["data"]}
    need(set(bindings["models"]) == {"7103", "8207", "9301"}, "all_fixed_model_seeds")
    for seed, members in bindings["models"].items():
        need(set(members) == {"actor", "generator", "checkpoint"}, "complete_model_file_roles")
        pins.update({seed + "/" + role: row for role, row in members.items()})
    observed = {}
    for role, row in pins.items():
        actual = identity(Path(row["path"]))
        need(actual == {k: row[k] for k in ("bytes", "sha256")}, "fixed_input:" + role)
        observed[role] = dict(path=row["path"], **actual)
    need(len(observed) == 10, "ten_input_files")
    return dict(parent_source_freeze=before, references=references, inputs=observed,
                scope="Fixed retained bytes; no new training provenance claim or old numerical replay.")
