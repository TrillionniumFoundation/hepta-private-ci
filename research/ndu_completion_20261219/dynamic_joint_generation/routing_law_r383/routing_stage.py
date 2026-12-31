"""SOURCE_ONLY: fixed-component routing law and strict-band stage interface.

The source does not establish external F/H enclosures or a child-policy witness.
It preserves their explicit common target and never evaluates a risk/root/model.
"""
from fractions import Fraction as Q
from routing_polytope import RoutingRefusal, need, rational, add, sub, mul, total

BINDING_FIELDS = (
    "context_id", "state_id", "parameter_generation", "continuation_generation",
    "profile_target", "clock_contract", "cost_contract",
)
MAX_COMPONENT_ATOMS = 16
MAX_TOTAL_ATOMS = 64


def text_key(x):
    need(type(x) is str and 0 < len(x.encode("utf-8")) <= 256,
         "bounded explicit identity")
    return x


def binding(x):
    need(type(x) is dict and set(x) == set(BINDING_FIELDS),
         "complete common node binding")
    return {k: text_key(x[k]) for k in BINDING_FIELDS}


def simplex(p):
    need(type(p) is tuple and 1 <= len(p) <= 4, "one through four routes")
    for x in p:
        need(rational(x) >= 0, "nonnegative routing probability")
    need(total(p) == 1, "exact normalized routing law")
    return p


def band(x):
    need(type(x) is tuple and len(x) == 2, "closed exact interval")
    lo, hi = (rational(v) for v in x)
    need(lo <= hi, "ordered interval")
    return lo, hi


def flatten_components(p, actions, continuations, common_binding, common_rate, journal):
    """Keep (action,outcome,next,cost) together; never average next-state IDs.

    Each action is {id,binding,rate,atoms}; each atom is
    (outcome_id, nominal_probability, next_state_id, event_cost).
    continuations is {binding, values}, with values mapping state ID to a band.
    """
    need(type(journal) is dict and not journal, "fresh caller-retained journal")
    journal.update(status="STARTED", atoms=[], actions_completed=0, first_error=None,
                   risk_calls=0, H_calls=0, model_calls=0, parameter_writes=0)
    try:
        p = simplex(p)
        bind = binding(common_binding)
        rational(common_rate, True)
        need(type(actions) is tuple and len(actions) == len(p), "complete component table")
        need(type(continuations) is dict
             and set(continuations) == {"binding", "values"}
             and binding(continuations["binding"]) == bind,
             "same complete continuation generation")
        values = continuations["values"]
        need(type(values) is dict and 1 <= len(values) <= 256,
             "bounded complete continuation table")
        for key, value in values.items():
            text_key(key)
            band(value)
        identities, declared_atoms, rates = set(), 0, []
        for action in actions:
            need(type(action) is dict
                 and set(action) == {"id", "binding", "rate", "atoms"},
                 "explicit fixed action component")
            key = text_key(action["id"])
            need(key not in identities, "distinct action identity")
            identities.add(key)
            need(binding(action["binding"]) == bind,
                 "same state profile clock cost and continuation")
            rates.append(rational(action["rate"], True))
            atoms = action["atoms"]
            need(type(atoms) is tuple and 1 <= len(atoms) <= MAX_COMPONENT_ATOMS,
                 "bounded finite conditional law")
            declared_atoms += len(atoms)
            need(declared_atoms <= MAX_TOTAL_ATOMS, "complete event-table cap")
            local_ids, weights = set(), []
            for atom in atoms:
                need(type(atom) is tuple and len(atom) == 4,
                     "complete same-event atom")
                outcome, weight, child, cost = atom
                text_key(outcome)
                text_key(child)
                need(outcome not in local_ids, "unique within-action outcome")
                local_ids.add(outcome)
                need(rational(weight, True) > 0,
                     "positive component support; delete zero atoms explicitly")
                need(child in values, "true child present in same continuation table")
                need(rational(cost, True) >= 0, "same-event nonnegative cost")
                weights.append(weight)
            need(total(weights) == 1, "exact normalized fixed component law")
        flattened = []
        for i, (weight, action) in enumerate(zip(p, actions)):
            if weight == 0:
                journal["actions_completed"] += 1
                continue
            for outcome, nominal, child, cost in action["atoms"]:
                probability = mul(weight, nominal)
                lo, hi = band(values[child])
                row = {
                    "action_index": i, "action_id": action["id"],
                    "outcome_id": outcome, "nominal_probability": nominal,
                    "routing_probability": weight, "probability": probability,
                    "next_state_id": child, "event_cost": cost,
                    "payoff_interval": (sub(lo, cost), sub(hi, cost)),
                }
                flattened.append(row)
                journal["atoms"].append(row)
            journal["actions_completed"] += 1
        need(flattened and total(x["probability"] for x in flattened) == 1,
             "complete positive flattened law")
        rate = add(common_rate, total(mul(x, r) for x, r in zip(p, rates)))
        journal.update(
            status="COMPLETE", binding=bind, routing=p,
            zero_weight_actions=tuple(i for i, x in enumerate(p) if x == 0),
            declared_component_atoms=declared_atoms, exact_affine_rate=rate,
            fixed_components_were_not_evaluated_by_this_function=True,
        )
        return {"binding": bind, "atoms": tuple(flattened), "rate": rate,
                "probabilities": tuple(x["probability"] for x in flattened),
                "payoff_intervals": tuple(x["payoff_interval"] for x in flattened),
                "same_event_transition_cost_preserved": True,
                "ordinary_machine_values_are_not_strict_intervals": True}
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise


def select_strict_stage(vertex_result, strict_continue_rows, stop_interval,
                        common_binding, journal):
    """Select a lower-bound witness, conditional on complete valid enclosures.

    The caller proves each lower row uses the same spliceable child policy,
    each upper row encloses optimal continuation, and the whole monotone/H domain.
    """
    need(type(journal) is dict and not journal, "fresh caller-retained journal")
    journal.update(status="STARTED", admitted_rows=[], first_error=None,
                   risk_calls=0, H_calls=0, model_calls=0, parameter_writes=0)
    try:
        bind = binding(common_binding)
        need(type(vertex_result) is dict
             and vertex_result.get("status") in ("COMPLETE_NONEMPTY", "COMPLETE_EMPTY"),
             "complete exact vertex enumeration required")
        vertices = vertex_result.get("vertices")
        need(type(vertices) is tuple and len(vertices) <= 220, "bounded vertex tuple")
        need((vertex_result["status"] == "COMPLETE_NONEMPTY") == bool(vertices),
             "empty/nonempty result consistent")
        if vertices:
            dimension = len(vertices[0])
            for point in vertices:
                simplex(point)
                need(len(point) == dimension, "same routing dimension")
            need(vertices == tuple(sorted(set(vertices))), "unique canonical vertex order")
        need(type(strict_continue_rows) is tuple
             and len(strict_continue_rows) == len(vertices),
             "every vertex has a complete strict row")
        candidates = []
        if stop_interval is not None:
            stop = band(stop_interval)
            candidates.append(("STOP", None, stop))
        for i, (point, row) in enumerate(zip(vertices, strict_continue_rows)):
            need(type(row) is dict and set(row) == {"vertex", "binding", "value_interval"},
                 "strict continue row")
            need(row["vertex"] == point and binding(row["binding"]) == bind,
                 "same vertex and original target binding")
            value = band(row["value_interval"])
            candidates.append(("CONTINUE", i, value))
            journal["admitted_rows"].append(row)
        need(candidates, "no legal STOP or continue action")
        selected = max(range(len(candidates)), key=lambda i: candidates[i][2][0])
        kind, index, chosen_band = candidates[selected]
        lower = chosen_band[0]
        upper = max(value[1] for _, _, value in candidates)
        need(lower <= upper, "conditional optimal band ordered")
        result = {
            "status": "CONDITIONAL_STAGE_BOUNDS",
            "binding": bind, "value_interval": (lower, upper),
            "chosen_kind": kind, "chosen_vertex_index": index,
            "chosen_routing": None if index is None else vertices[index],
            "regret_upper": sub(upper, lower),
            "tie_rule": "STOP first, then lexicographic vertices",
            "external_strict_F_H_and_child_witness_required": True,
            "network_parameter_optimality_claimed": False,
            "model_or_parameter_update_performed": False,
        }
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
