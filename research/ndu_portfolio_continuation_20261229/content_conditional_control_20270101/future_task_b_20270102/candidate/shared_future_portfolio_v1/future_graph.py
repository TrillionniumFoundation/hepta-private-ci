"""New paired-future graph, retaining only the original FrozenGroup TSV carrier."""
import struct

from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup
from shared_capture_conditional_selector_v1.portfolio_catalog import HORIZON, PROFILE, PRICE_SPEC, PaidQuery
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from .future_bank import SCORE_DIGEST, require, tick
from .future_catalog import catalog, catalog_identity
from .future_law import FutureCellLaw, SCALE


def encode_group(query, law, plans, *, source_generation, group_index, group_count, work=None):
    meter = (law.work if type(law) is FutureCellLaw else {}) if work is None else work
    tick(meter, "graph_attempts")
    require(type(query) is PaidQuery and type(law) is FutureCellLaw,
            "new law with original strict paid-query shape")
    query.__post_init__()
    sha(source_generation, "new complete graph/selector source generation")
    require(query.identity() == law.query_identity and
            query.model_family_generation == law.model_family_generation,
            "paid query and conditioned law identity")
    tick(meter, "catalog_builds")
    feasible = catalog(query)
    require(type(group_index) is int and type(group_count) is int and
            group_count == (len(feasible)+4)//5 and 1 <= group_count <= 6 and
            0 <= group_index < group_count, "new six-group maximum and fixed partition")
    expected = feasible[5*group_index:5*(group_index+1)]
    require(type(plans) is list and 1 <= len(plans) <= 5 and
            canonical(plans) == canonical(expected), "exact feasible catalog partition")
    m, n = len(plans), len(law.capture_ids)
    require(1 <= n <= 21, "nonempty capture support")
    layers = (0,) + tuple(k for k in range(1, HORIZON) for _ in plans) + (HORIZON,) * (m*n)
    actions, terminal = [[] for _ in layers], [0]*len(layers)

    def path_state(slot, plan):
        return 0 if slot == 0 else 1+(slot-1)*m+plan

    def leaf(plan, atom):
        return 1+(HORIZON-1)*m+plan*n+atom

    for index, plan in enumerate(plans):
        values = law.terminal_ticks(plan["image_mode"], plan["video_mode"], plan["video"])
        require(len(values) == n, "all paired support atoms retained")
        for atom, value in enumerate(values):
            terminal[leaf(index, atom)] = value
        for slot, step in enumerate(plan["steps"]):
            fee = step["fee_rate_ticks"]
            require(type(fee) is int and 0 <= fee <= 312_500_000,
                    "original native rate cap 1/32, exact declared fee")
            outcomes = (tuple((1, leaf(index, atom)) for atom in range(n))
                        if slot == HORIZON-1 else ((1, path_state(slot+1, index)),))
            actions[path_state(slot, index)].append((fee, outcomes))
    actions = tuple(tuple(row) for row in actions)
    tick(meter, "catalog_builds")
    state_map = dict(schema="hepta.paired-future-plan-map.v1", source_generation=source_generation,
        query=query.identity(), law=law.generation, score_rule_digest=SCORE_DIGEST,
        portfolio_catalog_digest=catalog_identity(), group_index=group_index,
        group_count=group_count, complete_feasible_keys=[p["key"] for p in feasible], plans=plans,
        support_captures=list(law.capture_ids), risk_reveal="terminal after committed generation")
    bindings = (query.objective_digest, query.model_family_generation,
                digest(PRICE_SPEC), digest(state_map))
    words = tuple(struct.pack(">d", x).hex() for x in PROFILE)
    count_a = sum(map(len, actions))
    count_o = sum(len(outcomes) for row in actions for _, outcomes in row)
    records = [["HEPTA_STOCHASTIC_FINITE_NDU_V1"], ["BIND", *bindings], ["PROFILE", *words],
               ["GRAPH", HORIZON+1, len(layers), count_a, count_o, 0, SCALE]]
    for state, (layer, row) in enumerate(zip(layers, actions)):
        records.append(["NODE", state, layer, len(row)])
        if not row:
            records.append(["TERMINAL", state, terminal[state]])
        for order, (fee, outcomes) in enumerate(row):
            records.append(["ACTION", state, order, fee, len(outcomes)])
            records.extend(["OUTCOME", state, order, atom, count, target]
                           for atom, (count, target) in enumerate(outcomes))
    raw = ("\n".join("\t".join(map(str, row)) for row in records)+"\n").encode("ascii")
    require(len(raw) <= 2_097_152 and
            max(layers.count(k) for k in range(HORIZON+1)) <= 128,
            "original bounded TSV and state-width ABI")
    tick(meter, "graph_completed")
    return FrozenGroup(raw, bindings, words, layers, actions, tuple(terminal),
                       tuple(plan["key"] for plan in plans))
