"""Generate a four-action MUNI gate; this file never compiles or runs HIA."""
import json
from pathlib import Path


def param(name, typ):
    return {"name": name, "type": typ}


def op(name, args, output, typ, **attrs):
    return {"op": name, "args": args, "out": [param(output, typ)], "attrs": attrs}


def document():
    params = [param("prefix_step", "i32"), param("budget", "i32"),
              param("horizon", "u32")]
    params += [param("score_" + str(i), "i32") for i in range(4)]
    ops = [op("const", [], "i" + str(n), "i32", value=n)
           for n in (0, 1, 2, 7, 25, 50)]
    ops += [op("const", [], "a" + str(i), "u32", value=i) for i in range(4)]
    ops += [op("const", [], "invalid", "u32", value=(1 << 32) - 1),
            op("const", [], "false", "bool", value=False)]
    for k in (0, 1, 7, 25):
        ops += [op("compare.eq", ["prefix_step", "i" + str(k)],
                   "at_" + str(k), "bool")]
    ops += [
        op("bool.or", ["at_0", "at_1"], "at_01", "bool"),
        op("bool.or", ["at_01", "at_7"], "at_017", "bool"),
        op("bool.or", ["at_017", "at_25"], "prefix_valid", "bool"),
        op("select", ["prefix_valid", "prefix_step", "i0"], "safe_step", "i32"),
        op("int.mul.checked", ["safe_step", "i2"], "inherited_nfe", "i32"),
        op("int.sub.checked", ["i50", "inherited_nfe"], "budget_limit", "i32"),
        op("compare.ge", ["budget", "i0"], "budget_nonnegative", "bool"),
        op("compare.le", ["budget", "budget_limit"], "budget_within_cap", "bool"),
        op("bool.and", ["budget_nonnegative", "budget_within_cap"], "budget_valid", "bool"),
        op("bool.and", ["prefix_valid", "budget_valid"], "state_valid", "bool"),
        op("compare.ge", ["horizon", "a1"], "has_one_decision", "bool"),
        op("compare.ge", ["horizon", "a2"], "has_two_decisions", "bool"),
        op("select", ["at_25", "i0", "i2"], "cost_0", "i32"),
        op("bool.and", ["state_valid", "has_one_decision"], "legal_0", "bool"),
    ]
    for i, target in enumerate((1, 7, 25), 1):
        suffix = str(i)
        target_name = "i" + str(target)
        required_slots = "has_one_decision" if target == 25 else "has_two_decisions"
        ops += [
            op("compare.lt", ["safe_step", target_name], "ahead_" + suffix, "bool"),
            op("select", ["ahead_" + suffix, "safe_step", target_name],
               "from_" + suffix, "i32"),
            op("int.sub.checked", [target_name, "from_" + suffix],
               "delta_" + suffix, "i32"),
            op("int.mul.checked", ["delta_" + suffix, "i2"], "cost_" + suffix, "i32"),
            op("bool.and", ["state_valid", "ahead_" + suffix],
               "progress_legal_" + suffix, "bool"),
            op("bool.and", ["progress_legal_" + suffix, required_slots],
               "legal_" + suffix, "bool"),
        ]
    best_score, best_action, seen = "i0", "invalid", "false"
    for i in range(4):
        suffix = str(i)
        reserve = "i2" if i in (1, 2) else "i0"
        cost, score = "cost_" + suffix, "score_" + suffix
        ops += [
            op("compare.le", [cost, "budget"], "cost_fits_" + suffix, "bool"),
            op("select", ["cost_fits_" + suffix, cost, "i0"],
               "safe_charge_" + suffix, "i32"),
            op("int.sub.checked", ["budget", "safe_charge_" + suffix],
               "room_" + suffix, "i32"),
            op("compare.ge", ["room_" + suffix, reserve], "reserve_fits_" + suffix, "bool"),
            op("bool.and", ["cost_fits_" + suffix, "reserve_fits_" + suffix],
               "affordable_" + suffix, "bool"),
            op("bool.and", ["legal_" + suffix, "affordable_" + suffix],
               "feasible_" + suffix, "bool"),
            op("bool.not", [seen], "none_seen_" + suffix, "bool"),
            op("compare.gt", [score, best_score], "better_" + suffix, "bool"),
            op("bool.or", ["none_seen_" + suffix, "better_" + suffix],
               "preferred_" + suffix, "bool"),
            op("bool.and", ["feasible_" + suffix, "preferred_" + suffix],
               "choose_" + suffix, "bool"),
            op("select", ["choose_" + suffix, score, best_score],
               "best_score_" + suffix, "i32"),
            op("select", ["choose_" + suffix, "a" + suffix, best_action],
               "best_action_" + suffix, "u32"),
            op("bool.or", [seen, "feasible_" + suffix], "seen_" + suffix, "bool"),
        ]
        best_score = "best_score_" + suffix
        best_action = "best_action_" + suffix
        seen = "seen_" + suffix
    return {
        "schema": "hepta.hia.program.v9",
        "module": "muni_dynamic_nfe_action_gate",
        "exports": ["select_muni_action"],
        "functions": [{
            "name": "select_muni_action", "params": params, "returns": ["u32"],
            "effects": ["trap"], "entry": "entry",
            "blocks": [{"id": "entry", "params": params, "ops": ops,
                        "term": {"op": "ret", "values": [best_action]}}],
        }],
    }


def serialize(value, depth=0):
    """Keep each Core instruction and parameter on one reviewable JSON line."""
    inline = isinstance(value, dict) and ("op" in value or set(value) == {"name", "type"})
    scalar_list = isinstance(value, list) and all(not isinstance(v, (dict, list)) for v in value)
    if inline or scalar_list or not isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=True, separators=(", ", ": "))
    pad, child_pad = " " * depth, " " * (depth + 2)
    if isinstance(value, dict):
        rows = [child_pad + json.dumps(key) + ": " + serialize(item, depth + 2)
                for key, item in value.items()]
        return "{\n" + ",\n".join(rows) + "\n" + pad + "}"
    rows = [child_pad + serialize(item, depth + 2) for item in value]
    return "[\n" + ",\n".join(rows) + "\n" + pad + "]"


if __name__ == "__main__":
    target = Path(__file__).with_name("muni_cost_gate.hepta")
    with target.open("x") as stream:
        stream.write(serialize(document()) + "\n")

