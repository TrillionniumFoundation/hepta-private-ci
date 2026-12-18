"""Materialize the integer action gate; no scientific result is evaluated here."""
from pathlib import Path
import json


def param(name, typ):
    return {"name": name, "type": typ}


def op(name, args, output, typ, **attrs):
    return {"op": name, "args": args, "out": [param(output, typ)], "attrs": attrs}


def document():
    params = [param("budget", "i32"), param("remaining_steps", "u32")]
    params += [param("score_" + str(i), "i32") for i in range(5)]
    ops = [op("const", [], "one", "i32", value=1)]
    ops += [op("const", [], "action_" + str(i), "u32", value=i) for i in range(5)]
    ops += [op("const", [], "invalid", "u32", value=(1 << 32) - 1)]
    score, action = "score_0", "action_0"
    for i in range(1, 5):
        choose = "choose_" + str(i)
        next_score, next_action = "best_score_" + str(i), "best_action_" + str(i)
        ops += [op("compare.gt", ["score_" + str(i), score], choose, "bool")]
        ops += [op("select", [choose, "score_" + str(i), score], next_score, "i32")]
        ops += [op("select", [choose, "action_" + str(i), action], next_action, "u32")]
        score, action = next_score, next_action
    ops += [op("compare.eq", ["remaining_steps", "action_0"], "horizon_zero", "bool")]
    ops += [op("select", ["horizon_zero", "action_0", action], "horizon_action", "u32")]
    ops += [op("compare.eq", ["budget", "one"], "emit_only", "bool")]
    ops += [op("select", ["emit_only", "action_0", "horizon_action"], "reserve_action", "u32")]
    ops += [op("compare.lt", ["budget", "one"], "infeasible", "bool")]
    ops += [op("select", ["infeasible", "invalid", "reserve_action"], "answer", "u32")]
    return {
        "schema": "hepta.hia.program.v9",
        "module": "ndu_actor_integer_action_gate",
        "exports": ["select_action"],
        "functions": [{
            "name": "select_action", "params": params, "returns": ["u32"],
            "effects": [], "entry": "entry",
            "blocks": [{"id": "entry", "params": params, "ops": ops,
                        "term": {"op": "ret", "values": ["answer"]}}],
        }],
    }


if __name__ == "__main__":
    destination = Path(__file__).with_name("actor_gate.hepta")
    with destination.open("x") as stream:
        json.dump(document(), stream, indent=2)
        stream.write("\n")
