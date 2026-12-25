"""Stdlib provenance of unchanged producer source and all fixed input roles; no array decoding."""
import json
from pathlib import Path
from bootstrap import identity, inventory, need

PARENT = "8b38f606ac57d838c4e7658a47cf0aa11fe87aab"


def upstream(root, bindings):
    need(bindings["schema"] == "hepta.usps.root-law-retest-inputs.v1" and bindings["seeds"] == [7103, 8207, 9301]
         and bindings["producer_source_publication"] == PARENT, "fixed_original_producer")
    scope = bindings["scope"]
    need(scope["evaluation_role"] == "fixed_external_distribution_retest"
         and scope["official_test_domain_previously_exposed"] is True
         and scope["real_holdout_qualified"] is False
         and scope["candidate_fit_or_selection_on_this_data"] is False
         and scope["planned_only"] is False, "explicit_exposed_domain_scope")
    pin = bindings["producer_source_freeze"]
    parent = Path(pin["path"]).parent
    fid = identity(parent / "SOURCE_FREEZE.json")
    need(fid == {k: pin[k] for k in ("bytes", "sha256")}, "original_producer_freeze")
    frozen = json.loads((parent / "SOURCE_FREEZE.json").read_bytes())
    need(frozen["schema"] == "hepta.root-law-bias.freeze.v1"
         and frozen["locations"]["frozen_root"] == str(parent)
         and inventory(parent) == frozen["files"] | {"SOURCE_FREEZE.json": fid}, "original_producer_closed_tree")
    mapping = json.loads((root / "MECHANICAL_REFERENCES.json").read_bytes())
    need(mapping["schema"] == "hepta.usps.mechanical-references.v1" and mapping["parent_publication"] == PARENT
         and len(mapping["files"]) == 19, "mechanical_source_contract")
    references = {}
    for name, row in mapping["files"].items():
        original, relative = Path(row["path"]), Path(name)
        need(not relative.is_absolute() and ".." not in relative.parts and original == parent / relative,
             "same_parent_member")
        expected = {k: row[k] for k in ("bytes", "sha256")}
        need(frozen["files"][name] == expected and identity(original) == expected
             and identity(root / name) == expected, "mechanical_bytes:" + name)
        references[name] = dict(original=row, actual=expected)
    need(set(bindings["producer_run"]) == {"start", "terminal", "outer_result", "driver_result", "result", "manifest"}
         and set(bindings["models"]) == set(bindings["candidates"]) == {"7103", "8207", "9301"}, "all_input_role_sets")
    pins = {"raw": bindings["raw"], "producer_source_freeze": pin}
    pins.update({"producer/" + k: v for k, v in bindings["producer_run"].items()})
    for tag in ("7103", "8207", "9301"):
        need(set(bindings["models"][tag]) == {"actor", "generator", "checkpoint"}
             and set(bindings["candidates"][tag]) == {"bias", "proposal", "roles"}, "complete_model_and_candidate_roles")
        pins.update({tag + "/model/" + k: v for k, v in bindings["models"][tag].items()})
        pins.update({tag + "/candidate/" + k: v for k, v in bindings["candidates"][tag].items()})
    observed = {}
    for role, row in pins.items():
        need(set(row) == {"path", "bytes", "sha256"} and isinstance(row["path"], str)
             and type(row["bytes"]) is int and row["bytes"] > 0 and isinstance(row["sha256"], str)
             and len(row["sha256"]) == 64, "actual_input_pin_required:" + role)
        actual = identity(Path(row["path"]))
        need(actual == {k: row[k] for k in ("bytes", "sha256")}, "unchanged_input:" + role)
        observed[role] = dict(path=row["path"], **actual)
    need(len(observed) == 26 and observed["raw"]["bytes"] == 1831726 and observed["raw"]["sha256"] ==
         "a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e", "all_fixed_input_roles")
    need(identity(parent / "SOURCE_FREEZE.json") == fid, "stable_parent_source_freeze")
    return dict(parent_source_freeze=fid, references=references, inputs=observed,
                scope="All three retained candidates and original raw archive, hashed without decoding or model execution.")
