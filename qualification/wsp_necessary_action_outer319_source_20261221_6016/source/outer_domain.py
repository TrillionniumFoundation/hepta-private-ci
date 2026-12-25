"""A new all-legal-action floor problem, bound to completed saved originals.

No law preparation, Bellman backup, native call, search or candidate selection.
The old catalog domain remains a source identity, not this new problem type.
"""
from dataclasses import dataclass
from types import MappingProxyType
import gzip
import io
import json
from catalog_contracts import need, digest, digest_object

KIND = "fixed_law_all_legal_action_floor_necessary_outer"
CASE = "old33_08_train_07"
N = 319
LAWS = ("independent", "learned")
OLD_KEY = "wsp601614-real-saved-policy-catalog319-dag-qualification-20261221-v3"
OLD_PROTOCOL = "9111334815c7ff315be2b454d3d36d0c698ce3fa34a9df21c59773d7aa4c85b4"
WORLD = "old33_08_train_07_WORLD_RAW.json.gz"
ARMS = ("reference_r3", "native_final", "adam_final")
ORIGINALS = tuple(sorted((WORLD, "ORIGINAL_CASE_SUMMARY.json",
    "ORIGINAL_SELECTED_SUBSET_MANIFEST.json") + tuple(
    arm + suffix for arm in ARMS for suffix in
    ("_ACTIONS.u8", "_independent_VALUES.json.gz", "_learned_VALUES.json.gz"))))
QUALIFIED = (
    "CATALOG_RESULT.json", "CATALOG_ENTRY_RECEIPT.json",
    "CATALOG_PROCESS_RECEIPT.json", "CATALOG_OUTPUT_MANIFEST.json",
    "CATALOG_INPUT_DOMAIN_BINDING.json", "CATALOG_COMMON_SAFE_ACTIONS.json",
    "CATALOG_BASELINE_INDEPENDENT.json", "CATALOG_BASELINE_LEARNED.json")


@dataclass(frozen=True)
class OuterProblem:
    kind: str
    digest: str
    case_id: str
    n: int
    root: int
    world_sha256: str
    world: object
    masks: tuple
    all_legal_actions: tuple
    reference_actions: tuple
    floors: object
    floor_texts: object
    inner_actions: tuple
    source_domain_digest: str
    source_law_identities: object
    input_pins: object
    qualification: object


def decode_object(raw, compressed, budget, maximum=8388608):
    budget.add("json_objects_decoded")
    need(type(raw) is bytes, "immutable whole input")
    if compressed:
        with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
            decoded = stream.read(maximum + 1)
    else:
        decoded = raw
    need(len(decoded) <= maximum, "bounded decoded JSON")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "unique JSON object key")
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("nonfinite JSON constant: " + value)
    value = json.loads(decoded, object_pairs_hook=unique, parse_constant=nonfinite)
    need(type(value) is dict, "complete original object")
    return value


def _pin_matches(actual, declared):
    need(actual["bytes"] == declared["bytes"] and
         actual["sha256"] == declared["sha256"], "same complete byte identity")


def load_problem(raw, pins, contract, budget):
    expected = set(ORIGINALS) | set(QUALIFIED)
    need(len(expected) == 20 and set(raw) == set(pins) == expected,
         "complete twelve original and eight completed qualification inputs")
    need(contract["kind"] == KIND and contract["case_id"] == CASE and
         contract["states"] == N and contract["root"] == 0 and
         tuple(contract["laws"]) == LAWS and
         contract["initial_actions"] == "ALL_TRUE_ORIGINAL_MASK_ENTRIES" and
         contract["floors"] == "ORIGINAL_FULL_R3_VALUES" and
         contract["prior_catalog_key"] == OLD_KEY and
         contract["prior_catalog_protocol_sha256"] == OLD_PROTOCOL,
         "the distinct fixed necessary-outer problem")
    for name in sorted(expected):
        b, p = raw[name], pins[name]
        need(type(b) is bytes and len(b) == p["bytes"] and digest(b) == p["sha256"],
             "whole input bytes: " + name)
        budget.add("input_files_bound")
        budget.add("input_bytes_bound", len(b))
    qualified = {name: decode_object(raw[name], False, budget) for name in QUALIFIED}
    previous = qualified["CATALOG_RESULT.json"]
    entry = qualified["CATALOG_ENTRY_RECEIPT.json"]
    process = qualified["CATALOG_PROCESS_RECEIPT.json"]
    binding = qualified["CATALOG_INPUT_DOMAIN_BINDING.json"]
    common = qualified["CATALOG_COMMON_SAFE_ACTIONS.json"]
    manifest = qualified["CATALOG_OUTPUT_MANIFEST.json"]
    need(all(x["scientific_key"] == OLD_KEY for x in (previous, entry, process)),
         "same actual prior job identity")
    need(previous["status"] == "FINITE_SAVED_CATALOG_DAG_QUALIFIED_AND_SAFE_ACTIONS_EXPORTED"
         and previous["worker_passed"] is True and
         previous["saved_R3_Bellman_equalities_all_verified"] is True and
         previous["safe_action_export_completed"] is True and
         previous["budget"]["counts"]["baseline_equality_checks"] == 2 * N,
         "actual completed saved-baseline qualification")
    need(entry["protocol_sha256"] == process["protocol_sha256"] == OLD_PROTOCOL and
         entry["worker_started"] is True and entry["worker_completed"] is True and
         entry["ending_guards_passed"] is True and entry["exit_code"] == 0 and
         entry["audit"]["denial_count"] == 0 and entry["audit"]["denials"] == [] and
         process["Popen_attempts"] == 1 and process["child_returncode"] == 0 and
         process["child_timeout"] is False and process["launch_error"] is None and
         process["unknown_launch_outcome"] is False and process["overall_passed"] is True and
         process["source_and_input_ending_readback"] is True,
         "actual prior ENTRY and PROCESS complete the worker's pending label")
    need(previous["domain_kind"] == common["domain_kind"] ==
         binding["domain"]["kind"] == "finite_saved_policy_catalog" and
         previous["case_id"] == common["case_id"] == binding["domain"]["case_id"] == CASE and
         previous["states"] == common["states"] == binding["domain"]["states"] == N and
         previous["root"] == common["root"] == binding["domain"]["root"] == 0 and
         previous["domain_digest"] == common["domain_digest"] == binding["domain"]["digest"],
         "same source domain, not a new Q-family claim")
    file_pins = {p["path"]: p for p in manifest["files"]}
    need(len(file_pins) == len(manifest["files"]), "unique prior output names")
    for name, member in (
        ("CATALOG_RESULT.json", "RESULT.json"),
        ("CATALOG_INPUT_DOMAIN_BINDING.json", "INPUT_DOMAIN_BINDING.json"),
        ("CATALOG_COMMON_SAFE_ACTIONS.json", "COMMON_TWO_LAW_SAFE_ACTIONS.json"),
        ("CATALOG_BASELINE_INDEPENDENT.json", "baseline/independent.json"),
        ("CATALOG_BASELINE_LEARNED.json", "baseline/learned.json")):
        _pin_matches(pins[name], file_pins[member])
        budget.add("prior_output_manifest_bindings")
    need(set(binding["inputs"]) == set(ORIGINALS), "complete original source input closure")
    for name in ORIGINALS:
        _pin_matches(pins[name], binding["inputs"][name])
        budget.add("prior_original_input_bindings")

    world = decode_object(raw[WORLD], True, budget)
    need(set(world) == {"masks", "public", "raw_laws", "root", "states"} and
         len(world["states"]) == len(world["masks"]) == N and
         world["root"] == 0 and set(world["raw_laws"]) == set(LAWS),
         "complete original fixed world and two raw laws")
    need(common["world_sha256"] == binding["domain"]["world_digest"] == pins[WORLD]["sha256"],
         "actual world identity")
    masks, allowed = [], []
    for mask in world["masks"]:
        need(type(mask) is list and len(mask) == 6, "six original action positions")
        row = []
        for action, flag in enumerate(mask):
            budget.add("mask_entries_validated")
            need(type(flag) is bool, "literal original mask bit")
            if flag:
                budget.add("all_legal_action_members")
                row.append(action)
        need(row, "nonempty original legal set")
        masks.append(tuple(mask)); allowed.append(tuple(row))
    need(sum(map(len, allowed)) == contract["expected_legal_action_members"] == 1173,
         "entire original legal-action axis, not a sufficient subset")

    summary = decode_object(raw["ORIGINAL_CASE_SUMMARY.json"], False, budget)
    original_manifest = decode_object(raw["ORIGINAL_SELECTED_SUBSET_MANIFEST.json"], False, budget)
    need(summary["detail"]["case_id"] == summary["paired"]["identity"] == CASE and
         summary["detail"]["states"] == N and summary["detail"]["root"] == 0 and
         original_manifest["schema"] == "hepta.rawmass.saved-value-subset-metadata.v1",
         "original producer case identity")
    selected = [x for x in original_manifest["selected"] if x["case_id"] == CASE]
    need(len(selected) == 1, "unique original selected case")
    selected = selected[0]
    need(selected["states"] == N and selected["root"] == 0 and
         selected["ordinal"] == selected["world_index"] == 8 and
         selected["public_id"] == world["public"]["id"], "original full state order")
    original_files = {p["name"]: p for p in original_manifest["files"]}
    need(len(original_files) == len(original_manifest["files"]), "unique original member pins")
    _pin_matches(pins[WORLD], original_files[selected["world_member"]])
    _pin_matches(pins["reference_r3_ACTIONS.u8"], original_files[selected["actions"]["reference_r3"]])
    reference = tuple(raw["reference_r3_ACTIONS.u8"])
    need(len(reference) == N, "complete original R3 policy")
    for s, a in enumerate(reference):
        budget.add("baseline_saved_actions_validated")
        need(a in allowed[s], "baseline action is in the full legal axis")

    floors, texts = {}, {}
    for law in LAWS:
        name = "reference_r3_" + law + "_VALUES.json.gz"
        obj = decode_object(raw[name], True, budget)
        need(set(obj) == {"arm", "case_id", "law", "root", "values_exact"} and
             obj["arm"] == "reference_r3" and obj["case_id"] == CASE and
             obj["law"] == law and obj["root"] == 0 and
             type(obj["values_exact"]) is list and len(obj["values_exact"]) == N,
             "fixed original full floor vector")
        _pin_matches(pins[name], original_files[selected["values"]["reference_r3/" + law]])
        _pin_matches(pins[name], summary["detail"]["value_pins"]["reference_r3/" + law])
        _pin_matches(pins[name], common["baseline_input_pins"][name])
        texts[law] = tuple(obj["values_exact"])
        floors[law] = tuple(budget.parse_saved(v) for v in texts[law])
        old = qualified["CATALOG_BASELINE_" + law.upper() + ".json"]
        need(old["all_equal"] is True and old["law_identity"] == common["law_identities"][law]
             and len(old["rows"]) == N, "same completed original R3 equality rows")
        for s, row in enumerate(old["rows"]):
            budget.add("prior_baseline_saved_record_checks")
            need(row["state"] == s and row["action"] == reference[s] and
                 row["equal"] is True and row["residual_exact"] == "0" and
                 row["saved_exact"] == row["backup_exact"] == texts[law][s],
                 "saved equality text and original floor agree; no new backup")
    need(common["all_state_R3_equalities_verified"] is True and
         common["new_policy_selected"] is False and
         common["checkpoint_realizability_claimed"] is False and len(common["rows"]) == N,
         "complete actual sufficient-set scope")
    inner = []
    for s, row in enumerate(common["rows"]):
        budget.add("prior_safe_state_checks")
        actions = row["safe_actions"]
        need(row["state"] == s and row["reference_action"] == reference[s] and
             type(actions) is list and actions and
             all(type(a) is int for a in actions) and actions == sorted(set(actions)) and
             reference[s] in actions, "ordered complete existing safe set")
        for a in actions:
            budget.add("prior_safe_members_validated")
            need(a in allowed[s], "prior safe action remains originally legal")
        inner.append(tuple(actions))
    need(sum(map(len, inner)) == contract["expected_inner_action_members"] == 403,
         "complete original sufficient-set members")
    _pin_matches(pins["reference_r3_ACTIONS.u8"], common["baseline_input_pins"]["reference_r3_ACTIONS.u8"])
    qualification = {
        "prior_key": OLD_KEY, "prior_protocol_sha256": OLD_PROTOCOL,
        "source_domain_digest": common["domain_digest"],
        "known_reference_feasible": True, "prior_baseline_equalities_recomputed": 0,
        "prior_outputs_replayed_numerically": False,
        "original_R3_model_label": original_manifest["original_models"]["reference_r3"],
        "original_models_reread": False,
        "qualification_pins": {name: {k: pins[name][k] for k in ("bytes", "sha256")}
                               for name in QUALIFIED}}
    payload = {"kind": KIND, "case_id": CASE, "n": N, "root": 0, "laws": LAWS,
               "initial_actions": "ALL_TRUE_ORIGINAL_MASK_ENTRIES",
               "floors": "ORIGINAL_FULL_R3_VALUES",
               "input_pins": {name: {k: pins[name][k] for k in ("bytes", "sha256")}
                              for name in sorted(expected)}}
    return OuterProblem(KIND, digest_object(payload), CASE, N, 0, pins[WORLD]["sha256"],
        MappingProxyType(world), tuple(masks), tuple(allowed), reference,
        MappingProxyType(floors), MappingProxyType(texts), tuple(inner),
        common["domain_digest"], MappingProxyType(dict(common["law_identities"])),
        MappingProxyType(dict(pins)), MappingProxyType(qualification))
