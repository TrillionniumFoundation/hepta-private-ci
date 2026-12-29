"""Strict saved rows only; no fixture constructor, model import, or new array."""
import hashlib
import math
import struct
from sp_contract import ALL_PATHS, INTERNAL, PROFILE, TOLERANCE, PRICE
from sp_words import checked_state, history, numerical_key, row, scalar

PARAMETERS = {
    "initial": "17cfc7dcace8a1865f97107bd5f4c5f5dd61838908b7f816cc16b7e5c4a72cdc",
    "final": "5f8e119c73895e25feb6be51d34a601191ba946af34204fadfa53fcc981b991e"}
FIRST_OPERATION = {"initial": 6, "final": 484}

def admit_snapshot(saved, label):
    if (label not in PARAMETERS or saved["schema"] != "hepta.full885.saved-generator-policy-input.v1"
            or saved["label"] != label or saved["parameter_id"] != PARAMETERS[label]
            or saved["source_profile"] != PROFILE
            or saved["original_assessment_first_operation_id"] != FIRST_OPERATION[label]
            or saved["new_counterfactual_solves"] != 0 or saved["new_model_calls"] != 0
            or saved["shared_NN_realizability_proved"] is not False
            or len(saved["contexts"]) != 2):
        raise ValueError("Wrong fixed saved-generator contract")
    contexts = []
    for context_id, raw_context in enumerate(saved["contexts"]):
        if raw_context["context"] != context_id or len(raw_context["nodes"]) != 21:
            raise ValueError("Exactly two ordered contexts with all 21 nodes are required")
        nodes = {}
        for item in raw_context["nodes"]:
            path = history(item["history"])
            if path in nodes or path not in ALL_PATHS or item["depth"] != len(path):
                raise ValueError("Duplicate or unexpected saved node")
            depth = len(path)
            if (item["legal_actions"] != ([0, 1, 2] if depth < 2 else [0])
                    or item["terminal_AB_columns_are_unevaluated_zero_placeholders"] != (depth == 2)
                    or item["work_units"] != 4 + 18 * depth):
                raise ValueError("Legal actions or complete path fee differ")
            state = checked_state(item)
            actor = row(item["actor_features"], (15,), context_id)
            readout = row(item["readout_original"], (8,), context_id)
            outputs = row(item["head_output_original"], (42,), context_id)
            policy = row(item["actor_policy_original"], (3,), context_id)
            logs = row(item["actor_log_policy_original"], (3,), context_id, finite=False)
            if actor[:8] != readout or actor[-2:] != (depth / 2, (39 - 18 * depth) / 40):
                raise ValueError("The original actor information/clock contract differs")
            if depth < 2:
                if (any(not 1 / 16 <= x <= 14 / 16 for x in policy)
                        or abs(math.fsum(policy) - 1) > 2e-13
                        or not all(math.isfinite(x) for x in logs)
                        or any(abs(math.log(x) - y) > TOLERANCE for x, y in zip(policy, logs))):
                    raise ValueError("Original actor floor or log policy differs")
            elif policy != (1., 0., 0.) or logs != (0., -math.inf, -math.inf):
                raise ValueError("The terminal action is forced Emit only")
            gross, = row(item["gross_terminal_ce_original"], (), context_id)
            log_moment, = row(item["terminal_log_moment_original"], (), context_id)
            row(item["component_log_moment_original"], (3,), context_id)
            value, = row(item["original_recursive_value"], (), context_id)
            actions = row(item["original_action_values"], (3,), context_id)
            if (not 0 <= gross <= 1 or abs(gross + log_moment / 4) > TOLERANCE
                    or (depth == 2 and actions[1:] != (0., 0.))):
                raise ValueError("Terminal score or unused placeholder contract differs")
            nodes[path] = {"history": path, "state_words": item["state400_words_le_hex"],
                "state_key": numerical_key(state), "actor_words": item["actor_features"]["words_le_hex"],
                "actor_key": numerical_key(actor), "actor": actor, "readout": readout,
                "head": outputs, "gross": gross, "terminal_log_moment": log_moment,
                "policy": policy, "logs": logs, "policy_words": item["actor_policy_original"]["words_le_hex"],
                "original_value": value, "original_actions": actions, "work": item["work_units"]}
        if set(nodes) != set(ALL_PATHS):
            raise ValueError("The complete saved tree is required")
        encoded = nodes[()]["actor"][8:13]
        if any(node["actor"][8:13] != encoded for node in nodes.values()):
            raise ValueError("Original encoded input is not fixed across its context")
        internal = {}
        for item in raw_context["internal_states"]:
            path = history(item["history"])
            if path not in INTERNAL or path in internal or item["C0_coefficients_original"] is not None:
                raise ValueError("Internal rows must retain original inputs, not invented coefficients")
            features = tuple(scalar(x) for x in item["C0_features_original"])
            if len(features) != 8:
                raise ValueError("Eight original C0 feature words are required")
            raw = struct.pack("<8d", *features)
            if hashlib.sha256(raw).hexdigest() != item["C0_features_row_sha256"]:
                raise ValueError("Original C0 input identity differs")
            signals = {}
            for action in item["actions"]:
                a = action["action"]
                if type(a) is not int or a not in (1, 2) or a in signals:
                    raise ValueError("Exactly two ordered innovation laws are required")
                p, = row(action["probability_plus_original"], (), context_id)
                fee = scalar(action["current_fee_original"])
                if not 0 < p < 1 or fee != 18 * PRICE:
                    raise ValueError("This fixed positive-support cap40 law is required")
                step_value = scalar(action["saved_step_value_original"])
                signals[a] = {"p": p, "fee": fee, "original_value": step_value,
                              "original_step": action["original_actor_dependent_step"]}
            if set(signals) != {1, 2}:
                raise ValueError("Missing saved action law")
            internal[path] = dict(nodes[path], features=features, signals=signals)
        if set(internal) != set(INTERNAL):
            raise ValueError("All five internal histories must be retained")
        contexts.append({"context": context_id, "nodes": nodes,
                         "internal": tuple(internal[p] for p in INTERNAL)})
    if len(saved["original_physical_path_law"]) != 42:
        raise ValueError("Original complete physical path law is absent")
    return {"label": label, "parameter_id": PARAMETERS[label], "contexts": contexts,
            "saved": saved}

def admit_baseline(saved):
    if (saved["deployment_work"] != 3 or saved["baseline_parameter_id"] != PARAMETERS["initial"]
            or saved["baseline_independent_of_final_parameters"] is not True
            or len(saved["values_original"]) != 2):
        raise ValueError("The independently frozen Emit3 must not be replaced")
    values = tuple(row(x, (), i)[0] for i, x in enumerate(saved["values_original"]))
    return {"ce": scalar(saved["ce"]), "ndu": scalar(saved["ce"]),
            "context_values": values, "parameter_id": PARAMETERS["initial"], "work": 3}
