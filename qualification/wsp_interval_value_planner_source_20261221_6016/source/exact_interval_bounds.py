"""SOURCE ONLY. Exact min/max DAG relaxation over native endpoint actions.

No policy is assembled from the relaxed maximizing actions. Every law stays
separate; a joint weight need not realize the separate upper-bound choices.
"""
from dataclasses import dataclass
from fractions import Fraction as F

import frozen_value_core as core
from planner_contracts import need, BudgetStop


@dataclass(frozen=True)
class LawBounds:
    context_digest: str
    coordinate: int
    lower_rank: int
    upper_rank: int
    world_id: str
    law_id: str
    prepared_sha256: str
    allowed: tuple
    lower: tuple
    upper: tuple
    reverse_allowed: tuple
    artifact: object


def endpoint_action_sets(context, family, lower, upper, meter):
    need(0 <= family.coordinate < 147, "Q-only one-changing-score theorem")
    worlds = tuple(w.world_id for w in context.worlds)
    need(tuple(k for k,_ in lower.actions) == worlds == tuple(k for k,_ in upper.actions),
         "complete ordered worlds in both qualified endpoints")
    out = {}
    for w,(_,a),(_,b) in zip(context.worlds,lower.actions,upper.actions):
        need(len(a) == len(b) == len(w.masks), "complete state-axis coverage")
        rows = []
        for i,(x,y) in enumerate(zip(a,b)):
            meter.take("endpoint_action_pair_checks")
            need(type(x) is int and type(y) is int and 0 <= x < 6 and 0 <= y < 6 and
                 w.masks[i][x] and w.masks[i][y], "both endpoint actions legal")
            rows.append(tuple(sorted({x,y})))
        out[w.world_id] = tuple(rows)
    return out


def reverse_allowed_graph(law, allowed, meter):
    """All positive edges of ALL parent-allowed actions, not one policy."""
    n = law["n"]
    need(len(allowed) == n, "all states in action-set graph")
    parents = [set() for _ in range(n)]
    for i,actions in enumerate(allowed):
        need(type(actions) is tuple and 1 <= len(actions) <= 2 and
             tuple(sorted(set(actions))) == actions, "nonempty Q endpoint action set")
        for a in actions:
            need(type(a) is int and 0 <= a < 6 and law["masks"][i][a], "allowed action legal")
            meter.take("allowed_graph_action_rows")
            row = law["edges"][i][a]
            if row is None:
                need(a in core.TERMINAL, "only original terminal has no continuation row")
                continue
            for p,ch,_ in row:
                meter.take("allowed_graph_edge_visits")
                need(type(p) is F and p >= 0 and i < ch < n, "positive-coefficient DAG domain")
                if p > 0: parents[ch].add(i)
    return tuple(tuple(sorted(xs)) for xs in parents)


def parent_ancestor_closure(parent, changed, meter):
    """Copies only indices. Parent cache never mutates during child updates."""
    marked = set(changed)
    todo = sorted(marked,reverse=True)
    while todo:
        node = todo.pop()
        meter.take("ancestor_nodes_visited")
        for predecessor in parent.reverse_allowed[node]:
            meter.take("ancestor_edges_visited")
            if predecessor not in marked:
                marked.add(predecessor)
                todo.append(predecessor)
    return tuple(sorted(marked,reverse=True))


def original_backup(law, scratch_actions, state, action, values, meter):
    """Calls unchanged b98f _row, including its p/row_mass normalization.
    Its input law was prepared by unchanged b98f prepare_law.
    """
    scratch_actions[state] = action
    row = law["edges"][state][action]
    meter.take("bound_backup_intents")
    if row is not None:
        terms = len(row)
        need(1 <= terms <= 64, "original finite edge cap")
        for p,ch,fee in row:
            meter.fraction(p); meter.fraction(fee); meter.fraction(values[ch])
        # Operand numerators/denominators <=B bits. A p*(v-fee) term has
        # numerator <=3B+1 and denominator <=3B bits. An unreduced sum of
        # m terms fits below 3Bm+ceil(log2(m))+2 bits. This is a sufficient
        # allocation bound, not a speed estimate or arbitrary-precision cap.
        B = meter.limits.fraction_bits
        sufficient = 3*B*terms + terms.bit_length() + 2
        if sufficient > meter.limits.row_intermediate_bits:
            raise BudgetStop("frozen per-row intermediate rational size insufficient")
        meter.take("bound_backup_edge_terms",terms)
    result = meter.fraction(core._row(law,scratch_actions,state,values))
    meter.take("bound_backup_returns")
    return result


def bound_law(context, family, lo, hi, prepared, allowed, parent, meter, journal):
    law, n = prepared.core, prepared.core["n"]
    need(family.lower_rank <= lo <= hi <= family.upper_rank, "node within original feasible family")
    meter.take("law_bound_intents")
    journal.event({"stage":"law_interval_bound","phase":"ENTER","coordinate":family.coordinate,
                   "ranks":[lo,hi],"world":prepared.world_id,"law":prepared.law_id,
                   "prepared_sha256":prepared.preparation_record.sha256,
                   "incremental":parent is not None})
    changed = tuple(range(n))
    if parent is None:
        lower, upper = [F(0)]*n, [F(0)]*n
        update = tuple(range(n-1,-1,-1))
    else:
        need(parent.context_digest == context.context_digest and parent.coordinate == family.coordinate and
             parent.world_id == prepared.world_id and parent.law_id == prepared.law_id and
             parent.prepared_sha256 == prepared.preparation_record.sha256 and
             parent.lower_rank <= lo <= hi <= parent.upper_rank,
             "same family/world/law/preparation parent, proper child interval")
        need(len(parent.allowed) == len(allowed) == n, "complete parent/child axes")
        changed = []
        for i,(old,new) in enumerate(zip(parent.allowed,allowed)):
            meter.take("child_action_subset_checks")
            need(set(new) <= set(old), "child actions must be a subset; violated theorem premise")
            if old != new: changed.append(i)
        changed = tuple(changed)
        update = parent_ancestor_closure(parent,changed,meter)
        lower, upper = list(parent.lower),list(parent.upper)
    scratch = [0]*n
    for state in update:  # reverse original topological order, never a cyclic Reset
        lows, highs = [], []
        for action in allowed[state]:
            lows.append(original_backup(law,scratch,state,action,lower,meter))
            highs.append(original_backup(law,scratch,state,action,upper,meter))
        lower[state],upper[state] = min(lows),max(highs)
        meter.take("interval_state_updates")
        need(lower[state] <= upper[state], "exact lower/upper order")
        if parent is not None:
            need(parent.lower[state] <= lower[state] <= upper[state] <= parent.upper[state],
                 "exact child enclosure monotonicity")
    # Rebuild the graph for this node's descendants. When no actions changed,
    # reuse the same immutable graph. No independent baseline DP is added.
    reverse = (parent.reverse_allowed if parent is not None and not changed else
               reverse_allowed_graph(law,allowed,meter))
    record = {"schema":"hepta-exact-interval-law-bounds-v1","context_digest":context.context_digest,
              "coordinate":family.coordinate,"ranks":[lo,hi],"world":prepared.world_id,
              "law":prepared.law_id,"raw_world_sha256":prepared.raw_world.sha256,
              "prepared_sha256":prepared.preparation_record.sha256,
              "parent_artifact_sha256":None if parent is None else parent.artifact.sha256,
              "allowed_actions":allowed,"changed_states":changed,"recomputed_states_reverse":update,
              "lower_exact":[str(x) for x in lower],"upper_exact":[str(x) for x in upper],
              "reverse_positive_allowed_graph":reverse,
              "relaxed_policy_is_not_a_candidate":True}
    name = "nodes/"+str(family.coordinate)+"/"+str(lo)+"_"+str(hi)+"/"+prepared.world_id+"_"+prepared.law_id+".json"
    artifact = journal.save(name,record)
    result = LawBounds(context.context_digest,family.coordinate,lo,hi,prepared.world_id,
                       prepared.law_id,prepared.preparation_record.sha256,allowed,
                       tuple(lower),tuple(upper),reverse,artifact)
    meter.take("law_bound_returns")
    journal.event({"stage":"law_interval_bound","phase":"RETURN","artifact_sha256":artifact.sha256,
                   "changed_states":len(changed),"updated_states":len(update)})
    return result


def bound_node(context, family, lo, hi, allowed_by_world, parent_bundle, meter, journal):
    """Local temporary map; incomplete children never replace parent caches."""
    result = {}
    for world in context.worlds:
        for law in world.laws:
            key = world.world_id,law.law_id
            previous = None if parent_bundle is None else parent_bundle[key]
            result[key] = bound_law(context,family,lo,hi,law,allowed_by_world[world.world_id],
                                    previous,meter,journal)
    return result


def floor_verdict(context, bounds, meter):
    impossible, unsettled = [], []
    for floor in context.floors:
        b = bounds[(floor.world_id,floor.law_id)]
        lo, hi = b.lower[floor.state],b.upper[floor.state]
        meter.take("floor_comparisons",2)
        row = (floor.world_id,floor.law_id,floor.state)
        if hi < floor.value: impossible.append(row)
        elif lo < floor.value: unsettled.append(row)
    return {"whole_interval_infeasible":bool(impossible),"failed_upper_indices":tuple(impossible),
            "whole_interval_value_floors_pass":not impossible and not unsettled,
            "unsettled_indices":tuple(unsettled),"other_hard_gates_checked":False}


def complete_policy_constant(allowed_by_world):
    return all(len(actions) == 1 for rows in allowed_by_world.values() for actions in rows)


def constant_exact_values(bounds):
    need(all(b.lower == b.upper for b in bounds.values()), "constant complete policy collapses exact bounds")
    return {key:b.lower for key,b in bounds.items()}
