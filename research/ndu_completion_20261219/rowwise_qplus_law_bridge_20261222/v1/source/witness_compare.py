"""Compare saved directed witnesses with the later audit; no forward or q compiler call."""
import json
import numpy as np
from forward_ledger import need
from directed_path import WITNESSES


def hex_words(value):
    array = np.asarray(value)
    need(array.dtype == np.float64 and np.isfinite(array).all(), "witness_array_words")
    return array.astype("<f8", copy=False).tobytes().hex()


def compare(witness, arrays, row_record, arm):
    need(witness["complete"] and row_record["complete"] and arm in ("baseline", "edited")
         and witness["spec"]["arm"] == arm and witness["spec"]["input_index"] == 0
         and row_record["spec"]["input_index"] == 0
         and witness["spec"]["seed"] == row_record["spec"]["seed"], "matching_witness_role")
    lookup = {(n["family"], n["position"]): n for n in row_record["nodes"]}
    need(len(lookup) == 261, "unique_audit_nodes")
    families = {"p0": ("physical_p0", 0), "pt": ("physical_pt", 0), "pit": ("physical_pit", 0),
                "actor0": (arm + "_actor_0", 0), "actorT": (arm + "_actor_1", 1),
                "actorI": (arm + "_actor_2", 0)}
    route = witness["spec"]["route"]
    expected = WITNESSES[route]
    need(len(witness["nodes"]) == len(expected), "witness_node_count")
    checks = 0
    for observed, (name, choice) in zip(witness["nodes"], expected):
        other = lookup[families[name]]
        need(observed["returned"] and other["returned"] and observed["name"] == name
             and observed["probability_f64_le_hex"] == other["probability_f64_le_hex"]
             and json.dumps(observed["compiled"], sort_keys=True, allow_nan=False)
             == json.dumps(other["compiled"], sort_keys=True, allow_nan=False), "witness_actual_table:" + name)
        table = other["compiled"]
        left = sum(table["counts"][:choice])
        need(observed["selected"] == choice and observed["cell"] == left
             and table["counts"][choice] > 0 and observed["random_draw"] is False, "witness_interval:" + name)
        checks += 2
    layouts = {"actor0": ("0", 0, 0, 0, (False, False), (True, True, True), 5792),
               "actorT": ("1", 1, 0, 1, (True, False), (True, False, True), 9280),
               "actorI": ("2", 0, 1, 0, (False, True), (True, True, False), 11008)}
    actions = {n: a for n, a in expected if n.startswith("actor")}
    need(len(witness["decisions"]) == len(actions), "witness_decision_count")
    for observed in witness["decisions"]:
        name = observed["state"]
        suffix, position, image_index, token, used, legal, spent = layouts[name]
        feature = arrays["feature_" + suffix].reshape(-1, 96)[position]
        family = arm + "_actor_" + suffix
        logits = arrays[family + "_logits"].reshape(-1, 3)[position]
        probability = arrays[family + "_probability"].reshape(-1, 3)[position]
        target = dict(state=name, token=token, used=list(used), legal=list(legal), spent_before=spent,
                      spent_after=spent + 288, feature_f64_le_hex=hex_words(feature),
                      image_before_f64_le_hex=hex_words(arrays["images"][image_index]),
                      logits_f64_le_hex=hex_words(logits), probability_f64_le_hex=hex_words(probability),
                      action=actions[name])
        need(observed == target, "witness_complete_decision:" + name)
        checks += 1
    index = {"STOP": 0, "T": 11, "TI": 111, "I": 210, "IT": 221}[route]
    image = arrays["images"][int(arrays["leaf_image_index"][index])]
    used = {"STOP": [False, False], "T": [True, False], "TI": [True, True],
            "I": [False, True], "IT": [True, True]}[route]
    need(witness["terminal"] == dict(route=route, token=int(arrays["leaf_token"][index]),
         macs=int(arrays["leaf_macs"][index]), used=used, image_f64_le_hex=hex_words(image)), "witness_terminal")
    need(witness["dense"]["binding_restore_observed"] is True
         and row_record["dense"]["binding_restore_observed"] is True, "witness_observer_restored")
    return dict(route=route, arm=arm, node_count=len(expected), decision_count=len(actions),
                checks=checks + 2, all_bytes_equal=True, new_forwards=0, new_q_compiles=0)

