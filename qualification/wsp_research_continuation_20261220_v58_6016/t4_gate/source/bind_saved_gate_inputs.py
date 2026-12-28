"""Source-only binding to the completed597 raw inputs and fixed T4 proposal."""
import hashlib
import json

TARGETS = (330, 333, 336, 339)
LOCALS = (11, 14, 17, 20)
KEY = "wsp601614-saved597-representation-merge-geometry-20261220-v2"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bind_saved_inputs(config, checked, charge):
    pins = config["inputs"]
    expected = {"x85", "xbar", "old_labels", "old_result", "old_manifest", "actual_root_tool",
                "actual_root_byte_review", "action_changes", "candidate_actions_iid00", "causal_saved_reading"}
    need(set(pins) == expected, "complete ten input roles")
    raw = {name: checked(pin) for name, pin in pins.items()}
    obj = {name: json.loads(data) for name, data in raw.items()
           if name not in {"x85", "xbar", "candidate_actions_iid00"}}
    old, labels, manifest = obj["old_result"], obj["old_labels"], obj["old_manifest"]
    tool, review = obj["actual_root_tool"], obj["actual_root_byte_review"]
    need(old["key"] == manifest["key"] == KEY and old["passed"] is True and
         old["stage"] == "scientific_body_completed" and old["all_input_pins_unchanged"] is True and
         old["target_rows"] == 9 and old["protected_rows"] == 588 and manifest["passed"] is True,
         "original T9/C588 result remains unchanged")
    need(tool["initial"]["chunk_id"] == "f415a1" and tool["initial"]["session_id"] == 52041 and
         tool["terminal"]["chunk_id"] == "b5602c" and tool["terminal"]["exit_code"] == 0,
         "original unique producer terminal")
    terminal = json.loads(tool["terminal"]["output"])
    need(terminal["key"] == KEY and terminal["passed"] is True and
         {k: terminal["result"][k] for k in ("bytes", "sha256")} == identity(raw["old_result"]),
         "original outer observed result bytes")
    need(review["all_output_pins_passed"] is True and
         review["all597_augmented_rows_match_original_X_bytes"] is True and
         review["new_scientific_diagnostics_or_model_calls"] == 0, "independent byte review scope")
    saved = {r["name"]: r for r in manifest["files"]}
    reviewed = {r["name"]: r for r in review["files"]}
    names = {"x85": "X85.f64le", "xbar": "XBAR86.f64le",
             "old_labels": "FIXED_GATE_LABELS.json", "old_result": "RESULT.json"}
    for role, name in names.items():
        need({k: saved[name][k] for k in ("bytes", "sha256")} == identity(raw[role]) ==
             {k: reviewed[name][k] for k in ("bytes", "sha256")}, "same original full input bytes")
    need(labels["Fresh6_read"] is False and labels["new_values_or_DP"] == 0 and
         labels["target_global_rows"] == [320, 322, 324, 325, 327, 330, 333, 336, 339],
         "old nine negative-value rows preserved")
    row_map = labels["row_map"]
    need(len(row_map) == 597, "complete original row identity")
    for i, row in enumerate(row_map):
        case, local = ("old33_08_train_07", i) if i < 319 else ("exposed128_iid_00", i - 319)
        need(row == {"case_id": case, "global_row": i, "state_index": local}, "original two-world row axis")
        charge("row_identity_checks", 1)
    need(labels["cases"][0]["ordinal"] == 8 and labels["cases"][0]["states"] == 319 and
         labels["cases"][1]["ordinal"] == 49 and labels["cases"][1]["states"] == 278, "fixed exposed worlds")
    changes = obj["action_changes"]["reference_r3"]
    need(type(changes) is list and len(changes) == 12 and len({r[0] for r in changes}) == 12,
         "saved complete R3/e6 difference readout, not local advantage")
    differences = {r[0]: r[1:] for r in changes}
    actions = raw["candidate_actions_iid00"]
    need(len(actions) == 278 and all(a < 6 for a in actions), "complete saved candidate actions")
    for local, global_row in zip(LOCALS, TARGETS):
        need(differences[local] == [1, 2] and actions[local] == 2 and
             row_map[global_row]["state_index"] == local, "four declared direct changes")
    need(obj["causal_saved_reading"]["saved_target_global_rows"] == labels["target_global_rows"] and
         obj["causal_saved_reading"]["target_or_value_calls"] == 0, "readout source scope")
    need(len(raw["x85"]) == 405960 and len(raw["xbar"]) == 410736, "full X85/XBAR byte shapes")
    for i in range(597):
        need(raw["xbar"][i*688:i*688+680] == raw["x85"][i*680:(i+1)*680] and
             raw["xbar"][i*688+680:(i+1)*688] == bytes.fromhex("000000000000f03f"),
             "same85 raw words plus literal +1")
        charge("XBAR_X85_row_byte_checks", 1)
    return raw["xbar"], {
        "schema": "hepta.gate4.fixed-saved-input-binding.v1", "inputs": pins, "prior_key": KEY,
        "targets": list(TARGETS), "target_local_rows": list(LOCALS),
        "protected": [i for i in range(597) if i not in TARGETS], "protected_count": 593,
        "old_targets_preserved": labels["target_global_rows"], "old_protected_count_preserved": 588,
        "T4_is_a_new_separation_diagnostic_not_complete_causal_localization": True,
        "other_eight_action_changes_are_not_declared_beneficial": True,
        "new_Actor_H_public_features_DP_or_model_calls": 0}

