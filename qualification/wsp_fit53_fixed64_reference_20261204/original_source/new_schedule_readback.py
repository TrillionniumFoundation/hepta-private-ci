"""Full-graph independent values for fixed new schedules, with no model forward."""
import hashlib
import json
import time
import types

from fixed_statistics import LABELS


def load_support(artifacts):
    d = types.ModuleType("pinned_new_schedule_decimal")
    exec(compile(artifacts["decimal_source"], "pinned_decimal.py", "exec"), d.__dict__)
    r = types.ModuleType("pinned_new_schedule_reference")
    exec(compile(artifacts["reference_readback_source"], "pinned_reference.py", "exec"), r.__dict__)
    r.d = d
    return d, r


def graph_payload(audit):
    return [{name: row[name] for name in (
        "state_key_hex", "state_sha256", "legal", "reference_endpoint_f64_le_hex", "branches")}
        for row in audit["rows"]]


def band(value):
    return {"lo": str(value[0]), "hi": str(value[1])}


def value_tables(d, context, actions, deadline):
    states, endpoints, edges = context["states"], context["endpoints"], context["edges"]
    values = [d.ZERO] * len(states)
    for i in sorted(range(len(states)), key=lambda i: (states[i]["tick"], i), reverse=True):
        assert time.monotonic() < deadline
        action = actions[i]
        if action == 0:
            values[i] = d.ZERO
        elif action in (4, 5):
            positive = d.sub(d.mul(d.point(2), endpoints[i]), d.ONE)
            values[i] = positive if action == 5 else d.sub(d.ZERO, positive)
        else:
            selected = [(target, prob, fee) for act, target, prob, fee in edges[i] if act == action]
            assert selected and all(states[target]["tick"] > states[i]["tick"] for target, _, _ in selected)
            values[i] = d.total(d.mul(prob, d.sub(values[target], fee)) for target, prob, fee in selected)
    return values


def differences(d, context, before_actions, after_actions, before_values, after_values, deadline):
    states, endpoints, edges = context["states"], context["endpoints"], context["edges"]
    delta = [d.ZERO] * len(states)
    terminal = lambda a: a in (0, 4, 5)

    def value(i, action):
        if action == 0:
            return d.ZERO
        if action in (4, 5):
            positive = d.sub(d.mul(d.point(2), endpoints[i]), d.ONE)
            return positive if action == 5 else d.sub(d.ZERO, positive)
        return d.total(d.mul(prob, d.sub(before_values[target], fee))
                       for act, target, prob, fee in edges[i] if act == action)

    for i in sorted(range(len(states)), key=lambda i: (states[i]["tick"], i), reverse=True):
        assert time.monotonic() < deadline
        old, new = before_actions[i], after_actions[i]
        independent = d.sub(after_values[i], before_values[i])
        weighted = lambda: d.total(d.mul(prob, delta[target])
                                  for act, target, prob, fee in edges[i] if act == new)
        if old == new:
            coupled = d.ZERO if terminal(new) else weighted()
        elif terminal(old) and terminal(new):
            sign = lambda action: -1 if action == 4 else 1 if action == 5 else 0
            coupled = d.mul(d.point(sign(new)-sign(old)), d.sub(d.mul(d.point(2), endpoints[i]), d.ONE))
        else:
            advantage = d.sub(value(i, new), before_values[i])
            coupled = advantage if terminal(new) else d.add(advantage, weighted())
        delta[i] = max(coupled[0], independent[0]), min(coupled[1], independent[1])
        assert delta[i][0] <= delta[i][1]
    return delta


def sign_summary(delta):
    negative = [i for i, (lo, hi) in enumerate(delta) if hi < 0]
    unresolved = [i for i, (lo, hi) in enumerate(delta) if lo < 0 <= hi]
    return {"states": len(delta), "negative_states": len(negative),
            "unresolved_states": len(unresolved),
            "all_state_noninferiority": not negative and not unresolved,
            "negative_state_indices": negative, "unresolved_state_indices": unresolved,
            "root_delta": band(delta[0])}


def inspect_world(d, r, packet, public, audits, qualities, deadline):
    assert set(audits) == set(qualities) == set(LABELS)
    original = audits[LABELS[0]]
    context = r.probabilities(packet, public, original, deadline)
    expected_graph = graph_payload(original)
    n = len(context["states"])
    assert 0 < n <= 20000
    actions, values, summaries, detailed = {}, {}, {}, {}
    baseline_words = [row["baseline_scores_f64_le_hex"] for row in original["rows"]]
    baseline_actions = [row["baseline_action"] for row in original["rows"]]
    for label in LABELS:
        audit, quality = audits[label], qualities[label]
        assert graph_payload(audit) == expected_graph
        assert audit["environment_graph_sha256"] == original["environment_graph_sha256"]
        assert quality["states_checked"] == quality["states_enumerated"] == n
        assert quality["complete_state_graph_enumerated"] is True
        assert quality["environment_graph_sha256"] == audit["environment_graph_sha256"]
        assert [row["baseline_scores_f64_le_hex"] for row in audit["rows"]] == baseline_words
        assert [row["baseline_action"] for row in audit["rows"]] == baseline_actions
        for row in audit["rows"]:
            for who in ("baseline", "candidate"):
                scores = d.words(row[who+"_scores_f64_le_hex"], 6)
                assert d.chosen(scores, row["legal"]) == row[who+"_action"]
        actions[label] = [row["candidate_action"] for row in audit["rows"]]
        if label == LABELS[0]:
            assert actions[label] == baseline_actions
            assert [row["candidate_scores_f64_le_hex"] for row in audit["rows"]] == baseline_words
        values[label] = value_tables(d, context, actions[label], deadline)
    for label in LABELS:
        quality = qualities[label]
        delta = differences(d, context, actions[LABELS[0]], actions[label],
                            values[LABELS[0]], values[label], deadline)
        independent = sign_summary(delta)
        native_lo, native_hi = quality["root_gross_gain"]["lo"], quality["root_gross_gain"]["hi"]
        d.enclosed(delta[0], (d.point(native_lo)[0], d.point(native_hi)[1]))
        nn, nu = quality["certified_negative_states"], quality["unresolved_states"]
        assert type(nn) is int and type(nu) is int and 0 <= nn <= n and 0 <= nu <= n-nn
        assert quality["all_state_gross_noninferiority"] == quality["accepted"] == (nn == nu == 0)
        assert nn <= independent["negative_states"]
        if quality["all_state_gross_noninferiority"]:
            assert independent["negative_states"] == 0
        if nn or nu:
            witness = quality["counterexample_or_unresolved_state"]
            i = witness["native_state_index"]
            assert 0 <= i < n
            assert witness["state_sha256"] == audits[label]["rows"][i]["state_sha256"]
            d.enclosed(delta[i], r.native_quality_band(witness["joint_delta"]))
        summaries[label] = {"independent": independent,
                            "native_negative_states": nn, "native_unresolved_states": nu,
                            "native_all_state_noninferiority": quality["all_state_gross_noninferiority"],
                            "native_changed_actions": quality["changed_actions"],
                            "native_root_gain": quality["root_gross_gain"]}
        detailed[label] = {"values": [band(x) for x in values[label]],
                           "delta_vs_trained": [band(x) for x in delta]}
    matched = []
    for proposed, base in (("derived_q_gradient_b", "derived_q_compiled_b"),
                            ("gradient_q_compiled_b", "compiled_q_compiled_b")):
        delta = differences(d, context, actions[base], actions[proposed],
                            values[base], values[proposed], deadline)
        matched.append({"candidate": proposed, "baseline": base,
                        "action_changes": sum(a != b for a, b in zip(actions[base], actions[proposed], strict=True)),
                        **sign_summary(delta)})
    return {"states": n, "branch_count": context["branch_count"],
            "environment_graph_sha256": original["environment_graph_sha256"],
            "root_values": {label: band(values[label][0]) for label in LABELS},
            "model_state_summaries": summaries, "matched_gradient_state_contrasts": matched,
            "all_state_values_and_deltas": detailed,
            "independent_arithmetic": "100-digit outward Decimal from exact frozen reference F64 words",
            "no_model_forward_in_readback": True}
