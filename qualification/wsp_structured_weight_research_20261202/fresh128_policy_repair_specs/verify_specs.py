"""Exact diagnostic policy specifications for six already-seen fresh failures.

No neural model is constructed or run.  Counterfactual lookup-policy ROOT values
are derived from saved reference values by forward occupancy and finite-DAG PDI,
not by a new value DP.  These fresh-informed policy specifications must not be
used here to fit weights, choose a model, or claim held-out repair performance.
"""
from __future__ import annotations

from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import time

ROOT = Path(__file__).resolve().parent
KEEP = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
EDIT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
ATTRIBUTION = "d232c382fb3b23a05400079c58fc335006159e5b4a18a16ffc0d1192830f2b4e"
TERMINAL = (0, 4, 5)
ACTION = ("STOP", "WAIT", "READ", "REPAIR", "TERMINAL_4", "TERMINAL_5")
START = (0.0, 0.0)
WORK = dict(worlds=0, states=0, input_files_bound=0, input_bytes_bound=0,
            existing_local_Bellman_equations=0, parsed_edges=0,
            forward_occupancy_passes=0, forward_positive_edge_multiplications=0,
            abstract_variant_requests=0, abstract_distinct_policy_analyses=0,
            abstract_root_PDI_components_derived=0, occupancy_difference_flow_equations=0,
            legal_max_floor_action_checks=0, common_floor_witness_checks=0,
            new_NN_forwards=0, new_RN_rows=0, new_value_DP_solves=0,
            new_worlds=0, new_seeds=0, new_parameter_edits=0,
            neural_training_steps=0, optimizer_steps=0)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def pack(value):
    return dict(numerator_hex=format(value.numerator, "x"), denominator_hex=format(value.denominator, "x"))


def unpack(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}, "exact fraction schema")
    d = int(value["denominator_hex"], 16)
    need(d > 0, "positive fraction denominator")
    return F(int(value["numerator_hex"], 16), d)


def show(value):
    return dict(exact=pack(value), display=float(value))


def scalar(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite binary64 graph scalar")
    return F.from_float(float(value))


def bound(spec):
    raw = Path(spec["path"]).read_bytes()
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "bound input " + spec["path"])
    WORK["input_files_bound"] += 1
    WORK["input_bytes_bound"] += len(raw)
    return raw


def save(path, value, compress=False):
    raw = canonical(value)
    if compress:
        raw = gzip.compress(raw, compresslevel=1, mtime=0)
    with Path(path).open("xb") as f:
        f.write(raw)
    need(Path(path).read_bytes() == raw, "complete output readback")
    return dict(bytes=len(raw), sha256=sha(raw))


def clock():
    return time.process_time(), time.monotonic()


def cost(start):
    return dict(cpu_seconds=time.process_time()-start[0], wall_seconds=time.monotonic()-start[1])


def guard():
    need(time.process_time()-START[0] < 10 and time.monotonic()-START[1] < 30,
         "fixed 10 CPU / 30 wall analytic budget exhausted")


def main():
    global START
    START = clock()
    raw_plan = (ROOT/"PROTOCOL_FROZEN.json").read_bytes()
    plan = json.loads(raw_plan)
    need(plan["status"] == "FROZEN_AFTER_PARENT_REVIEW" and
         sha(Path(__file__).read_bytes()) == plan["source"]["sha256"], "reviewed exact frozen source")
    need(plan["bounds"]["cpu_seconds"] == 10 and plan["bounds"]["wall_seconds"] == 30, "frozen budget")
    out = ROOT/"actual_v1"
    out.mkdir(exist_ok=False)
    save(out/"CLAIM.json", dict(source=plan["source"], protocol_sha256=sha(raw_plan),
         kind="post-hoc abstract lookup-policy diagnostic only, never a new weight candidate",
         fixed_keep=KEEP, fixed_actual_candidate=EDIT, no_fresh_informed_weight_fit=True))
    signal.signal(signal.SIGALRM, lambda _s, _f: (_ for _ in ()).throw(TimeoutError("fixed wall budget")))
    signal.setitimer(signal.ITIMER_REAL, 30)
    summaries, private_files = [], []
    try:
        inputs = {key: bound(spec) for key, spec in plan["inputs"].items()}
        prior = json.loads(inputs["attribution_result"])
        prior_plan = json.loads(inputs["attribution_protocol"])
        prior_cost = json.loads(inputs["attribution_external_cost"])
        old_bindings = json.loads(inputs["attribution_world_bindings"])["worlds"]
        need(sha(inputs["attribution_result"]) == ATTRIBUTION and prior["status"] == "PASS", "completed attribution identity")
        need(prior["source"]["sha256"] == sha(inputs["attribution_source"]) and
             prior["protocol_sha256"] == sha(inputs["attribution_protocol"]), "prior frozen source/protocol chain")
        need(prior_cost["status"] == "COMPLETE_PASS_WITHIN_BUDGET" and prior_cost["complete"] is True and
             prior_cost["source_sha256"] == sha(inputs["attribution_source"]) and
             prior_cost["frozen_protocol_sha256"] == sha(inputs["attribution_protocol"]), "prior complete execution status")
        need(prior_plan["inputs"]["world_bindings"]["sha256"] == sha(inputs["attribution_world_bindings"]), "all original local-world bindings")
        need(prior["original_KEEP_sha256"] == KEEP and prior["original_raw_candidate_sha256"] == EDIT and
             prior["negative_roots"] == 6 and prior["negative_value_states"] == 468, "unchanged fixed prior evidence")
        prior_worlds = {w["label"]: w for w in prior["worlds"]}
        prior_specs = {w["label"]: w for w in old_bindings}
        prior_proofs = {r["name"]: r for r in prior["private_proof_files"]}
        need([w["label"] for w in plan["worlds"]] == prior_plan["previously_observed_negative_roots_in_original_order"], "all six previously observed negative roots, no reselection")
        iid056 = None
        for spec in plan["worlds"]:
            guard()
            label = spec["label"]
            old_spec, old_summary = prior_specs[label], prior_worlds[label]
            graph_raw, values_raw, attr_raw = [bound(spec[key]) for key in ("graph", "values", "attribution")]
            need(spec["graph"]["sha256"] == old_spec["graph"]["sha256"] and
                 spec["values"]["sha256"] == old_spec["values"]["sha256"], "same original graph and saved values")
            need(sha(attr_raw) == prior_proofs[label+".ATTRIBUTION.private.json.gz"]["sha256"], "prior per-state attribution proof")
            graph, vectors, attr = [json.loads(gzip.decompress(raw)) for raw in (graph_raw, values_raw, attr_raw)]
            n, root = len(graph["states"]), graph["initial"]
            need(n == old_summary["states"] and len(attr["states"]) == n and attr["label"] == label and attr["root"] == root, "same finite graph domain")
            need(sorted(graph["order"]) == list(range(n)) and type(root) is int and 0 <= root < n, "complete finite DAG order")
            need(all(len(graph[k]) == n for k in ("edges", "terminal", "masks")), "complete graph arrays")
            rank = {s: i for i, s in enumerate(graph["order"])}
            edges, terminal = [], []
            for s in range(n):
                need(len(graph["edges"][s]) == 3 and len(graph["terminal"][s]) == len(graph["masks"][s]) == 6 and
                     all(type(v) is bool for v in graph["masks"][s]), "exact action-array layout")
                terminal.append(list(map(scalar, graph["terminal"][s])))
                action_rows = []
                for links in graph["edges"][s]:
                    parsed = []
                    for p, t, fee in links:
                        p, fee = scalar(p), scalar(fee)
                        need(p >= 0 and fee >= 0 and type(t) is int and 0 <= t < n and rank[t] > rank[s], "positive exact DAG edges")
                        parsed.append((p, t, fee)); WORK["parsed_edges"] += 1
                    action_rows.append(parsed)
                edges.append(action_rows)
            ka, ca = vectors["keep_actions"], vectors["candidate_actions"]
            kv, cv, kg, cg, kf, cf = [list(map(unpack, vectors[k])) for k in
                ("keep_values", "candidate_values", "keep_gross", "candidate_gross", "keep_fees", "candidate_fees")]
            need(all(len(v) == n for v in (ka, ca, kv, cv, kg, cg, kf, cf)), "complete reference vectors")

            def operator(s, a, values, gross=None, fees=None):
                need(type(a) is int and 0 <= a < 6 and graph["masks"][s][a], "legal specified policy action")
                if a in TERMINAL:
                    return (terminal[s][a], terminal[s][a], F()) if gross is not None else terminal[s][a]
                v, g, f = F(), F(), F()
                for p, child, charge in edges[s][a-1]:
                    v += p*(values[child]-charge)
                    if gross is not None:
                        g += p*gross[child]
                        f += p*(charge+fees[child])
                return (v, g, f) if gross is not None else v

            for s in range(n):
                for actions, values, gross, fees in ((ka, kv, kg, kf), (ca, cv, cg, cf)):
                    need(operator(s, actions[s], values, gross, fees) == (values[s], gross[s], fees[s]) and
                         values[s] == gross[s]-fees[s], "all reference local Bellman equations")
                    WORK["existing_local_Bellman_equations"] += 3
                row = attr["states"][s]
                need(row["state"] == s and row["keep_action"] == ka[s] and row["candidate_action"] == ca[s] and
                     unpack(row["state_value_gain"]) == cv[s]-kv[s], "same prior per-state result")

            def occupancy(actions, start_state=root):
                weights = [F()] * n
                weights[start_state] = F(1)
                for s in graph["order"]:
                    if weights[s] and actions[s] not in TERMINAL:
                        for p, t, _ in edges[s][actions[s]-1]:
                            weights[t] += weights[s]*p
                            WORK["forward_positive_edge_multiplications"] += 1
                need(all(w >= 0 for w in weights), "nonnegative forward visit weights")
                WORK["forward_occupancy_passes"] += 1
                return weights

            dc, dk = occupancy(ca), occupancy(ka)
            need(dc == [unpack(row["candidate_occupancy"]) for row in attr["states"]] and
                 dk == [unpack(row["keep_occupancy"]) for row in attr["states"]], "independently replayed original forward occupancy")
            a_keep = [operator(s, ca[s], kv)-kv[s] for s in range(n)]
            need(a_keep == [unpack(row["local_advantage"]) for row in attr["states"]], "bound previous exact local advantages")
            b_c = [operator(s, ka[s], cv)-cv[s] for s in range(n)]
            need(cv[root]-kv[root] == unpack(old_summary["root_gain"]["exact"]) < 0, "original negative root identity")
            cache = {}
            private_variants = {}

            def analyze_variant(name, actions):
                WORK["abstract_variant_requests"] += 1
                key = bytes(actions)
                if key in cache:
                    result, weights, local = cache[key]
                    return dict(result, requested_name=name, reused_identical_policy=True), weights, local
                WORK["abstract_distinct_policy_analyses"] += 1
                weights = occupancy(actions)
                local = []
                for s in range(n):
                    v, g, f = operator(s, actions[s], cv, cg, cf)
                    local.append((v-cv[s], g-cg[s], f-cf[s]))
                    if actions[s] == ca[s]:
                        need(local[-1] == (F(), F(), F()), "unchanged action has zero candidate-reference residual")
                    else:
                        need(actions[s] == ka[s], "diagnostic specifications only reuse original legal parent actions")
                        need(local[-1][0] == b_c[s], "selected reversion residual")
                gain = tuple(sum((weights[s]*local[s][j] for s in range(n)), F()) for j in range(3))
                actual_root = tuple(old+change for old, change in zip((cv[root], cg[root], cf[root]), gain))
                need(gain[0] == gain[1]-gain[2] and actual_root[0] == actual_root[1]-actual_root[2], "lookup-policy root PDI gross/fee identity")
                WORK["abstract_root_PDI_components_derived"] += 3
                difference = [new-old for new, old in zip(weights, dc)]
                injection, propagated = [F()]*n, [F()]*n
                for s in range(n):
                    if actions[s] not in TERMINAL:
                        for p, t, _ in edges[s][actions[s]-1]:
                            injection[t] += dc[s]*p
                            propagated[t] += difference[s]*p
                    if ca[s] not in TERMINAL:
                        for p, t, _ in edges[s][ca[s]-1]:
                            injection[t] -= dc[s]*p
                need(all(difference[s] == injection[s]+propagated[s] for s in range(n)), "exact occupancy-difference flow: D=dC(Pnew-PC)+D Pnew")
                WORK["occupancy_difference_flow_equations"] += n
                changed = [s for s in range(n) if actions[s] != ca[s]]
                need(sum((weights[s]*b_c[s] for s in changed), F()) == gain[0], "multisite PDI uses NEW policy occupancy")
                name0 = name
                result = dict(requested_name=name, reused_identical_policy=False, canonical_name=name0,
                    lookup_policy_sha256=sha(key), changed_action_count=len(changed),
                    changed_states=changed, changed_action_contributions=[dict(state=s,
                         from_action=ACTION[ca[s]], to_action=ACTION[actions[s]],
                         old_occupancy=show(dc[s]), new_occupancy=show(weights[s]),
                         candidate_reference_residual=show(b_c[s]), root_contribution=show(weights[s]*b_c[s])) for s in changed],
                    root_difference_from_candidate=dict(value=show(gain[0]), gross=show(gain[1]), fees=show(gain[2])),
                    root_difference_from_KEEP=dict(value=show(actual_root[0]-kv[root]), gross=show(actual_root[1]-kg[root]), fees=show(actual_root[2]-kf[root])),
                    algebraically_derived_root=dict(value=show(actual_root[0]), gross=show(actual_root[1]), fees=show(actual_root[2])),
                    new_reachable_states=sum(w > 0 for w in weights),
                    newly_reachable_states=[s for s in range(n) if weights[s] > 0 and dc[s] == 0],
                    no_longer_reachable_states=[s for s in range(n) if weights[s] == 0 and dc[s] > 0],
                    occupancy_difference_flow_residual_zero=True,
                    quality_scope="abstract lookup policy algebra only; no edited network, weight fitting, native execution or deployment")
                private_variants[name0] = dict(actions=actions, occupancy=list(map(pack, weights)),
                    occupancy_difference=list(map(pack, difference)), flow_injection=list(map(pack, injection)),
                    propagated_difference=list(map(pack, propagated)), local_candidate_reference_residuals=[list(map(pack, row)) for row in local])
                cache[key] = result, weights, local
                return result, weights, local

            naive = [ka[s] if dc[s] > 0 and a_keep[s] < 0 else ca[s] for s in range(n)]
            keep_safe = [ka[s] if a_keep[s] < 0 else ca[s] for s in range(n)]
            max_floor = [max(kv[s], cv[s]) for s in range(n)]
            max_witness = [ca[s] if cv[s] >= kv[s] else ka[s] for s in range(n)]
            safe_sets, witness_slacks, keep_slacks = [], [], []
            for s in range(n):
                if s % 128 == 0:
                    guard()
                residuals = {a: operator(s, a, max_floor)-max_floor[s] for a, legal in enumerate(graph["masks"][s]) if legal}
                WORK["legal_max_floor_action_checks"] += len(residuals)
                safe = [a for a, v in residuals.items() if v >= 0]
                need(max_witness[s] in safe, "pointwise-max parent selector gives a nonempty common-floor safe set")
                chosen_parent = "candidate" if cv[s] >= kv[s] else "KEEP"
                parent_values = cv if chosen_parent == "candidate" else kv
                need(parent_values[s] == max_floor[s] and operator(s, max_witness[s], parent_values) == parent_values[s], "witness selects the parent attaining the floor")
                keep_slack = operator(s, keep_safe[s], kv)-kv[s]
                need(keep_slack >= 0, "all-unsafe-to-KEEP fallback satisfies common KEEP floor")
                safe_sets.append(dict(state=s, floor=pack(max_floor[s]), chosen_parent=chosen_parent,
                     witness_action=max_witness[s], abstract_legal_safe_actions=safe,
                     legal_residuals={str(a): pack(v) for a, v in residuals.items()}))
                witness_slacks.append(residuals[max_witness[s]]); keep_slacks.append(keep_slack)
                WORK["common_floor_witness_checks"] += 2
            variants = []
            for name, actions in (("original_KEEP_reference_control", ka),
                                  ("revert_only_original_candidate_root_reachable_local_unsafe", naive),
                                  ("common_KEEP_floor_revert_all_local_unsafe", keep_safe),
                                  ("pointwise_max_parent_floor_witness", max_witness)):
                result, _, _ = analyze_variant(name, actions)
                variants.append(result)
            control = variants[0]["root_difference_from_KEEP"]
            need(all(unpack(control[k]["exact"]) == 0 for k in ("value", "gross", "fees")), "original KEEP root independently reconstructed by candidate-reference PDI")
            max_result = variants[-1]
            need(unpack(max_result["root_difference_from_KEEP"]["value"]["exact"]) >= 0 and
                 unpack(max_result["root_difference_from_candidate"]["value"]["exact"]) > 0,
                 "max-floor abstract witness strictly repairs each negative root")

            if label == "IID_056":
                first, downstream = 642, 657
                need(ka[first] == ka[downstream] == 2 and ca[first] == ca[downstream] == 1 and
                     rank[first] < rank[downstream], "previously observed fixed counterexample actions/order")
                s642, s657, pair = list(ca), list(ca), list(ca)
                s642[first] = ka[first]; s657[downstream] = ka[downstream]
                pair[first] = ka[first]; pair[downstream] = ka[downstream]
                q642, d642, _ = analyze_variant("IID056_only642_revert", s642)
                q657, d657, _ = analyze_variant("IID056_only657_revert", s657)
                qpair, dpair, _ = analyze_variant("IID056_pair642657_revert", pair)
                variants.extend((q642, q657, qpair))
                need(dc[first] == d642[first] == d657[first] == dpair[first] == 1 and
                     dc[downstream] == d657[downstream] == 0 and
                     d642[downstream] == dpair[downstream] > 0,
                     "upstream action reopens downstream state; own outgoing edit leaves its visits fixed")
                gain642 = unpack(q642["root_difference_from_candidate"]["value"]["exact"])
                gain657 = unpack(q657["root_difference_from_candidate"]["value"]["exact"])
                gainpair = unpack(qpair["root_difference_from_candidate"]["value"]["exact"])
                need(gain642 == dc[first]*b_c[first] == unpack(attr["states"][first]["single_state_revert_root_delta"]) < 0,
                     "single upstream reversion strictly worsens current root")
                need(gain657 == dc[downstream]*b_c[downstream] == 0 and b_c[downstream] > 0,
                     "downstream-first edit is locally positive and current-root neutral")
                need(gainpair == dpair[first]*b_c[first]+dpair[downstream]*b_c[downstream] and
                     gainpair-gain642 == d642[downstream]*b_c[downstream], "two-point occupancy interaction exact")
                # Values after fixing657 are not computed. Their change at any
                # start s is the original-C visit weight to657 times b_C(657).
                # Two forward visits from642 therefore determine the exact
                # second-stage local residual, without a new value DP.
                local_old = occupancy(ca, first)
                local_new = occupancy(s642, first)
                influence_difference = local_new[downstream]-local_old[downstream]
                second_residual = b_c[first]+influence_difference*b_c[downstream]
                need(local_old[downstream] == 0 and local_new[downstream] == d642[downstream], "exact local downstream influence weights")
                need(second_residual > 0 and gainpair-gain657 == d657[first]*second_residual,
                     "downstream-first then upstream has a positive second local residual")
                need(all(unpack(qpair["root_difference_from_KEEP"][k]["exact"]) == 0 for k in ("value", "gross", "fees")),
                     "two-state lookup reversion restores this root's exact original V/G/F")
                need(all(pair[s] == ka[s] for s in range(n) if dk[s] > 0) and dpair == dk,
                     "two-state specification matches KEEP on its complete positive reachable closure")
                iid056 = dict(first_state=first, downstream_state=downstream,
                    original_root_gain=old_summary["root_gain"],
                    first_local_KEEP_advantage=show(a_keep[first]),
                    first_single_revert_residual_against_candidate=show(b_c[first]),
                    downstream_single_revert_residual_against_candidate=show(b_c[downstream]),
                    old_downstream_root_occupancy=show(dc[downstream]),
                    opened_downstream_root_occupancy=show(d642[downstream]),
                    upstream_first_root_change=show(gain642), downstream_first_root_change=show(gain657),
                    second_stage_local_residual_after_downstream_fix=show(second_residual),
                    pair_root_change=show(gainpair), opened_path_contribution=show(dpair[downstream]*b_c[downstream]),
                    exact_pair_V_G_F_equals_KEEP=True,
                    parent_monotone_order_certificate=dict(order=[downstream, first],
                         first_residual=show(b_c[downstream]), second_residual=show(second_residual),
                         all_state_nondecrease_against_immediate_parent_follows=True,
                         proof="Each step changes one action with nonnegative local residual against its immediate parent; all other local residuals are zero. Nonnegative nilpotent transition matrix implies every state value cannot decrease.",
                         does_not_certify_all_state_KEEP_floor_for_this_two_state_spec=True),
                    interpretation="Exact lookup-policy counterexample and safe order only. No individual neural weights are identified or edited; common shared-Q147 reachability is unproved.")
            summary = dict(label=label, states=n, root=root, original_raw_root_gain=old_summary["root_gain"],
                variants=variants,
                common_max_floor=dict(nonempty_safe_sets=n, minimum_witness_slack=show(min(witness_slacks)),
                     all_state_value_at_least_both_original_policies_proved=True,
                     root_lower_bound_improvement_over_candidate=show(max_floor[root]-cv[root]),
                     method="At each state select candidate on ties or if its stored value is larger; otherwise select KEEP. It attains the max floor at that state and sees componentwise no smaller child floor values.",
                     joint_weight_realizability="NOT tested or claimed"),
                common_KEEP_floor=dict(minimum_witness_slack=show(min(keep_slacks)),
                     all_state_value_at_least_KEEP_proved=True, candidate_preservation_not_implied=True),
                all_analysis_is_posthoc_diagnostic=True)
            proof = dict(label=label, graph=spec["graph"], values=spec["values"],
                 original_candidate_occupancy=list(map(pack, dc)), original_KEEP_occupancy=list(map(pack, dk)),
                 common_max_floor_safe_sets=safe_sets, canonical_lookup_specifications=private_variants,
                 all_arrays_are_abstract_policy_evidence_not_neural_model_weights=True)
            filename = label+".LOOKUP_SPECS.private.json.gz"
            private_files.append(dict(name=filename, **save(out/filename, proof, compress=True)))
            save(out/(label+".SUMMARY.json"), summary)
            summaries.append(summary)
            WORK["worlds"] += 1; WORK["states"] += n
            print(json.dumps(dict(label=label, all_common_max_floor_witnesses_pass=True,
                  original_root_gain=old_summary["root_gain"]["display"], abstract_variant_count=len(variants))), flush=True)
        need(WORK["worlds"] == 6 and iid056 is not None, "complete frozen cases")
        guard()
        save(out/"IID056_EXACT_INTERACTION.json", iid056)
        result = dict(schema="hepta.fresh128.abstract_policy_repair_specs.v1", status="PASS",
            source=plan["source"], protocol_sha256=sha(raw_plan), prior_attribution_sha256=ATTRIBUTION,
            KEEP_sha256=KEEP, actual_neural_candidate_sha256=EDIT,
            work=WORK, worlds=summaries, IID056=iid056, private_proof_files=private_files,
            cost_before_result_serialization=cost(START),
            scope=["Existing six negative worlds only; known outcomes used for explicitly post-hoc diagnosis.",
                   "All policy-root counterfactuals are exact finite-DAG algebra on saved values and forward visit weights, not observed model performance.",
                   "No neural candidate or weight program is created, fitted, executed, selected or deployed using these fresh graphs.",
                   "The common max-parent floor has a guaranteed abstract witness; no simultaneous realization by the protected shared Q147/R0 model is established.",
                   "Two-state downstream-first monotonicity is relative to each immediate candidate parent, not an all-state KEEP guarantee.",
                   "No stochastic-row renormalization, generalization claim, new seed/world or value DP is used.",
                   "PDI contributions depend on the final policy occupancy; they cannot be treated as independent removable weight errors."])
        save(out/"RESULT.json", result)
        print(json.dumps(dict(status="PASS", result_sha256=sha((out/"RESULT.json").read_bytes()),
              IID056_pair_gain=iid056["pair_root_change"]["display"],
              IID056_first_step_loss=iid056["upstream_first_root_change"]["display"], work=WORK)), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"FAILURE.json", dict(status="INCOMPLETE_RETAIN_PREFIXES_NO_RETRY", type=type(error).__name__,
             message=str(error), work=WORK, completed_worlds=[s["label"] for s in summaries], cost=cost(START)))
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"COMPLETE_COST.json", dict(**cost(START), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             scope="Single analytic child through complete/failed output; outer waited cost includes interpreter/final receipt."))


if __name__ == "__main__":
    main()
