"""One exact saved-e6 diagnostic; no checkpoint or policy is created."""
from collections import defaultdict
from fractions import Fraction as F
import json, math, time, traceback
from attribution_core import attribute, sign
from exact_saved_rows import ObservedRationals, prepare_law_observed, f64_word_fraction
from saved_inputs import SavedInputs, LAWS, ARMS, R3_SHA, E6_SHA, CORE_SHA, verify_value_header
from value_io import need, Evidence

KEY = "wsp4f65-e6-saved-occupancy-20261221-v2"
FORBIDDEN_COUNTS = ("Actor_calls", "argmax_calls", "value_DP_calls", "training_steps", "solver_calls", "new_candidates", "model_parameter_decodes", "new_worlds", "new_laws")


def aggregate(summaries):
    groups = {}
    for s in summaries:
        key = s["source_group"] + "/" + s["stratum"] + "/" + s["law"]
        groups.setdefault(key, []).append(s)
    out = {}
    for key, rows in groups.items():
        def signs(field):
            return {k: sum(r[field][k] for r in rows) for k in rows[0][field]}
        # Cross-world means are display-only. Exact per-world terms are retained.
        out[key] = dict(worlds=len(rows), states=sum(r["states"] for r in rows),
            root_signs={k: sum(sign(F(r["root_delta_exact"])) == k for r in rows) for k in ("negative", "zero", "positive")},
            delta_signs=signs("delta_signs"), advantage_signs=signs("advantage_signs"),
            negative_value_classes=signs("negative_value_classes"), negative_advantage_classes=signs("negative_advantage_classes"),
            root_delta_mean_display=math.fsum(float(F(r["root_delta_exact"])) for r in rows) / len(rows),
            positive_contribution_mean_display=math.fsum(float(F(r["positive_contribution_exact"])) for r in rows) / len(rows),
            negative_contribution_mean_display=math.fsum(float(F(r["negative_contribution_exact"])) for r in rows) / len(rows),
            negative_root_ids=[r["case_id"] for r in rows if F(r["root_delta_exact"]) < 0],
            exact_per_world_results_retained=True, independent_sampling_or_confidence_interval_claimed=False)
    return out


def run(p, protocol_pin, guard, denied):
    wall0, cpu0 = time.monotonic(), time.process_time()
    out = Evidence(p["scientific_output_root"], 67108864, 4194304)
    ops, cost = ObservedRationals(), defaultdict(int)
    for key in FORBIDDEN_COUNTS:
        cost[key] = 0
    summaries, negative_roots, reached_harm, all_action_changes = [], [], [], []
    inp, active = None, None
    def budget():
        need(time.process_time() < 85 and time.monotonic() - wall0 < 225, "frozen CPU/wall stop")
        need(cost["occupancy_forward_passes_started"] <= 354 and cost["saved_Bellman_residual_rows"] <= 307936, "finite diagnostic budget")
    try:
        need(p["scientific_key"] == KEY, "unique fixed diagnostic key")
        out.json("INTENT.json", dict(protocol=protocol_pin, scope="already exposed fixed177 saved R3/e6 occupancy attribution", new_forward_occupancy_passes=354, new_Actor_or_value_DP_calls=0))
        inp = SavedInputs(p)
        out.json("SEMANTICS_AND_RUNTIME.json", dict(runtime_guard=guard, original_core_sha256=CORE_SHA,
            action_names=["STOP", "WAIT", "READ", "REPAIR", "SUBMIT_0", "SUBMIT_1"],
            terminal_actions=[0, 4, 5], continuation_actions=[1, 2, 3],
            continuation_semantics="sum normalized_mass * (saved_child_value - original_fee)",
            probability_normalization="exact Fraction of original stored F64 words divided by exact row sum",
            independent_discount_factor_applied=False, synthetic_Reset_or_episode_edges_added=False,
            candidate_own_transition_law_computed=False, numpy_or_model_library_imported=False,
            Fresh6_read=False, fresh_validation_claimed=False))
        for ordinal, rec in enumerate(inp.cases):
            budget()
            cid, n, root = rec["case_id"], rec["states"], rec["root"]
            active = dict(ordinal=ordinal, case_id=cid, law=None)
            need(root == 0, "original fixed root")
            prefix = "cases/%03d_%s" % (ordinal, cid)
            raw = inp.zobj(rec["world"]["name"])
            need(set(raw) == {"masks", "public", "raw_laws", "root", "states"} and len(raw["states"]) == len(raw["masks"]) == n and raw["root"] == root and set(raw["raw_laws"]) == set(LAWS) and raw["public"]["id"] == rec["public_id"], "original complete world")
            prior = inp.obj("candidate", prefix + "/CASE_SUMMARY.json")
            need(prior["detail"]["case_id"] == cid and prior["detail"]["states"] == n, "same completed e6 case")
            actions, forwards = {}, {}
            for arm in ARMS:
                actions[arm] = list(inp.raw(arm, prefix + "/" + arm + "_ACTIONS.u8"))
                need(len(actions[arm]) == n and all(0 <= a < 6 and raw["masks"][i][a] for i, a in enumerate(actions[arm])), "complete legal saved actions")
                forwards[arm] = inp.raw(arm, prefix + "/" + arm + "_FORWARD.f64le")
                need(len(forwards[arm]) == 400 * n, "complete saved fifty-word forward")
                cost["saved_forward_bytes_read"] += 400 * n
                cost["saved_action_rows_read"] += n
            old_actions, new_actions = (actions[a] for a in ARMS)
            pairs = {}
            for i, (a0, a1) in enumerate(zip(old_actions, new_actions)):
                if a0 == a1:
                    continue
                def q(arm, a):
                    cost["saved_score_words_decoded"] += 1
                    return f64_word_fraction(forwards[arm][400*i + 8*a:400*i + 8*a + 8], ops)
                m0 = ops.sub(q("reference_r3", a0), q("reference_r3", a1))
                m1 = ops.sub(q("candidate", a1), q("candidate", a0))
                need(m0 >= 0 and (a1 >= a0 or m0 > 0) and m1 >= 0 and (a0 >= a1 or m1 > 0), "original saved pair/tie order")
                pairs[i] = dict(case_id=cid, state=i, old_action=a0, new_action=a1, R3_old_minus_new_score_exact=str(m0), e6_new_minus_old_score_exact=str(m1), fresh_argmax=False)
                cost["saved_changed_action_rows"] += 1
            all_action_changes.extend(pairs.values())
            out.json(prefix + "/SAVED_SCORE_PAIRS.json", list(pairs.values()))
            del forwards
            for lawname in LAWS:
                budget(); active["law"] = lawname
                law = prepare_law_observed(raw["raw_laws"][lawname], raw["states"], raw["masks"], cost, ops, cid, lawname)
                values = {}
                for arm in ARMS:
                    v = inp.obj(arm, prefix + "/" + arm + "_" + lawname + "_VALUES.json.gz")
                    verify_value_header(v, arm, cid, lawname, root, n)
                    values[arm] = []
                    for word in v["values_exact"]:
                        need(type(word) is str, "original fraction string")
                        x = ops.value(word); need(str(x) == word, "canonical saved Fraction")
                        values[arm].append(x); cost["saved_value_fraction_parses"] += 1
                s, rows = attribute(law, raw["states"], old_actions, new_actions, values["reference_r3"], values["candidate"], root, ops, cost, budget)
                s.update(case_id=cid, ordinal=ordinal, law=lawname, source_group=rec["source_group"], cohort=rec["cohort"], stratum=rec["stratum"], world_index=rec["world_index"])
                previous = prior["paired"]["paired"][lawname]["reference_r3"]
                need(s["root_delta_exact"] == previous["root_delta_exact"] and all(s["delta_signs"][k] == previous[k] for k in ("negative", "zero", "positive")), "all original e6 root and state results reproduced")
                summaries.append(s)
                local_reached = []
                for row in rows:
                    if F(row["contribution_exact"]) < 0:
                        local_reached.append(dict(row, saved_score_pair=pairs[row["state"]]))
                reached_harm.append(dict(case_id=cid, law=lawname, root_delta_exact=s["root_delta_exact"], all_reached_negative_advantage_rows=local_reached))
                if F(s["root_delta_exact"]) < 0:
                    negative_roots.append(dict(summary=s, all_reached_negative_advantage_rows=local_reached,
                        all_positive_contribution_rows=[r for r in rows if F(r["contribution_exact"]) > 0]))
                out.json(prefix + "/" + lawname + "_ALL_STATE_ATTRIBUTION.json.gz", dict(summary=s, rows=rows, all_rows_in_original_order=True), True)
                out.event(dict(kind="LAW_COMPLETE", ordinal=ordinal, case_id=cid, law=lawname,
                    root_delta_exact=s["root_delta_exact"], root_identity_residual_exact="0", cost=dict(cost)))
            cost["cases_completed"] += 1
        expected = dict(cases_completed=177, law_graphs_parsed=354, all_action_edges_validated=166956,
            saved_value_fraction_parses=307936, saved_Bellman_residual_rows=307936,
            value_difference_rows=153968, occupancy_forward_passes_started=354,
            occupancy_forward_passes_completed=354, occupancy_forward_state_visits=153968,
            local_identity_rows=153968, flow_identity_rows=153968,
            occupancy_advantage_products=153968, root_identity_checks=354)
        need(all(cost[k] == v for k, v in expected.items()), "complete diagnostic counts")
        need(cost["changed_action_advantage_rows"] == 2 * cost["saved_changed_action_rows"] and cost["saved_score_words_decoded"] == 4 * cost["saved_changed_action_rows"], "complete pair and advantage counts")
        need(all(cost[k] == 0 for k in FORBIDDEN_COUNTS) and not denied, "no forbidden science or runtime calls")
        post = inp.verify_unchanged()
        out.json("INPUTS_READ_AND_REVERIFIED.json", dict(summary=post, pins=list(inp.read_pins.values())))
        out.json("ALL_CASE_LAW_SUMMARIES.json", summaries)
        out.json("ALL_REACHED_NEGATIVE_ADVANTAGE_ROWS.json", reached_harm)
        out.json("NEGATIVE_ROOT_ATTRIBUTIONS.json", negative_roots)
        out.json("STRATIFIED_SUMMARY.json", aggregate(summaries))
        out.json("OBSERVED_RATIONAL_CAPACITY.json", ops.snapshot())
        out.finish("EVENTS.jsonl")
        result = dict(schema="wsp.e6.saved-occupancy.result.v1", scientific_key=KEY,
            status="COMPLETE_EXACT_SAVED_OCCUPANCY_ATTRIBUTION", scientific_completed=True,
            support_cases=177, support_states=76984, fixed_checkpoint_sha256=dict(reference_r3=R3_SHA, candidate=E6_SHA),
            cost=dict(cost), negative_root_case_laws=[dict(case_id=x["summary"]["case_id"], law=x["summary"]["law"], root_delta_exact=x["summary"]["root_delta_exact"]) for x in negative_roots],
            exact_Bellman_local_flow_and_root_identities_passed=True, input_postverification=post,
            all_previous_failures_retained=True, original49_gate_or_expanded177_outcome_reclassified=False,
            Fresh6_read=False, all_worlds_already_exposed=True, heldout_quality_claimed=False,
            candidate_own_law_computed=False, new_deployment_admission=False,
            new_occupancy_passes_honestly_counted=True, normalized_rational_capacity=ops.snapshot(),
            previous_failed_attempt=p["previous_failed_attempt"],
            worker_cpu_seconds=time.process_time()-cpu0, worker_wall_seconds=time.monotonic()-wall0,
            runtime_denials_observed=list(denied), completed_artifacts=list(out.records.values()))
        out.json("RESULT.json", result)
        return result
    except BaseException as error:
        partial = out.close_open()
        result = dict(schema="wsp.e6.saved-occupancy.result.v1", scientific_key=KEY,
            status="FAILED_PREFIX_RETAINED_NO_AUTOMATIC_RETRY", scientific_completed=False,
            active=active, cost=dict(cost), error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()),
            completed_artifacts=list(out.records.values()), partial_streams=partial,
            worker_cpu_seconds=time.process_time()-cpu0, worker_wall_seconds=time.monotonic()-wall0,
            runtime_denials_observed=list(denied), Fresh6_read=False, automatic_retry=False)
        out.json("RESULT.json", result)
        return result
    finally:
        if inp is not None:
            inp.close()
        out.close_open()
