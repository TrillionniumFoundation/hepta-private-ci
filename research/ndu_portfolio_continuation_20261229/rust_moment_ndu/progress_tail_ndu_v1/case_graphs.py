"""Structural fixtures; no scalar reference or native execution on import."""
from portfolio_declarations import PROFILE, digest


def forced(name, horizon, loss, fee, profile):
    nodes = [dict(id=k, layer=k, terminal=-loss, wait_fee=fee, actions=[], padding=False)
             for k in range(horizon+1)]
    return dict(name=name, profile=list(profile), layers=horizon+1, initial=0, nodes=nodes,
        objective=dict(forced_waits=horizon, loss_ticks=loss, fee_ticks=fee), kind="forced",
        full_enumeration=True, prior_budget=None, mandatory_precision=True)


def branches(seed, nonlinear):
    p = [1.0, 1.0, 0.25 if nonlinear else 0.0, 0.1, 4.0, 0.25]
    nodes = [
        dict(id=0, layer=0, terminal=-12_000_000_000-seed*500_000_000, wait_fee=100_000_000,
             actions=[dict(next=1, fee=300_000_000+seed*20_000_000),
                      dict(next=2, fee=200_000_000+seed*10_000_000)]),
        dict(id=1, layer=1, terminal=-9_000_000_000-seed*400_000_000, wait_fee=80_000_000,
             actions=[dict(next=3, fee=200_000_000), dict(next=4, fee=100_000_000)]),
        dict(id=2, layer=1, terminal=-16_000_000_000+seed*200_000_000, wait_fee=60_000_000,
             actions=[dict(next=5, fee=50_000_000)]),
        dict(id=3, layer=2, terminal=-1_000_000_000-seed*100_000_000, wait_fee=0, actions=[]),
        dict(id=4, layer=2, terminal=-6_500_000_000+seed*100_000_000, wait_fee=0, actions=[]),
        dict(id=5, layer=2, terminal=-11_000_000_000+seed*200_000_000, wait_fee=0, actions=[]),
    ]
    for node in nodes:
        node["padding"] = False
    return dict(name=f"branches_{seed}_lambda{int(nonlinear)}", profile=p, layers=3,
        nodes=nodes, initial=0, objective=dict(seed=seed, full_policy_count=18), kind="branches",
        full_enumeration=True, prior_budget=None, mandatory_precision=True)


def small_cases():
    cases = []
    for nonlinear in (False, True):
        p = list(PROFILE); p[2] = 0.005 if nonlinear else 0.0
        for title, loss in (("low", 7_000_000_000), ("high", 40_000_000_000)):
            for n in (0, 1, 2, 8, 20, 39):
                cases.append(forced(f"forced_{title}_n{n}_lambda{int(nonlinear)}",
                                    n, loss, 100_000_000, p))
        cases.extend(branches(seed, nonlinear) for seed in range(4))
        boundary = forced(f"exact_boundary_lambda{int(nonlinear)}", 1, 10_000_000_000,
            2_500_000_000, [1.0, 1.0, 0.25 if nonlinear else 0.0, 0.1, 4.0, 0.25])
        boundary["kind"] = "boundary"; cases.append(boundary)
    prune = forced("strict_nonlinear_tail_pruning", 1, 20_000_000_000, 0,
                   [1.0, 1.0, 0.25, 0.1, 4.0, 0.5])
    prune["nodes"][0]["actions"] = [dict(next=1, fee=0)]
    prune["nodes"][1]["terminal"] = 0; prune["kind"] = "pruning"; cases.append(prune)
    assert len(cases) == 35
    return cases


def reduce_holding(prior, budget, identity):
    """Use old graph metadata only, not old native values, to construct the quotient."""
    old_nodes = {(x["layer"], tuple(x["progress"])): x for x in prior["nodes"]}
    outgoing = {}
    for a in prior["actions"]:
        outgoing.setdefault(a["state_id"], []).append(a)
    horizon = prior["layer_count"]-1
    if horizon != 36 or prior["mac_budget"] != budget:
        raise ValueError("old graph declaration mismatch")
    frontier, levels = {(0, 0, 0)}, []
    for depth in range(horizon+1):
        levels.append(sorted(frontier)); following = set()
        for progress in frontier:
            for a in outgoing.get(old_nodes[(depth, progress)]["id"], []):
                if a["action"] != "wait":
                    after = tuple(prior["nodes"][a["next_state_id"]]["progress"])
                    if sum(after) != depth+1:
                        raise ValueError("old service does not add exactly one phase")
                    following.add(after)
        frontier = following
    ordered = [(k, p) for k, level in enumerate(levels) for p in (level or [None])]
    ids = {(k, p): i for i, (k, p) in enumerate(ordered)}
    nodes = []
    for i, (depth, p) in enumerate(ordered):
        if p is None:
            nodes.append(dict(id=i, layer=depth, terminal=0, wait_fee=0, actions=[],
                              progress=None, padding=True)); continue
        old = old_nodes[(depth, p)]
        terminal = old_nodes[(horizon, p)]["terminal_value_ticks"]
        fees = []
        for slot in range(depth, horizon):
            wait = [a for a in outgoing[old_nodes[(slot, p)]["id"]] if a["action"] == "wait"]
            if len(wait) != 1:
                raise ValueError("WAIT tail is not unique")
            a = wait[0]; after = prior["nodes"][a["next_state_id"]]
            if (after["layer"], tuple(after["progress"])) != (slot+1, p):
                raise ValueError("WAIT changes the progress state")
            if any(a["resource_cost"].values()) or a["owner_operation_cost"] != 1:
                raise ValueError("WAIT resource/quota declaration")
            fees.append(a["fee_ticks"])
        if len(set(fees)) > 1:
            raise ValueError("WAIT fee is not constant on the suffix")
        actions = []
        for a in outgoing.get(old["id"], []):
            if a["action"] != "wait":
                after = tuple(prior["nodes"][a["next_state_id"]]["progress"])
                actions.append(dict(next=ids[(depth+1, after)], fee=a["fee_ticks"], label=a["action"]))
        nodes.append(dict(id=i, layer=depth, terminal=terminal, actions=actions,
            wait_fee=fees[0] if fees else 0, progress=list(p), padding=False))
    return dict(name=f"holding_reduction_{budget}", profile=list(PROFILE), layers=horizon+1,
        nodes=nodes, initial=0, objective=prior["objective"], old_bindings=prior["bindings"],
        source_identity=identity, kind="holding", full_enumeration=False,
        prior_budget=budget, mandatory_precision=True)


def finish(case):
    layers, nodes = case["layers"], case["nodes"]
    sizes = [sum(n["layer"] == k for n in nodes) for k in range(layers)]
    edges = sum(len(n["actions"])+1 for n in nodes if n["layer"] < layers-1)
    reached, pending = set(), [case["initial"]]
    while pending:
        i = pending.pop()
        if i not in reached:
            reached.add(i); pending.extend(a["next"] for a in nodes[i]["actions"])
    if any(nodes[i]["padding"] for i in reached):
        raise ValueError("padding reachable from initial state")
    case["counts"] = dict(states=len(nodes), edges=edges, layer_states=sizes,
        real_service_states=sum(not n["padding"] for n in nodes),
        padding_states=sum(n["padding"] for n in nodes), reachable_states=len(reached),
        naive_real_tail_steps=sum(layers-1-n["layer"] for n in nodes if not n["padding"]),
        naive_padding_tail_steps=sum(layers-1-n["layer"] for n in nodes if n["padding"]))
    old = case.get("old_bindings", {})
    case["bindings"] = [old.get("model_generation", digest({"model":"numerical_only","kind":case["kind"]})),
        digest(nodes), old.get("objective_digest", digest(case["objective"])),
        digest({"name":case["name"],"profile":case["profile"],"source":case.get("source_identity")})]
    if not (layers <= 40 and len(nodes) <= 4096 and max(sizes) <= 128 and min(sizes) > 0 and edges <= 16384):
        raise ValueError("frozen structural cap")
    return case
