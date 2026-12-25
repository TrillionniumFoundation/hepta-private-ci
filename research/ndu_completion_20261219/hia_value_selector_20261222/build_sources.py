"""Build an explicit HIA scalar selector and an independent 720-case workload."""
import json
from pathlib import Path

U32 = (1 << 32)-1
U64 = (1 << 64)-1


def reference(eligible, incumbent, q0, q1, q2, margin):
    if not (1 <= eligible <= 7 and 0 <= incumbent <= 2
            and eligible & (1 << incumbent)):
        return U32
    values = (q0, q1, q2)
    admitted = [i for i in range(3) if eligible & (1 << i)]
    best = max(admitted, key=lambda i: (values[i], i == incumbent, -i))
    return best if values[best]-values[incumbent] >= margin else incumbent


def build():
    params = [dict(name=n, type=t) for n, t in
              (("eligible", "u32"), ("incumbent", "u32"), ("q0", "u64"),
               ("q1", "u64"), ("q2", "u64"), ("margin", "u64"))]
    ops = []
    def emit(name, op, args, typ="bool", attrs=None):
        ops.append(dict(op=op, args=args, out=[dict(name=name, type=typ)],
                        attrs={} if attrs is None else attrs))
        return name
    for name, value in (("zero", 0), ("one", 1), ("two", 2),
                        ("four", 4), ("seven", 7), ("invalid", U32)):
        emit(name, "const", [], "u32", dict(value=value))
    emit("is_zero", "compare.eq", ["incumbent", "zero"])
    emit("is_one", "compare.eq", ["incumbent", "one"])
    emit("later_bit", "select", ["is_one", "two", "four"], "u32")
    emit("baseline_bit", "select", ["is_zero", "one", "later_bit"], "u32")
    emit("later_score", "select", ["is_one", "q1", "q2"], "u64")
    emit("baseline_score", "select", ["is_zero", "q0", "later_score"], "u64")
    emit("mask_in_range", "compare.le", ["eligible", "seven"])
    emit("baseline_in_range", "compare.le", ["incumbent", "two"])
    emit("baseline_bits", "bit.and", ["eligible", "baseline_bit"], "u32")
    emit("baseline_admitted", "compare.ne", ["baseline_bits", "zero"])
    emit("valid_range", "bool.and", ["mask_in_range", "baseline_in_range"])
    emit("valid", "bool.and", ["valid_range", "baseline_admitted"])
    best_score, best_index = "baseline_score", "incumbent"
    for i, bit in enumerate(("one", "two", "four")):
        idx = ("zero", "one", "two")[i]
        emit("bits_"+str(i), "bit.and", ["eligible", bit], "u32")
        emit("allowed_"+str(i), "compare.ne", ["bits_"+str(i), "zero"])
        emit("greater_"+str(i), "compare.gt", ["q"+str(i), best_score])
        emit("replace_"+str(i), "bool.and", ["allowed_"+str(i), "greater_"+str(i)])
        best_score = emit("best_score_"+str(i), "select",
                          ["replace_"+str(i), "q"+str(i), best_score], "u64")
        best_index = emit("best_index_"+str(i), "select",
                          ["replace_"+str(i), idx, best_index], "u32")
    # For every ABI input, even an invalid one, the running score starts at
    # baseline_score and only increases. This checked subtraction cannot wrap.
    emit("improvement", "int.sub.checked", [best_score, "baseline_score"], "u64")
    emit("margin_met", "compare.ge", ["improvement", "margin"])
    emit("gated", "select", ["margin_met", best_index, "incumbent"], "u32")
    emit("answer", "select", ["valid", "gated", "invalid"], "u32")
    function = dict(name="value_select", params=params, returns=["u32"],
                    effects=["trap"], entry="entry",
                    blocks=[dict(id="entry", params=params, ops=ops,
                                 term=dict(op="ret", values=["answer"]))])
    core = dict(schema="hepta.hia.program.v6", module="ndu_value_selector_v1",
                exports=["value_select"], functions=[function])
    triples = ((0, 0, 0), (U64, U64, U64), (0, 1, 2), (2, 1, 0),
               (U64, 0, U64-1), ((1 << 63)-1, 1 << 63, 0),
               (1 << 63, (1 << 63)-1, U64), (U64-2, U64-1, U64))
    margins = (0, 1, 2, U64)
    cases = []
    def case(*args):
        cases.append(dict(function="value_select", arguments=list(args),
                          expected=dict(status="returned", values=[reference(*args)])))
    for mask in range(1, 8):
        for incumbent in range(3):
            for scores in triples:
                for margin in margins:
                    case(mask, incumbent, *scores, margin)
    invalid = ((0, 0), (0, 1), (0, 2), (8, 0), (8, 1), (8, 2),
               (U32, 0), (U32, 1), (U32, 2), (7, 3), (7, U32), (1, U32))
    for mask, incumbent in invalid:
        for margin in margins:
            case(mask, incumbent, U64, 0, U64, margin)
    assert len(ops) == 40 and len(cases) == 720
    return core, dict(schema="hepta.hia.agent.workload.v1", cases=cases,
                      repetitions=1, warmup_iterations=0)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    core, workload = build()
    objects = {
        "value_selector.hia.json": core,
        "WORKLOAD.json": workload,
        "OBJECTIVE.json": dict(schema="hepta.hia.agent.objective.v1",
                              metric="artifact_bytes",
                              required_claims=["core_admission", "encoding_check",
                                               "lowering_refinement"],
                              allow_unchanged=True, min_improvement_ratio=0,
                              require_net_benefit=False),
        "COST_POLICY.json": dict(schema="hepta.hia.agent.cost-policy.v1",
                                external_costs=dict(model_tokens=None, model_wall_ns=None,
                                                    discovery_wall_ns=None),
                                external_costs_complete=False, expected_invocations="0"),
    }
    for name, value in objects.items():
        with (root/name).open("x") as stream:
            stream.write(json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n")
    print(json.dumps(dict(operations=len(core["functions"][0]["blocks"][0]["ops"]),
                          cases=len(workload["cases"]), native_invocations=0)))

