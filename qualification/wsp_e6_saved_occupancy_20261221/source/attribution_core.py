"""Exact attribution of two saved policies on a finite, fixed additive DAG.

The new recurrence is forward occupancy. No value function is constructed,
no action is selected, no model is called, and no parameter edit is chosen.
"""
from fractions import Fraction as F
from exact_saved_rows import TERMINAL, need, saved_row


def sign(q):
    return "negative" if q < 0 else "positive" if q > 0 else "zero"


def attribute(law, states, old_actions, new_actions, v0, v1, root, ops, cost,
              check_budget=lambda: None):
    n = law["n"]
    need(all(len(x) == n for x in (states, old_actions, new_actions, v0, v1)),
         "complete fixed vectors")
    need(type(root) is int and 0 <= root < n, "fixed legal root")
    delta, advantage = [], []
    for i in range(n):
        if i % 64 == 0:
            check_budget()
        ops.where = ["saved_residual_and_advantage", i]
        t0 = saved_row(law, old_actions, i, v0, ops)
        t1 = saved_row(law, new_actions, i, v1, ops)
        cost["saved_Bellman_residual_rows"] += 2
        z0, z1 = ops.sub(v0[i], t0), ops.sub(v1[i], t1)
        need(z0 == z1 == 0, "both saved endpoint residuals must vanish exactly")
        delta.append(ops.sub(v1[i], v0[i]))
        cost["value_difference_rows"] += 1
        if old_actions[i] == new_actions[i]:
            aa = ops.value(0)
            cost["same_action_zero_advantage_reuses"] += 1
        else:
            aa = ops.sub(saved_row(law, new_actions, i, v0, ops), v0[i])
            cost["changed_action_advantage_rows"] += 1
        advantage.append(aa)

    # Direct edge substitution, distinct from the saved value difference.
    pdelta = []
    for i, a in enumerate(new_actions):
        ops.where = ["direct_P_delta", i]
        pd = ops.value(0)
        if a not in TERMINAL:
            for p, child, _fee in law["edges"][i][a]:
                pd = ops.add(pd, ops.mul(p, delta[child]))
                cost["Pdelta_edge_products"] += 1
        need(delta[i] == ops.add(advantage[i], pd), "exact local difference identity")
        pdelta.append(pd)
        cost["local_identity_rows"] += 1

    # The only new recurrence: original topological order, with terminal stops.
    cost["occupancy_forward_passes_started"] += 1
    d = [ops.value(0) for _ in range(n)]
    d[root] = ops.value(1)
    for i, a in enumerate(new_actions):
        if i % 64 == 0:
            check_budget()
        ops.where = ["forward_occupancy", i]
        if a not in TERMINAL:
            for p, child, _fee in law["edges"][i][a]:
                need(child > i, "forward DAG ordering")
                d[child] = ops.add(d[child], ops.mul(d[i], p))
                cost["occupancy_forward_edge_products"] += 1
        cost["occupancy_forward_state_visits"] += 1
    cost["occupancy_forward_passes_completed"] += 1

    # Substitute the finished vector in all flow equations. This is not a
    # second recurrence and does not read any intermediate occupancy vector.
    incoming_terms = [[] for _ in range(n)]
    for i, a in enumerate(new_actions):
        if a not in TERMINAL:
            for p, child, _fee in law["edges"][i][a]:
                incoming_terms[child].append(ops.mul(d[i], p))
                cost["flow_check_edge_products"] += 1
    for i, terms in enumerate(incoming_terms):
        inc = ops.value(int(i == root))
        for q in terms:
            inc = ops.add(inc, q)
        need(d[i] == inc and d[i] >= 0, "independent complete occupancy flow equation")
        cost["flow_identity_rows"] += 1

    rows, by_pair, by_tick = [], {}, {}
    total = positive = negative = terminal_mass = visits = F(0)
    delta_signs = {s: 0 for s in ("negative", "zero", "positive")}
    advantage_signs = dict(delta_signs)
    loss_classes = {key: 0 for key in (
        "local_negative_advantage_reached", "local_negative_advantage_unreached",
        "downstream_loss_nonnegative_advantage_reached",
        "downstream_loss_nonnegative_advantage_unreached")}
    negative_advantage_classes = {"reached": 0, "unreached": 0}

    def add_group(groups, key, i, contribution):
        if key not in groups:
            groups[key] = dict(states=0, reached_states=0, occupancy_exact=F(0),
                               positive_contribution_exact=F(0),
                               negative_contribution_exact=F(0), contribution_exact=F(0))
        row = groups[key]
        row["states"] += 1
        row["reached_states"] += int(d[i] > 0)
        row["occupancy_exact"] = ops.add(row["occupancy_exact"], d[i])
        row["contribution_exact"] = ops.add(row["contribution_exact"], contribution)
        if contribution != 0:
            key2 = ("positive" if contribution > 0 else "negative") + "_contribution_exact"
            row[key2] = ops.add(row[key2], contribution)

    for i, (old, new) in enumerate(zip(old_actions, new_actions)):
        ops.where = ["attribution", i]
        contribution = ops.mul(d[i], advantage[i])
        cost["occupancy_advantage_products"] += 1
        total = ops.add(total, contribution)
        visits = ops.add(visits, d[i])
        if new in TERMINAL:
            terminal_mass = ops.add(terminal_mass, d[i])
        if contribution > 0:
            positive = ops.add(positive, contribution)
        elif contribution < 0:
            negative = ops.add(negative, contribution)
        delta_signs[sign(delta[i])] += 1
        advantage_signs[sign(advantage[i])] += 1
        if advantage[i] < 0:
            need(old != new, "harmful fixed-baseline advantage requires a policy switch")
            negative_advantage_classes["reached" if d[i] > 0 else "unreached"] += 1
        if delta[i] < 0:
            key = ("local_negative_advantage" if advantage[i] < 0
                   else "downstream_loss_nonnegative_advantage")
            loss_classes[key + ("_reached" if d[i] > 0 else "_unreached")] += 1
        add_group(by_pair, str(old) + "->" + str(new), i, contribution)
        add_group(by_tick, str(states[i]["tick"]), i, contribution)
        rows.append(dict(state=i, tick=states[i]["tick"], old_action=old,
                         new_action=new, occupancy_exact=str(d[i]),
                         advantage_exact=str(advantage[i]), delta_exact=str(delta[i]),
                         Pdelta_exact=str(pdelta[i]), contribution_exact=str(contribution)))
    need(terminal_mass == 1, "the whole root mass terminates exactly once")
    need(1 <= visits <= 7, "at most seven visited decisions in the original tick domain")
    need(total == delta[root] and total == positive + negative,
         "exact complete root performance-difference identity")
    need(sum(v["contribution_exact"] for v in by_pair.values()) == total
         and sum(v["contribution_exact"] for v in by_tick.values()) == total,
         "independent disjoint partitions preserve every signed contribution")
    cost["root_identity_checks"] += 1
    summary = dict(states=n, root=root, root_old_exact=str(v0[root]),
                   root_new_exact=str(v1[root]), root_delta_exact=str(delta[root]),
                   contribution_sum_exact=str(total), positive_contribution_exact=str(positive),
                   negative_contribution_exact=str(negative),
                   terminal_mass_exact=str(terminal_mass), expected_decisions_exact=str(visits),
                   reached_states=sum(q > 0 for q in d), changed_actions=sum(a != b for a, b in zip(old_actions, new_actions)),
                   delta_signs=delta_signs, advantage_signs=advantage_signs,
                   negative_advantage_classes=negative_advantage_classes,
                   negative_value_classes=loss_classes, by_action_pair=by_pair, by_tick=by_tick,
                   all_saved_Bellman_residuals_zero=True, all_local_identity_residuals_zero=True,
                   all_occupancy_flow_residuals_zero=True, root_identity_residual_exact="0")
    return summary, rows
