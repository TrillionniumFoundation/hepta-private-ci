"""Bind the actual oldtrain07 saved-policy catalog, not a weight-coordinate family."""
from dataclasses import dataclass
import gzip
import io
import json
from pathlib import PurePosixPath
from types import MappingProxyType
from catalog_contracts import DomainIdentity, need, digest, digest_object
from fixed_law_envelope_core import ActionEnvelope

CASE_ID = "old33_08_train_07"
STATE_COUNT = 319
ROOT = 0
ARMS = ("reference_r3", "native_final", "adam_final")
LAWS = ("independent", "learned")
WORLD_NAME = "old33_08_train_07_WORLD_RAW.json.gz"
NODES = (
    ("catalog_all", None, ARMS),
    ("pair_r3_native", "catalog_all", ("reference_r3", "native_final")),
    ("singleton_r3", "pair_r3_native", ("reference_r3",)),
    ("singleton_native", "pair_r3_native", ("native_final",)),
    ("singleton_adam", "catalog_all", ("adam_final",)),
)


@dataclass(frozen=True)
class SavedCatalog:
    identity: DomainIdentity
    world: object
    policies: object
    saved_values: object
    input_pins: object
    provenance: object


def _json_object(raw, compressed, maximum, budget):
    budget.add("json_objects_decoded")
    need(type(raw) is bytes and type(maximum) is int and maximum > 0,
         "bounded immutable JSON input")
    if compressed:
        with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as source:
            decoded = source.read(maximum + 1)
        need(len(decoded) <= maximum, "decompressed JSON size ceiling")
    else:
        need(len(raw) <= maximum, "JSON size ceiling")
        decoded = raw
    def reject_constant(value):
        raise ValueError("nonfinite JSON constant: " + value)
    obj = json.loads(decoded, parse_constant=reject_constant)
    need(type(obj) is dict, "original JSON object")
    return obj


def _same_pin(local_name, original_pin, pins):
    need(type(original_pin) is dict, "original metadata pin")
    need(original_pin["bytes"] == pins[local_name]["bytes"] and
         original_pin["sha256"] == pins[local_name]["sha256"],
         "original metadata and current full bytes agree: " + local_name)


def load_catalog(raw_inputs, input_pins, contract, budget):
    """All bindings precede any law preparation or value recurrence.

    The six exact value arrays are original independent comparison targets.
    Summary outcome metrics are neither parsed as rationals nor used to choose
    a node, action, budget, or goal. This function does not reread checkpoints.
    """
    expected = {WORLD_NAME, "ORIGINAL_SELECTED_SUBSET_MANIFEST.json",
                "ORIGINAL_CASE_SUMMARY.json"}
    for arm in ARMS:
        expected.add(arm + "_ACTIONS.u8")
        for law in LAWS:
            expected.add(arm + "_" + law + "_VALUES.json.gz")
    need(set(raw_inputs) == set(input_pins) == expected and len(expected) == 12,
         "the complete twelve original inputs")
    need(contract["kind"] == "finite_saved_policy_catalog" and
         contract["case_id"] == CASE_ID and contract["states"] == STATE_COUNT and
         contract["root"] == ROOT and tuple(contract["arms"]) == ARMS and
         tuple(contract["laws"]) == LAWS, "fixed actual catalog contract")
    need(contract["node_tree"] == [
        {"node_id": node, "parent": parent, "members": list(members)}
        for node, parent, members in NODES], "the complete frozen five-node tree")
    for name in sorted(expected):
        pin, raw = input_pins[name], raw_inputs[name]
        need(type(raw) is bytes and len(raw) == pin["bytes"] and
             digest(raw) == pin["sha256"], "actual complete input: " + name)
        budget.add("input_bytes_bound", len(raw))
        budget.add("input_files_bound")
    maximum = contract["max_decoded_json_bytes"]
    world = _json_object(raw_inputs[WORLD_NAME], True, maximum, budget)
    need(set(world) == {"masks", "public", "raw_laws", "root", "states"},
         "complete original raw world schema")
    need(len(world["states"]) == len(world["masks"]) == STATE_COUNT and
         type(world["root"]) is int and world["root"] == ROOT and
         set(world["raw_laws"]) == set(LAWS), "original world/law axes")
    for mask in world["masks"]:
        need(type(mask) is list and len(mask) == 6 and
             all(type(flag) is bool for flag in mask) and any(mask),
             "complete original six-action mask")
    summary = _json_object(raw_inputs["ORIGINAL_CASE_SUMMARY.json"], False,
                           maximum, budget)
    need(set(summary) == {"detail", "paired"}, "complete original case summary")
    detail = summary["detail"]
    need(detail["case_id"] == CASE_ID and detail["states"] == STATE_COUNT and
         detail["root"] == ROOT and detail["cohort"] == "original49" and
         detail["source_group"] == "old33" and detail["stratum"] == "train" and
         detail["world_index"] == 8 and set(detail["arm_order"]) == set(ARMS) and
         summary["paired"]["identity"] == CASE_ID and summary["paired"]["root"] == ROOT,
         "original summary case identity")
    manifest = _json_object(raw_inputs["ORIGINAL_SELECTED_SUBSET_MANIFEST.json"],
                            False, maximum, budget)
    need(manifest["schema"] == "hepta.rawmass.saved-value-subset-metadata.v1",
         "original selected-subset schema")
    selected_rows = [row for row in manifest["selected"] if row["case_id"] == CASE_ID]
    need(len(selected_rows) == 1, "unique original selected case")
    selected = selected_rows[0]
    need(selected["states"] == STATE_COUNT and selected["root"] == ROOT and
         selected["ordinal"] == 8 and selected["source_group"] == "old33" and
         selected["cohort"] == "original49" and selected["world_index"] == 8 and
         selected["public_id"] == world["public"]["id"],
         "same full state axis and original public case")
    original_files = {pin["name"]: pin for pin in manifest["files"]}
    need(len(original_files) == len(manifest["files"]), "unique original member names")
    _same_pin(WORLD_NAME, original_files[selected["world_member"]], input_pins)
    policies = {}
    for arm in ARMS:
        name = arm + "_ACTIONS.u8"
        raw = raw_inputs[name]
        need(len(raw) == STATE_COUNT, "complete original action vector")
        actions = tuple(raw)
        for state, action in enumerate(actions):
            budget.add("saved_actions_validated")
            need(0 <= action < 6 and world["masks"][state][action],
                 "saved policy action is legal")
        if arm in ("reference_r3", "native_final"):
            _same_pin(name, original_files[selected["actions"][arm]], input_pins)
        policies[arm] = actions
    values = {}
    for arm in ARMS:
        for law in LAWS:
            name = arm + "_" + law + "_VALUES.json.gz"
            obj = _json_object(raw_inputs[name], True, maximum, budget)
            need(set(obj) == {"arm", "case_id", "law", "root", "values_exact"} and
                 obj["arm"] == arm and obj["case_id"] == CASE_ID and
                 obj["law"] == law and obj["root"] == ROOT and
                 type(obj["values_exact"]) is list and
                 len(obj["values_exact"]) == STATE_COUNT, "complete original value axis")
            original_pin = detail["value_pins"][arm + "/" + law]
            need(PurePosixPath(original_pin["path"]).name == name,
                 "original result member name")
            _same_pin(name, original_pin, input_pins)
            if arm in ("reference_r3", "native_final"):
                _same_pin(name, original_files[selected["values"][arm + "/" + law]],
                          input_pins)
            values[(arm, law)] = tuple(budget.parse_saved(v) for v in obj["values_exact"])
    identity_payload = {
        "kind": "finite_saved_policy_catalog", "case_id": CASE_ID,
        "states": STATE_COUNT, "root": ROOT, "arms": list(ARMS), "laws": list(LAWS),
        "input_pins": {name: {"bytes": input_pins[name]["bytes"],
                              "sha256": input_pins[name]["sha256"]}
                       for name in sorted(expected)},
        "node_tree": contract["node_tree"],
    }
    identity = DomainIdentity("finite_saved_policy_catalog", digest_object(identity_payload),
                              input_pins[WORLD_NAME]["sha256"], CASE_ID, STATE_COUNT, ROOT)
    identity.validate()
    provenance = {
        "original_model_labels_from_manifest": dict(manifest["original_models"]),
        "original_source_key": manifest["root_source_key"],
        "model_bytes_reread": False,
        "adam_identity_scope": "original producer arm plus whole action/value input pins",
        "numeric_summary_outcomes_used_for_design": False,
        "checkpoint_family_or_F32_rank_claimed": False,
        "original_structural_and_quality_decisions_overwritten": False,
    }
    return SavedCatalog(identity, world, MappingProxyType(policies),
                        MappingProxyType(values), MappingProxyType(input_pins), provenance)


def make_envelopes(catalog, budget):
    envelopes = {}
    for node_id, parent_id, members in NODES:
        allowed = []
        for state in range(catalog.identity.states):
            budget.add("catalog_action_sets_constructed")
            actions = []
            for arm in members:
                budget.add("catalog_member_action_reads")
                actions.append(catalog.policies[arm][state])
            allowed.append(tuple(sorted(set(actions))))
        envelope = ActionEnvelope(catalog.identity, node_id, tuple(members), tuple(allowed))
        if parent_id is not None:
            need(set(members) < set(envelopes[parent_id].members),
                 "strict catalog-member child relation")
        envelopes[node_id] = envelope
    return MappingProxyType(envelopes)
