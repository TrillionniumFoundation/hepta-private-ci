"""Fixed nine-case exact qualification; parent controls its single actual run.

Reference world arithmetic and 27-policy enumeration are independent of the
candidate's bound propagation. No model, numerical integral, root or sampling.
"""
import argparse
import dataclasses
from fractions import Fraction as F
import itertools
import json
from pathlib import Path
import struct
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
import error_bounds as candidate


def typed(value):
    """Lossless value/type encoding; no object-alias identity claim."""
    if type(value) is F:
        return {"type": "Fraction", "numerator": str(value.numerator),
                "denominator": str(value.denominator)}
    if type(value) is float:
        return {"type": "float", "hex": value.hex(),
                "ieee754_be": struct.pack(">d", value).hex()}
    if type(value) is tuple:
        return {"type": "tuple", "items": [typed(x) for x in value]}
    if type(value) is list:
        return {"type": "list", "items": [typed(x) for x in value]}
    if type(value) is dict:
        if not all(type(k) is str for k in value):
            raise TypeError("Only string-keyed retained dictionaries")
        return {"type": "dict", "items": [[k, typed(v)] for k, v in value.items()]}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"type": "dataclass", "class": type(value).__module__+"."+type(value).__name__,
                "fields": [[f.name, typed(getattr(value, f.name))]
                           for f in dataclasses.fields(value)]}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("Unsupported retained value type: "+type(value).__name__)


def write(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def original(path, value):
    write(path, typed(value))


class Calls:
    def __init__(self, out):
        self.out = out
        self.rows = []
        self.roles = {}

    def call(self, label, fn, *args, **kwargs):
        index = len(self.rows)+1
        role = fn.__name__
        request = {"ordinal": index, "label": label, "role": role,
                   "module": fn.__module__, "args": args, "kwargs": kwargs}
        original(self.out/f"CALL_{index:03d}.REQUEST.original.json", request)
        row = {"ordinal": index, "label": label, "role": role}
        try:
            value = fn(*args, **kwargs)
            row.update({"status": "returned", "value": value})
        except Exception as error:
            row.update({"status": "raised", "error_type": type(error).__name__,
                        "message": str(error), "traceback": traceback.format_exc()})
        # Complete returned value or actual exception is persisted before use.
        original(self.out/f"CALL_{index:03d}.RETURN.original.json", row)
        self.rows.append(row)
        self.roles[role] = self.roles.get(role, 0)+1
        return row


def returned(row):
    if row["status"] != "returned":
        raise RuntimeError("Unexpected candidate exception; complete call was retained")
    return row["value"]


def frac(text):
    if type(text) is not str:
        raise TypeError("Protocol rational inputs are explicit strings")
    return F(text)


def parse_world(raw):
    layers = []
    critics = []
    biases = []
    for layer in raw["layers"]:
        action_rows, critic_rows, bias_rows = [], [], []
        for row in layer:
            actions = []
            for a in row["actions"]:
                if a["kind"] == "stop":
                    actions.append({"name": a["name"], "kind": "stop",
                                    "value": frac(a["value"])})
                elif a["kind"] == "continue":
                    actions.append({"name": a["name"], "kind": "continue",
                        "lambda": frac(a["lambda"]),
                        "kernels": tuple(tuple(frac(p) for p in k) for k in a["kernels"]),
                        "payoff": frac(a["payoff"]), "fee": frac(a["fee"])})
                else:
                    raise ValueError("Declared stop or continue only")
            action_rows.append(tuple(actions))
            critic_rows.append(frac(row["critic"]))
            bias_rows.append(tuple(frac(x) for x in row["biases"]))
        layers.append(tuple(action_rows))
        critics.append(tuple(critic_rows))
        biases.append(tuple(bias_rows))
    g = tuple(frac(x) for x in raw["terminal"])
    critics.append(tuple(frac(x) for x in raw["terminal_critic"]))
    return {"layers": tuple(layers), "critic": tuple(critics),
            "biases": tuple(biases), "g": g}


def true_action(action, next_values):
    """Independent defining formula; never calls candidate propagation."""
    if action["kind"] == "stop":
        return action["value"]
    kernel_values = []
    for probability in action["kernels"]:
        if len(probability) != len(next_values) or sum(probability, F()) != 1:
            raise ValueError("Reference probability dimension or mass")
        kernel_values.append(sum((p*v for p, v in zip(probability, next_values)), F()))
    return action["lambda"]*(max(kernel_values)+action["payoff"])-action["fee"]


def lower_tie_argmax(values):
    return max(range(len(values)), key=lambda j: (values[j], -j))


def reference_world(world):
    if tuple(len(x) for x in world["layers"]) != (1, 2):
        raise ValueError("Fixed two-layer, three-decision-state world")
    if any(len(actions) != 3 for layer in world["layers"] for actions in layer):
        raise ValueError("Exactly three actions at each decision state")
    true_values = [None, None, world["g"]]
    bellman_actions = [None, None]
    tables, selected, defects = [None, None], [None, None], [None, None]
    for t in (1, 0):
        true_rows, approx_rows, chosen, delta = [], [], [], []
        for i, actions in enumerate(world["layers"][t]):
            q = tuple(true_action(a, true_values[t+1]) for a in actions)
            qhat = tuple(true_action(a, world["critic"][t+1])+b
                         for a, b in zip(actions, world["biases"][t][i]))
            k = lower_tie_argmax(qhat)
            true_rows.append(q)
            approx_rows.append(qhat)
            chosen.append(k)
            delta.append({"residual": abs(world["critic"][t][i]-max(qhat)),
                          "choice_defect": max(qhat)-qhat[k]})
        bellman_actions[t] = tuple(true_rows)
        true_values[t] = tuple(max(q) for q in true_rows)
        tables[t], selected[t], defects[t] = tuple(approx_rows), tuple(chosen), tuple(delta)
    # Exhaust every deterministic Markov policy, including actions off its root path.
    enumerated = []
    for root_action, state0_action, state1_action in itertools.product(range(3), repeat=3):
        child = tuple(true_action(world["layers"][1][i][a], world["g"])
                      for i, a in enumerate((state0_action, state1_action)))
        value = true_action(world["layers"][0][0][root_action], child)
        enumerated.append({"policy": (root_action, state0_action, state1_action),
                           "child_values": child, "root_value": value})
    policy_values = [None, None, world["g"]]
    for t in (1, 0):
        policy_values[t] = tuple(true_action(actions[selected[t][i]], policy_values[t+1])
                                 for i, actions in enumerate(world["layers"][t]))
    terminal_error = tuple(abs(u-g) for u, g in zip(world["critic"][2], world["g"]))
    return {"bellman_action_values": tuple(bellman_actions),
            "bellman_values": tuple(true_values), "approximate_tables": tuple(tables),
            "selected": tuple(selected), "independent_defects": tuple(defects),
            "policy_values": tuple(policy_values), "enumerated_policies": tuple(enumerated),
            "enumeration_maximum": max(row["root_value"] for row in enumerated),
            "terminal_errors": terminal_error}


def certificate_action(action, bias):
    if action["kind"] == "stop":
        return candidate.Action(action["name"], abs(bias), F(), (), True)
    return candidate.Action(action["name"], abs(bias), action["lambda"],
                            action["kernels"], False)


def uniform_arguments(stages, terminal_error):
    return {"residuals": tuple(max(s.residual for s in layer) for layer in stages),
            "choice_defects": tuple(max(s.choice_defect for s in layer) for layer in stages),
            "operator_errors": tuple(max(a.epsilon for s in layer for a in s.actions)
                                     for layer in stages),
            "sensitivities": tuple(max(a.sensitivity for s in layer for a in s.actions)
                                  for layer in stages),
            "terminal_error": max(terminal_error)}


def case01(spec, calls, cache):
    terminal = tuple(frac(x) for x in spec["terminal_errors"])
    r = calls.call("Q01:no_decision", candidate.backward, (), terminal)
    return {"terminal_errors": terminal, "candidate": r}


def case02(spec, calls, cache):
    args = {k: frac(v) for k, v in spec["arguments"].items()}
    r = calls.call("Q02:fee_after_inverse", candidate.action_error, **args)
    return {"arguments": args, "candidate": r}


def case03(spec, calls, cache):
    values = tuple(frac(v) for v in spec["true_values"])
    qhat = tuple(frac(v) for v in spec["approximate_table"])
    u0, chosen = frac(spec["critic"]), spec["chosen"]
    defect_call = calls.call("Q03:same_table", candidate.same_table_defects, u0, qhat, chosen)
    d = returned(defect_call)
    actions = tuple(candidate.Action("Stop"+str(j), frac(spec["epsilon"]), F(), (), True)
                    for j in range(2))
    stages = ((candidate.State(d["residual"], d["choice_defect"], chosen, actions),),)
    bound = calls.call("Q03:stop_regret", candidate.backward, stages, (F(),))
    return {"true_values": values, "approximate_table": qhat, "critic": u0,
            "chosen": chosen, "true_regret": max(values)-values[chosen],
            "defects": defect_call, "stages": stages, "candidate": bound}


def case04(spec, calls, cache):
    world = parse_world(spec["world"])
    ref = reference_world(world)
    # Full independent oracle is saved before candidate propagation is used.
    original(calls.out/"Q04.REFERENCE.original.json", {"world": world, "reference": ref})
    defects, stages = [], []
    for t, layer in enumerate(world["layers"]):
        layer_rows, layer_defects = [], []
        for i, actions in enumerate(layer):
            r = calls.call(f"Q04:defect:t{t}:s{i}", candidate.same_table_defects,
                           world["critic"][t][i], ref["approximate_tables"][t][i],
                           ref["selected"][t][i])
            d = returned(r)
            aa = tuple(certificate_action(a, b)
                       for a, b in zip(actions, world["biases"][t][i]))
            layer_rows.append(candidate.State(d["residual"], d["choice_defect"],
                                              ref["selected"][t][i], aa))
            layer_defects.append(r)
        stages.append(tuple(layer_rows)); defects.append(tuple(layer_defects))
    stages = tuple(stages)
    b = calls.call("Q04:pointwise", candidate.backward, stages, ref["terminal_errors"])
    args = uniform_arguments(stages, ref["terminal_errors"])
    u = calls.call("Q04:uniform", candidate.uniform_bounds, **args)
    answer = {"world": world, "reference": ref, "defect_calls": tuple(defects),
              "stages": stages, "pointwise": b, "uniform_arguments": args, "uniform": u}
    cache["Q04"] = answer
    return answer


def case05(spec, calls, cache):
    base = cache["Q04"]
    shift = frac(spec["root_critic_shift"])
    old_u = base["world"]["critic"][0][0]
    old_row = base["stages"][0][0]
    r = calls.call("Q05:shifted_same_table", candidate.same_table_defects, old_u+shift,
                   base["reference"]["approximate_tables"][0][0], old_row.chosen)
    d = returned(r)
    new_root = candidate.State(d["residual"], d["choice_defect"],
                               old_row.chosen, old_row.actions)
    stages = ((new_root,), base["stages"][1])
    b = calls.call("Q05:shifted_pointwise", candidate.backward, stages,
                   base["reference"]["terminal_errors"])
    args = uniform_arguments(stages, base["reference"]["terminal_errors"])
    u = calls.call("Q05:shifted_uniform", candidate.uniform_bounds, **args)
    return {"reference_case": "Q04", "shift": shift, "old_root_critic": old_u,
            "new_root_critic": old_u+shift, "same_root_action_table":
                base["reference"]["approximate_tables"][0][0],
            "chosen_unchanged": new_root.chosen == old_row.chosen,
            "actions_unchanged": new_root.actions == old_row.actions,
            "future_stages_unchanged": stages[1] == base["stages"][1],
            "defects": r, "stages": stages, "pointwise": b, "uniform": u,
            "old_pointwise": returned(base["pointwise"]),
            "old_uniform": returned(base["uniform"]),
            "old_residual": old_row.residual, "new_residual": d["residual"],
            "independent_policy_enumeration_repeated": False}


def case06(spec, calls, cache):
    outputs = []
    for name, future_r in (("low", frac(spec["future_residuals"][0])),
                           ("high", frac(spec["future_residuals"][1]))):
        args = {"residuals": (frac(spec["initial_residual"]), future_r),
                "choice_defects": (F(), F()), "operator_errors": (F(), F()),
                "sensitivities": tuple(frac(x) for x in spec["sensitivities"]),
                "terminal_error": F()}
        r = calls.call("Q06:"+name, candidate.uniform_bounds, **args)
        outputs.append({"arguments": args, "candidate": r})
    return {"variants": tuple(outputs)}


def case07(spec, calls, cache):
    action = candidate.Action("only_Stop", frac(spec["epsilon"]), F(), (), True)
    state = candidate.State(frac(spec["residual"]), F(), 0, (action,))
    terminal = (frac(spec["terminal_error"]),)
    r = calls.call("Q07:no_future_after_Stop", candidate.backward, ((state,),), terminal)
    return {"stages": ((state,),), "terminal_errors": terminal, "candidate": r}


def case08(spec, calls, cache):
    refusals = []
    error_args = {"h": F(1), "rho_lower": F(1), "integral_error": 0.1,
                  "payoff_error": F(), "game_error": F(),
                  "true_root_residual": F(), "post_fee_error": F()}
    refusals.append(calls.call("Q08:float_error", candidate.action_error, **error_args))
    bad_mass = candidate.Action("bad_mass", F(), F(1, 2), ((F(1, 2), F(1, 4)),))
    bad_stop = candidate.Action("bad_Stop", F(), F(1, 2), (), True)
    bad_dimension = candidate.Action("bad_dimension", F(), F(1, 2), ((F(1),),))
    for label, action in (("unnormalized_kernel", bad_mass),
                          ("Stop_nonzero_sensitivity", bad_stop),
                          ("kernel_dimension", bad_dimension)):
        row = candidate.State(F(), F(), 0, (action,))
        refusals.append(calls.call("Q08:"+label, candidate.backward,
                                    ((row,),), (F(), F())))
    refusals.append(calls.call("Q08:uniform_length", candidate.uniform_bounds,
        (F(),), (), (F(),), (F(1, 2),), F()))
    refusals.append(calls.call("Q08:lambda_above_one", candidate.uniform_bounds,
        (F(),), (F(),), (F(),), (F(3, 2),), F()))
    return {"requested_refusals": tuple(spec["refusals"]), "actual_calls": tuple(refusals)}


def layout(value):
    if type(value) is F:
        return {"kind": "Fraction"}
    if type(value) in (tuple, list):
        return {"kind": type(value).__name__, "items": [layout(x) for x in value]}
    if type(value) is dict:
        return {"kind": "dict", "items": [[k, layout(v)] for k, v in value.items()]}
    return {"kind": "None" if value is None else type(value).__name__}


def restore_projected(value, shape):
    kind = shape["kind"]
    if kind == "Fraction":
        if (type(value) is not dict or set(value) != {"numerator", "denominator"}
                or type(value["numerator"]) is not str or type(value["denominator"]) is not str):
            raise TypeError("Rational string-pair projection")
        n, d = int(value["numerator"]), int(value["denominator"])
        if d <= 0 or str(n) != value["numerator"] or str(d) != value["denominator"]:
            raise ValueError("Canonical signed integer / positive denominator")
        return F(n, d)
    if kind in ("tuple", "list"):
        if type(value) is not list or len(value) != len(shape["items"]):
            raise TypeError("JSON list plus an independently saved sequence layout")
        items = [restore_projected(v, s) for v, s in zip(value, shape["items"])]
        return tuple(items) if kind == "tuple" else items
    if kind == "dict":
        if type(value) is not dict or set(value) != {k for k, _ in shape["items"]}:
            raise TypeError("Exact string-keyed projection")
        return {k: restore_projected(value[k], s) for k, s in shape["items"]}
    expected = {"str": str, "int": int, "bool": bool, "None": type(None)}[kind]
    if type(value) is not expected:
        raise TypeError("Exact scalar projection type")
    return value


def case09(spec, calls, cache):
    pair = (F(1, 3), F(2, 5))
    fixture = {"negative": F(-7, 12), "tuple_pair": pair, "list_pair": list(pair),
               "nested": ({"zero_fraction": F(), "integer_zero": 0},
                          [True, None, "retained"]),
               "large_rational": F(2**180+1, 2**181+3)}
    shape = layout(fixture)
    original(calls.out/"Q09.FIXTURE.original.json", {"fixture": fixture, "layout": shape})
    r = calls.call("Q09:explicit_projection", candidate.project_exact, fixture)
    projected = returned(r)
    text = json.dumps(projected, sort_keys=True, separators=(",", ":"), allow_nan=False)
    decoded = json.loads(text)
    restored = restore_projected(decoded, shape)
    return {"fixture": fixture, "layout": shape, "candidate": r,
            "json_text": text, "json_decoded": decoded, "restored": restored,
            "tuple_type_requires_external_layout": True,
            "root_source_function_was_not_replaced": True}


def checks_for(name, result, cache):
    checks = []
    def add(label, condition):
        checks.append({"name": name+":"+label, "passed": bool(condition)})
    if name == "Q01":
        r = returned(result["candidate"])
        add("N0", r["horizon"] == 0)
        add("terminal_retained", r["optimal_value_error"] == ((F(2, 5), F(3, 7)),))
        add("direct_zero", r["policy_regret_direct"] == ((F(), F()),))
        add("symmetric_is_only_loose_envelope",
            r["policy_regret_symmetric"] == ((F(4, 5), F(6, 7)),))
    elif name == "Q02":
        r = returned(result["candidate"])
        add("score_sum", r["score_error"] == F(1, 5))
        add("lambda", r["continuation_lipschitz"] == F(1, 2))
        add("fee_unattenuated", r["post_fee_error"] == F(3, 100))
        add("total", r["total_value_error"] == F(13, 100))
    elif name == "Q03":
        d, r = returned(result["defects"]), returned(result["candidate"])
        add("root_residual_seven", d["residual"] == 7 and d["choice_defect"] == 0)
        add("true_regret", result["true_regret"] == F(1, 5))
        add("tight_and_attained", r["policy_regret_direct"][0][0] == result["true_regret"])
        add("symmetric_distinct", r["policy_regret_symmetric"][0][0] == F(71, 5))
    elif name == "Q04":
        ref = result["reference"]
        p, u = returned(result["pointwise"]), returned(result["uniform"])
        enumeration = ref["enumerated_policies"]
        add("27_distinct_policies", len(enumeration) == 27
            and len({row["policy"] for row in enumeration}) == 27)
        add("exact_root_Bellman", ref["bellman_values"][0] == (F(689, 2000),))
        add("enumeration_matches_Bellman", ref["enumeration_maximum"] == ref["bellman_values"][0][0])
        add("exact_children", ref["bellman_values"][1] == (F(11, 50), F(81, 200)))
        add("all_approximate_table_words", ref["approximate_tables"] == (
            ((F(57, 200), F(13, 50), F(11, 40)),),
            ((F(43, 200), F(113, 800), F(409, 2000)),
             (F(8, 25), F(641, 1600), F(57, 200)))))
        add("fixed_lower_index_choice", ref["selected"] == ((0,), (0, 1)))
        add("selected_root_Stop", ref["policy_values"][0] == (F(3, 10),))
        add("true_regret", ref["bellman_values"][0][0]-ref["policy_values"][0][0] == F(89, 2000))
        for t, layer in enumerate(result["defect_calls"]):
            for i, call in enumerate(layer):
                d = returned(call)
                add(f"independent_defect_t{t}_s{i}",
                    d["residual"] == ref["independent_defects"][t][i]["residual"]
                    and d["choice_defect"] == ref["independent_defects"][t][i]["choice_defect"])
        add("independent_exact_optimal_envelopes", p["optimal_value_error"] == (
            (F(1617, 3200),), (F(7, 100), F(5, 64)), (F(1, 50), F(3, 100))))
        add("independent_exact_policy_envelopes", p["policy_value_error"] == (
            (F(43, 100),), (F(1, 25), F(31, 400)), (F(1, 50), F(3, 100))))
        add("independent_exact_direct", p["policy_regret_direct"] == (
            (F(337, 3200),), (F(1, 25), F(87, 1600)), (F(), F())))
        add("exact_uniform_direct", u["direct_action_table_loss_bound"] == F(1821, 8000))
        add("exact_uniform_symmetric", u["symmetric_policy_loss_bound"] == F(8461, 8000))
        for t in range(3):
            for i, (optimal, policy, critic) in enumerate(zip(
                    ref["bellman_values"][t], ref["policy_values"][t], result["world"]["critic"][t])):
                add(f"true_value_and_policy_t{t}_s{i}",
                    abs(optimal-critic) <= p["optimal_value_error"][t][i]
                    and abs(policy-critic) <= p["policy_value_error"][t][i])
                add(f"true_regret_bound_t{t}_s{i}",
                    0 <= optimal-policy <= p["policy_regret_direct"][t][i]
                    <= p["policy_regret_symmetric"][t][i])
        add("uniform_covers_selected_policy",
            F(89, 2000) <= u["direct_action_table_loss_bound"])
    elif name == "Q05":
        p, u = returned(result["pointwise"]), returned(result["uniform"])
        oldp, oldu = result["old_pointwise"], result["old_uniform"]
        delta = result["new_residual"]-result["old_residual"]
        add("only_root_critic_changed",
            result["chosen_unchanged"] and result["actions_unchanged"] and result["future_stages_unchanged"])
        add("delta_residual_100", delta == 100)
        add("pointwise_direct_invariant", p["policy_regret_direct"] == oldp["policy_regret_direct"])
        add("symmetric_adds_twice_delta", p["policy_regret_symmetric"][0][0]
            == oldp["policy_regret_symmetric"][0][0]+2*delta)
        add("future_envelopes_unchanged",
            p["optimal_value_error"][1:] == oldp["optimal_value_error"][1:]
            and p["policy_value_error"][1:] == oldp["policy_value_error"][1:])
        add("uniform_direct_invariant",
            u["direct_action_table_loss_bound"] == oldu["direct_action_table_loss_bound"])
        add("uniform_symmetric_adds_twice_delta",
            u["symmetric_policy_loss_bound"] == oldu["symmetric_policy_loss_bound"]+2*delta)
        add("no_second_enumeration", result["independent_policy_enumeration_repeated"] is False)

    elif name == "Q06":
        low, high = (returned(row["candidate"]) for row in result["variants"])
        add("future_low", low["direct_action_table_loss_bound"] == F(1, 10))
        add("future_high", high["direct_action_table_loss_bound"] == F(3, 10))
        add("future_residual_not_deleted", high["direct_action_table_loss_bound"]
            - low["direct_action_table_loss_bound"] == F(1, 5))
        add("initial_residual_removed_only", low["initial_residual_removed"] == 18
            and high["initial_residual_removed"] == 18)
    elif name == "Q07":
        r = returned(result["candidate"])
        add("terminal_1000_retained", r["optimal_value_error"][1] == (F(1000),))
        add("Stop_direct_bound", r["policy_regret_direct"][0] == (F(1, 50),))
        add("symmetric_stop_bound", r["policy_regret_symmetric"][0] == (F(201, 50),))
        add("no_terminal_decision", r["policy_regret_direct"][1] == (F(),))
    elif name == "Q08":
        rows = result["actual_calls"]
        add("six_fixed_refusals", len(rows) == 6)
        for spec, call in zip(result["requested_refusals"], rows):
            add(spec["name"], call["status"] == "raised"
                and call["error_type"] == spec["expected_error"]
                and bool(call["traceback"]))
    elif name == "Q09":
        p, d, fixture = returned(result["candidate"]), result["json_decoded"], result["fixture"]
        add("negative_fraction_exact_strings",
            p["negative"] == {"numerator": "-7", "denominator": "12"})
        add("JSON_roundtrip", d == p)
        add("typed_roundtrip_with_external_layout",
            typed(result["restored"]) == typed(fixture))
        add("original_types_differ", type(fixture["tuple_pair"]) is tuple
            and type(fixture["list_pair"]) is list)
        add("JSON_both_lists", type(d["tuple_pair"]) is list and type(d["list_pair"]) is list)
        add("projection_loses_sequence_kind", d["tuple_pair"] == d["list_pair"])
        add("fraction_zero_not_integer_zero",
            d["nested"][0]["zero_fraction"] == {"numerator": "0", "denominator": "1"}
            and type(d["nested"][0]["integer_zero"]) is int)
        add("large_words_not_float",
            d["large_rational"] == {"numerator": str(2**180+1),
                                    "denominator": str(2**181+3)})
    else:
        raise ValueError("No undeclared case")
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    protocol = json.loads(Path(args.protocol).read_bytes())
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    calls = Calls(out)
    cases = (("Q01", case01), ("Q02", case02), ("Q03", case03),
             ("Q04", case04), ("Q05", case05), ("Q06", case06),
             ("Q07", case07), ("Q08", case08), ("Q09", case09))
    cache, all_checks, finished = {}, [], []
    active = "PROTOCOL"
    try:
        original(out/"ADMITTED_PROTOCOL.original.json", protocol)
        if protocol["case_order"] != [name for name, _ in cases]:
            raise ValueError("The fixed nine-case order cannot change")
        for name, fn in cases:
            active = name
            original(out/f"{name}.INPUT.original.json", protocol["cases"][name])
            answer = fn(protocol["cases"][name], calls, cache)
            # Entire case return precedes every numerical assertion about it.
            original(out/f"{name}.RETURN.original.json", answer)
            checks = checks_for(name, answer, cache)
            write(out/f"{name}.CHECKS.original.json", checks)
            for check in checks:
                all_checks.append(check)
                if not check["passed"]:
                    raise AssertionError(check["name"])
            finished.append(name)
        active = "FINAL_COUNTS"
        counts = {"groups": len(finished), "call_attempts": len(calls.rows),
                  "returned": sum(r["status"] == "returned" for r in calls.rows),
                  "raised": sum(r["status"] == "raised" for r in calls.rows),
                  "roles": calls.roles, "independent_enumeration_runs": 1,
                  "independent_deterministic_policies":
                      len(cache["Q04"]["reference"]["enumerated_policies"])}
        write(out/"COUNTS.original.json", counts)
        final_checks = [
            {"name": "counts:nine_groups", "passed": counts["groups"] == 9},
            {"name": "counts:attempts", "passed": counts["call_attempts"] == protocol["expected_calls"]["attempts"]},
            {"name": "counts:return_and_refusals", "passed":
                (counts["returned"], counts["raised"]) ==
                (protocol["expected_calls"]["returned"], protocol["expected_calls"]["expected_raised"])},
            {"name": "counts:roles", "passed": counts["roles"] == protocol["expected_calls"]["roles"]},
            {"name": "counts:one_27_policy_enumeration", "passed":
                counts["independent_enumeration_runs"] == 1 and
                counts["independent_deterministic_policies"] == 27}]
        write(out/"FINAL_COUNT_CHECKS.original.json", final_checks)
        for check in final_checks:
            all_checks.append(check)
            if not check["passed"]:
                raise AssertionError(check["name"])
        ref = cache["Q04"]["reference"]
        result = {"schema": "ndu.finite-horizon.fixed-nine.qualification.v1",
                  "passed": True, "completed_cases": finished, "counts": counts,
                  "internal_predicates": len(all_checks),
                  "reference_root_optimum": str(ref["bellman_values"][0][0]),
                  "reference_selected_root": str(ref["policy_values"][0][0]),
                  "reference_regret": str(ref["bellman_values"][0][0]-ref["policy_values"][0][0]),
                  "arithmetic": "Exact Fraction; float input exists only for a declared rejection",
                  "models_remote_integrals_roots_samples_targets": 0,
                  "automatic_retuning_or_retries": False,
                  "old_source_only_handoff_rewritten": False,
                  "qualification_scope": "Nine finite cases, not global empirical coverage"}
        write(out/"CHECKS.json", all_checks)
        write(out/"RESULT.json", result)
        print(json.dumps({"passed": True, "cases": 9, "calls": len(calls.rows),
                          "expected_refusals": counts["raised"]}, sort_keys=True))
    except BaseException as error:
        original(out/"FAILED_PREFIX.original.json",
                 {"active_case": active, "completed_cases": tuple(finished),
                  "complete_call_prefix": tuple(calls.rows), "checks": tuple(all_checks),
                  "error_type": type(error).__name__, "message": str(error),
                  "traceback": traceback.format_exc(), "automatic_retry": False})
        raise


if __name__ == "__main__":
    main()





