"""Frozen-record reader. Values are supplied after whole-file byte verification."""
import struct

NAMES = {
    "fee": "FEE_AWARE_RESULT_R0.original.json",
    "frozen": "FROZEN_LEARNING_INPUTS_R0.original.json",
    "q16": "Q16_ACTIONS.original.json",
    "risk": "RISK_READER_R3_RESULT.original.json",
    "bridge": "SAVED_FEE_BRIDGE_R0.original.json",
    "risk_protocol": "RISK_PROTOCOL_R0.original.json",
    "projected": "RISK_CANDIDATES_R0.original.json",
    "risk_result": "RISK_ORIGINAL_RESULT_R2.original.json",
    "bound": "Q16_BRIDGE_BOUND_READOUT_R0.original.json",
}
COMPARISONS = ("old_vs_old", "fee_aware_vs_same_parameter_old",
               "fee_aware_vs_old_midpoint", "fee_aware_vs_fee_matched_midpoint")
BRIDGE_NAMES = dict(zip(COMPARISONS[1:], ("same_model_old_RNE", "old_global_baseline", "fee_aware_global_baseline")))

def review(data, pins, C):
    A, logs = C.Checks(), C.Logs()
    ck = A.check
    Q, K, D, BASE, LO, HI, FEES = C.Q, C.K, C.D, C.BASE, C.LO, C.HI, C.FEES
    F, enc, iv, ei, equal = C.F, C.enc, C.iv, C.ei, C.exact_equal
    x = {k: data[v] for k, v in NAMES.items()}
    fee, frozen, q16, risk, bridge = (x[k] for k in ("fee", "frozen", "q16", "risk", "bridge"))
    ck("schema", fee["schema"] == "hepta.fee-aware-Q16.diagnostic.r0" and
       frozen["schema"] == "hepta.scaled-gate.frozen-learning-inputs.r0" and
       risk["schema"] == "hepta.risk-boundary.saved-independent-review.recovery-r2" and
       bridge["schema"] == "hepta.saved-risk-fee-aware-bridge.r0", "all four saved schemas")
    ck("scope", all(type(fee[k]) is int and fee[k] == 0 for k in
       ("new_samples", "new_fits", "new_independent_risk_evidence", "HIA_calls", "owner_adoptions")) and
       fee["nonfee_costs_measured"] is False, "original fee-only scope")
    ck("source", fee["source_sha256"]["fee_aware_action.py"] == pins["fee_aware_action.original.py"]["sha256"] and
       fee["source_sha256"]["verify_fee_aware.py"] == pins["verify_fee_aware.original.py"]["sha256"],
       "original source pins; original modules never imported")
    catalog = frozen["catalog"]
    ck("catalog", type(catalog) is list and len(catalog) == 32 and all(
       type(r) is list and len(r) == 2 and all(type(n) is int and 0 < n < D for n in r) for r in catalog),
       "full positive integer catalog")
    ck("catalog", sum(r[0] for r in catalog) == sum(r[1] for r in catalog) == D, "both component laws normalized")
    expected_ids = [(f, r) for f in C.FAMILIES for r in range(32)]
    original = frozen["records"]
    ck("subjects", len(original) == 96 and [(r["family"], r["replica"]) for r in original] == expected_ids, "96 original subjects")
    originals = {}
    for r in original:
        a, c = r["alternate_word"], r["shrink_word"]
        ck("candidate", type(a) is int and LO <= a <= HI and type(c) is int and
           c == BASE+C.sign(a-BASE)*(abs(a-BASE)//2) and c != BASE and type(r["accepted"]) is bool,
           "existing a/c with midpoint rounding toward baseline")
        originals[r["family"], r["replica"]] = r
    words = sorted({BASE} | {r["shrink_word"] for r in original})
    ck("panel", len(words) == 55, "54 distinct original shrink words plus midpoint")
    q16keys = {f"{w}:{d}:{p}" for w in words for d in range(5) for p in range(1 << d)}
    ck("panel", set(q16) == q16keys and len(q16) == 1705, "complete saved action table")
    old_actions, qs, masses = {}, {}, {}
    for w in words:
        nums = C.law(catalog, w)
        old_actions[w] = {}
        for d in range(5):
            for p in range(1 << d):
                q, mass, plus = C.conditional(nums, d, p)
                r = q16[f"{w}:{d}:{p}"]
                ck("q16_subject", all(type(r[k]) is int for k in ("word", "depth", "prefix")) and
                   (r["word"], r["depth"], r["prefix"]) == (w, d, p), "exact Q16 coordinates")
                exact = 2*q-1
                j = C.rne(K*exact)
                ck("q16", 0 < q < 1 and -K < j < K and C.frac(r["exact"]) == exact and
                   C.frac(r["quantized"]) == F(j, K) and C.frac(r["error"]) == abs(F(j, K)-exact), "exact RNE and absolute error")
                signed, absolute = 2*plus-mass, abs(2*plus-mass)
                quotient, remainder = divmod(absolute*K, mass)
                up = int(2*remainder > mass or (2*remainder == mass and quotient % 2 != 0))
                sg = 1 if signed > 0 else 2 if signed < 0 else 0
                magnitude = quotient+up
                out = [int.from_bytes(b"HD5ACOUT", "little"), 1, Q, K, w, d, p, mass, plus,
                       sg if magnitude else 0, magnitude, absolute, quotient, remainder, up, 0]
                work = [D, D, 1 << (5-d), absolute*K, 2*remainder, sg, 0, 0]
                ck("q16_capture", bytes.fromhex(r["output_hex"]) == struct.pack("<16Q", *out) and
                   bytes.fromhex(r["work_hex"]) == struct.pack("<8Q", *work), "all 128 output and 64 work bytes")
                old_actions[w][d, p] = j
                qs[w, d, p], masses[w, d, p] = q, mass
    expected = {(w, f, d, p) for w in words for f in FEES for d in range(5) for p in range(1 << d)}
    decisions, certificates = {}, []
    ck("panel", len(fee["decisions"]) == 8525, "all stored fee decisions")
    for ordinal, r in enumerate(fee["decisions"]):
        w, d, p, f = r["model_word"], r["depth"], r["prefix"], C.frac(r["fee"])
        key = w, f, d, p
        ck("decision_subject", all(type(n) is int for n in (w, d, p)) and key in expected and key not in decisions,
           "one original decision per coordinate")
        q, old, j = qs[w, d, p], r["baseline_action_word"], r["selected_action_word"]
        ck("decision", type(old) is int and old == old_actions[w][d, p] and type(j) is int and -K < j < K and
           C.frac(r["probability"]) == q, "old baseline and exact conditional law")
        signal = 2*q-1
        optimum = F(0) if abs(signal) <= f else (signal-C.sign(signal)*f)/(1-f*f)
        scaled = K*optimum
        neighbors = [k for k in sorted({scaled.numerator//scaled.denominator, C.ceiling(scaled.numerator, scaled.denominator)})
                     if -K < k < K and all(C.factor(k, y, f) > 0 for y in (-1, 1))]
        ck("adjacent", C.frac(r["continuous_optimum"]) == optimum and equal(r["feasible_adjacent_words"], neighbors) and
           j in neighbors, "stored choice belongs to exact continuous-optimum adjacent bracket")
        adjacency = (0, 0) if len(neighbors) == 1 else C.gain(logs, q, f, neighbors[1], neighbors[0])
        ck("adjacent", len(neighbors) in (1, 2) and (len(neighbors) == 1 or
           (j == neighbors[1] and adjacency[0] > 0) or (j == neighbors[0] and adjacency[1] < 0)),
           "strict certificate of stored action, never select a replacement")
        gain = C.gain(logs, q, f, j, old)
        ck("decision_status", r["proved_discrete_optimum_under_declared_law"] is True and
           ((j == old and gain == (0, 0) and r["status"] == "baseline_is_discrete_optimum") or
            (j != old and gain[0] > 0 and r["status"] == "strict_declared_model_improvement")), "existing status")
        ck("saved_interval_consistency", C.overlap(adjacency, iv(r["adjacent_comparison_q128"])) and
           C.overlap(gain, iv(r["model_gain_q128"])), "overlap only, not containment")
        decisions[key] = j, gain
        certificates.append({"ordinal": ordinal, "word": w, "fee": enc(f), "depth": d, "prefix": p,
                             "stored_action": j, "adjacent_q128": ei(adjacency), "gain_q128": ei(gain)})
    ck("panel", set(decisions) == expected, "8525 complete certified saved choices")
    bound = x["bound"]
    epsilon = F(53176125677117479943179517, 170141183460469231731687303715884105728)
    er, conditions = bound["max_conditional_source_RNE_probability_abs_bound"], bound["conditions"]
    ck("epsilon", bound["schema"] == "hepta.d5-gaussian.saved-uniform-next-bound-readout.r0" and
       equal(bound["lambda_domain"], {"denominator": Q, "word_low": LO, "word_high": HI}) and
       F(C.integer_string(er["numerator_decimal"]), C.integer_string(er["denominator_decimal"])) == epsilon and
       F(int(er["hex"][0], 16), int(er["hex"][1], 16)) == epsilon, "pinned exact probability epsilon")
    ck("epsilon_scope", conditions["source_RNE_and_positive_normal_domain_required"] is True and
       conditions["source_RNE_is_not_compiler_or_native_execution_proof"] is True and
       conditions["all_54_selected_models_have_been_constructed_and_native_run"] is False and
       conditions["host_readout_rounding_included"] is False and conditions["causal_action_API_adoption_not_proved"] is True,
       "all original conditional scope restrictions")
    rb = []
    ck("epsilon", [r["history_observations_t"] for r in bound["rows"]] == list(range(5)), "all prefix depths")
    for r in bound["rows"]:
        v = r["conditional_source_RNE_next_probability_ratio"]
        l, u = (F(int(v[k][0], 16), int(v[k][1], 16)) for k in ("lower", "upper"))
        ck("epsilon", 0 < l <= 1 <= u and r["native_offset136_row_cursor_t_plus_1"] == r["history_observations_t"]+1,
           "probability interval and original observer timing")
        rb.append(max(1-l, u-1))
    ck("epsilon", max(rb) == epsilon, "exact maximum of saved hex bounds")
    robustness, neighbor_slots, neighbor_endpoints = [], 0, 0
    for r in fee["decisions"]:
        w, d, p, f, j = r["model_word"], r["depth"], r["prefix"], C.frac(r["fee"]), r["selected_action_word"]
        q = qs[w, d, p]
        ps = q-epsilon, q+epsilon
        ck("robust_domain", 0 < ps[0] <= ps[1] < 1, "unclipped exact uncertainty interval")
        rr = []
        for k in (j-1, j+1):
            neighbor_slots += 1
            feasible = -K < k < K and all(C.factor(k, y, f) > 0 for y in (-1, 1))
            if feasible:
                vals = [C.gain(logs, prob, f, j, k) for prob in ps]
                neighbor_endpoints += 2
                rr.append({"neighbor": k, "feasible": True, "endpoint_q128": [ei(v) for v in vals],
                           "strict_positive": min(v[0] for v in vals) > 0})
            else:
                rr.append({"neighbor": k, "feasible": False, "endpoint_q128": None, "strict_positive": None})
        robustness.append({"word": w, "fee": enc(f), "depth": d, "prefix": p, "stored_action": j,
                           "exact_probability": enc(q), "neighbors": rr,
                           "conditional_unique_grid_optimum": all(z["strict_positive"] is True for z in rr if z["feasible"])})
    ck("robust_counts", len(robustness) == 8525 and neighbor_slots == 17050 and neighbor_endpoints <= 34100,
       "all predeclared slots; no required favorable outcome")
    policy_keys = {f"{w}:{f}" for w in words for f in FEES}
    ck("policy_panel", set(fee["policy_paths"]) == set(bridge["policies"]) == policy_keys, "275 policies in both saved results")
    policies, paths, ids = {}, {}, {}
    for w in words:
        for f in FEES:
            key = f"{w}:{f}"
            actions = {(d, p): decisions[w, f, d, p][0] for d in range(5) for p in range(1 << d)}
            new, old = C.wealth(actions, f), C.wealth(old_actions[w], f)
            saved = fee["policy_paths"][key]
            ck("wealth_subject", saved["model_word"] == w and C.frac(saved["fee"]) == f and
               len(saved["new_wealth"]) == len(saved["old_wealth"]) == 32, "complete subject/path dimensions")
            for i in range(32):
                ck("wealth_exact", new[i] == C.frac(saved["new_wealth"][i]) and old[i] == C.frac(saved["old_wealth"][i]),
                   "exact two saved wealth products")
            local = C.weighted([decisions[w, f, d, p][1] for d in range(5) for p in range(1 << d)],
                               [masses[w, d, p] for d in range(5) for p in range(1 << d)], Q*D, 5*Q*D)
            full = C.weighted([logs.log(a/b) for a, b in zip(new, old)], C.law(catalog, w), Q*D, Q*D)
            ck("policy_interval", C.overlap(local, iv(saved["local_model_gain_q128"])) and
               C.overlap(full, iv(saved["full_path_model_gain_q128"])) and C.overlap(local, full), "local/full/saved interval consistency")
            identity = {"model_word": w, "fee": enc(f), "catalog_sha256": C.digest(catalog),
                        "fee_result_sha256": pins[NAMES["fee"]]["sha256"]}
            ni = C.digest({**identity, "rule": "fee_aware", "actions": [[*p, actions[p]] for p in sorted(actions)]})
            oi = C.digest({**identity, "rule": "old_RNE", "actions": [[*p, old_actions[w][p]] for p in sorted(old_actions[w])]})
            bp = {**identity, "actions_q16": [[*p, actions[p]] for p in sorted(actions)],
                  "old_RNE_actions_q16": [[*p, old_actions[w][p]] for p in sorted(old_actions[w])],
                  "new_wealth": [enc(v) for v in new], "old_wealth": [enc(v) for v in old],
                  "policy_sha256": ni, "old_RNE_policy_sha256": oi}
            ck("bridge_policy", equal(bridge["policies"][key], bp), "all saved policy bytes as canonical typed JSON")
            policies[key] = {**bp, "independent_local_q128": ei(local), "independent_full_model_q128": ei(full)}
            paths[w, f], ids[w, f] = (new, old), (ni, oi)
    ck("old_record_mapping", equal(fee["old_record_mapping"], [
       {"family": r["family"], "replica": r["replica"], "word": r["shrink_word"], "old_accepted": r["accepted"]}
       for r in original]), "original learning flags, distinct from risk R2")
    rp, projected, risk_result = x["risk_protocol"], x["projected"], x["risk_result"]
    panel = rp["fresh_panel"]
    ck("budget", type(panel["series_round"]) is int and panel["series_round"] == 0 and
       panel["candidate_error_budget"] == [1, 3840] and panel["round_error_budget"] == [1, 40] and
       panel["series_error_budget"] == [1, 20] and panel["threshold"] == 3840 and
       panel["checkpoints"] == [256, 512, 1024, 2048, 4096, 8192, 16384] and
       panel["fee_fractions"] == [enc(f) for f in FEES] and panel["future_round_budget_rule"] ==
       "delta_j = 1 / (20 * 2**(j+1)); no reset or historical recalibration", "unchanged spent j0 and next j1")
    ck("risk_provenance", equal(projected["catalog"], catalog) and projected["origin"] == pins[NAMES["frozen"]] and
       equal(projected["records"], [{k: r[k] for k in ("family", "replica", "alternate_word", "shrink_word")} for r in original]),
       "exact original training projection, not refitted")
    ck("risk_provenance", risk["scientific_protocol"] == pins[NAMES["risk_protocol"]] and
       risk["original_input_identities"]["old_frozen"] == pins[NAMES["frozen"]] and
       rp["inputs"]["FROZEN_CANDIDATES_R0.json"] == pins[NAMES["projected"]], "three provenance bindings")
    ck("original_terminal", equal(risk_result["inputs_before"], risk_result["inputs_after"]) and
       equal(risk_result["fresh_panel_summary"], risk["families"]) and risk["status"] == "passed_saved_byte_review" and
       risk["checks"]["failed"] == 0, "original execution and original saved review")
    ct, ot = risk["original_controls_verified"], risk["original_saved_outer"]
    ck("original_terminal", ct["provider_exit_code"] == 0 and ct["provider_stopped"] is True and
       ct["provider_process_group_alive"] is False and ot["child_returncode"] == 0 and ot["group_observed_empty"] is True,
       "original terminal observations retained, not newly observed")
    ck("original_cost_scope", risk["complete_cost_eligible"] == risk["owner_adoptions"] == 0 and
       risk["original_call_counts"] == {"deterministic_positive": 62, "fresh_positive": 657, "refusals": 35, "total": 754},
       "original costs and absent owner qualification")
    records = risk["fresh_records"]
    ck("risk_panel", len(records) == 96 and [(r["family"], r["replica"]) for r in records] == expected_ids, "96 later risk subjects")
    bridge_sources = {"FROZEN_CANDIDATES_R0.json": NAMES["projected"],
                      "RISK_ORIGINAL_RESULT_R2.json": NAMES["risk_result"],
                      "RISK_PROTOCOL_R0.json": NAMES["risk_protocol"],
                      "SAVED_RISK_REVIEW_R3.json": NAMES["risk"]}
    ck("bridge_provenance", set(bridge["input_provenance"]) == set(bridge_sources) and all(
       equal({k: bridge["input_provenance"][oldname][k] for k in ("bytes", "sha256")}, pins[newname])
       for oldname, newname in bridge_sources.items()), "all four original bridge inputs bind these exact files")
    ck("bridge_scope", bridge["schema"] == "hepta.saved-risk-fee-aware-bridge.r0" and bridge["all_HOLD"] is True and
       bridge["policy_count"] == 275 and bridge["record_count"] == 480 and bridge["reused_round"] == 0 and
       bridge["already_consumed_round_budget"] == [1, 40] and bridge["candidate_budget"] == [1, 3840] and
       bridge["series_id"] == panel["series_id"] and all(type(bridge[k]) is int and bridge[k] == 0 for k in
       ("new_samples", "new_fits", "new_independent_risk_evidence", "native_calls", "owner_adoptions", "new_validation_budget_consumed")),
       "the published bridge adds no independent experiment or budget")
    br = {}
    for r in bridge["records"]:
        key = r["family"], r["replica"], C.frac(r["fee"])
        ck("bridge_record", key not in br, "unique bridge record")
        br[key] = r
    ck("bridge_panel", set(br) == {(f, r, feeval) for f, r in expected_ids for feeval in FEES}, "480 complete bridge mappings")
    expected_comps = {f"{w}:{f}:{n}" for w in words if w != BASE for f in FEES for n in BRIDGE_NAMES.values()}
    ck("bridge_panel", len(expected_comps) == 810 and set(bridge["path_comparisons"]) == expected_comps, "810 complete saved log tables")
    rows, checked_comps = [], set()
    samples_total = prefix_total = accepted_total = 0
    accepted_by_family = {f: 0 for f in C.FAMILIES}
    for r in records:
        subject = r["family"], r["replica"]
        old = originals[subject]
        a, c = old["alternate_word"], old["shrink_word"]
        d = c+C.sign(BASE-c)*(abs(BASE-c)//4)
        ck("risk_subject", all(type(r[k]) is type(old[k]) and r[k] == old[k] for k in
           ("family", "replica", "alternate_word", "shrink_word")) and type(r["risk_boundary_word"]) is int and
           r["risk_boundary_word"] == d, "original a/c/d identities")
        accepted, n = r["accepted"], r["samples"]
        ck("risk_stop", type(accepted) is bool and type(n) is int and n in panel["checkpoints"] and
           [p["n"] for p in r["prefixes"]] == [v for v in panel["checkpoints"] if v <= n] and
           (accepted or n == 16384) and r["first_crossing_n"] == (n if accepted else None), "first-crossing original stop")
        for i, p in enumerate(r["prefixes"]):
            ck("risk_stop", type(p["accepted"]) is bool and p["accepted"] == (accepted and i == len(r["prefixes"])-1) and
               p["id"] == f"fresh_{subject[0]}_{subject[1]}_{p['n']}", "all original prefix identities")
        prod = r["exact_final_product"]
        ck("risk_saved_gate", prod["native_implies_exact"] is True and prod["normalized_at_most_C_times_exact"] is True and
           (not accepted or prod["exact_threshold_passes"] is True), "retain prior exact-product review; do not re-run gate")
        proposed = [LO, d] if c < BASE else [d, HI]
        effective = proposed if accepted else [LO, HI]
        ck("risk_domain", len(r["fees"]) == 5 and [v["fee"] for v in r["fees"]] == [enc(f) for f in FEES] and
           all(v["risk_domain_words"] == proposed for v in r["fees"]), "all original hypothetical conditional domains")
        truth = C.TRUTH[subject[0]]
        ck("risk_truth", r["risk_domain_contains_known_law"] is (proposed[0] <= truth <= proposed[1]),
           "saved simulation truth check is not used to select the effective domain")
        samples_total += n
        prefix_total += len(r["prefixes"])
        accepted_total += int(accepted)
        accepted_by_family[subject[0]] += int(accepted)
        for f, old_fee in zip(FEES, r["fees"]):
            key = f"{c}:{f}"
            new_c, old_c = paths[c, f]
            new_b, old_b = paths[BASE, f]
            nc, oc = ids[c, f]
            nb, ob = ids[BASE, f]
            pairs = {"old_vs_old": (old_c, old_b, oc, ob),
                     "fee_aware_vs_same_parameter_old": (new_c, old_c, nc, oc),
                     "fee_aware_vs_old_midpoint": (new_c, old_b, nc, ob),
                     "fee_aware_vs_fee_matched_midpoint": (new_c, new_b, nc, nb)}
            saved = br[subject[0], subject[1], f]
            expected_domain = {"a": a, "c": c, "d": d, "saved_gate_accepted": accepted,
                               "proposed_domain_words": proposed, "effective_domain_words": effective,
                               "source": "saved_single_side_event" if accepted else "unshrunk_declared_domain"}
            ck("bridge_record", equal(saved["risk"], expected_domain) and saved["saved_risk_record_sha256"] == C.digest(r) and
               saved["samples_already_consumed"] == n and saved["first_crossing_n"] == r["first_crossing_n"] and
               equal(saved["original_fee_record"], old_fee) and saved["policy_key"] == key and saved["disposition"] == "HOLD" and
               saved["complete_cost_eligible"] is False and saved["deployment_authorized"] is False,
               "same subject, complete original fee record, effective domain and HOLD")
            own = {}
            for name, (cand, base, cand_id, base_id) in pairs.items():
                log_paths = [logs.log(v/u) for v, u in zip(cand, base)]
                end, worst = C.endpoints(log_paths, effective, catalog)
                true_value = C.weighted(log_paths, C.law(catalog, truth), Q*D, Q*D)
                item = {"candidate_policy_sha256": cand_id, "baseline_policy_sha256": base_id,
                        "effective_domain_words": effective, "endpoint_q128": [ei(v) for v in end], "minimum_q128": ei(worst),
                        "positive_lower": worst[0] > 0, "negative_minimum_upper": worst[1] < 0,
                        "original_accepted_and_positive_lower": accepted and worst[0] > 0,
                        "known_simulation_law_value_q128": ei(true_value),
                        "known_simulation_law_in_effective_domain": effective[0] <= truth <= effective[1],
                        "nonfee_cost_upper": None, "disposition": "HOLD"}
                if name == "old_vs_old":
                    hyp_end, hyp_min = C.endpoints(log_paths, proposed, catalog)
                    saved_min = iv([old_fee["conditional_lower_q128"], old_fee["conditional_upper_q128"]])
                    ck("old_conditional_consistency", C.overlap(hyp_min, saved_min), "480 old conditional intervals, no containment inference")
                    ck("old_fee_flags", old_fee["strictly_positive_fee_only_lower"] is (saved_min[0] > 0) and
                       old_fee["new_risk_gate_and_positive_fee_only_lower"] is (accepted and saved_min[0] > 0) and
                       old_fee["nonfee_costs_measured"] is False and old_fee["owner_adoption_eligible"] is False and
                       old_fee["additional_cost_must_be_strictly_below_q128"] == old_fee["conditional_lower_q128"],
                       "original flags and sufficient-cost margin retained")
                    item["original_hypothetical_domain_review"] = {"domain_words": proposed, "endpoint_q128": [ei(v) for v in hyp_end],
                          "minimum_q128": ei(hyp_min), "saved_minimum_q128": ei(saved_min), "enclosures_intersect": True,
                          "containment_proved": False, "domain_qualified_by_original_gate": accepted}
                else:
                    bn = BRIDGE_NAMES[name]
                    comp_key = f"{key}:{bn}"
                    prior = bridge["path_comparisons"][comp_key]
                    if comp_key not in checked_comps:
                        ck("bridge_log_identity", prior["candidate_policy_sha256"] == cand_id and prior["baseline_policy_sha256"] == base_id and
                           len(prior["path_log_intervals_q128"]) == 32, "complete saved path-log subject")
                        for v, u in zip(log_paths, prior["path_log_intervals_q128"]):
                            ck("bridge_log_consistency", C.overlap(v, iv(u)), "independent and saved log enclosures intersect")
                        checked_comps.add(comp_key)
                    bc = saved["comparisons"][bn]
                    ck("bridge_endpoint", bc["path_comparison"] == comp_key and len(bc["endpoints"]) == 2 and
                       [v["word"] for v in bc["endpoints"]] == effective, "same actual effective-domain endpoints")
                    prior_end = [iv([v["lower_q128"], v["upper_q128"]]) for v in bc["endpoints"]]
                    for v, u in zip(end, prior_end):
                        ck("bridge_endpoint_consistency", C.overlap(v, u), "endpoint overlap is consistency only")
                    prior_min = iv([bc["minimum_lower_q128"], bc["minimum_upper_q128"]])
                    ck("bridge_minimum", prior_min == (min(v[0] for v in prior_end), min(v[1] for v in prior_end)) and
                       bc["conditional_gross_lower_positive"] is (prior_min[0] > 0) and C.overlap(worst, prior_min), "saved minimum/flag/consistency")
                    item["original_saved_minimum_q128"] = ei(prior_min)
                    item["saved_interval_consistency"] = True
                own[name] = item
            rows.append({"family": subject[0], "replica": subject[1], "fee": enc(f),
                         "a_word": a, "c_policy_word": c, "d_gate_word": d, "baseline_word": BASE,
                         "original_learning_accepted": old["accepted"], "original_risk_R2_accepted": accepted,
                         "proposed_domain_words": proposed, "effective_domain_words": effective,
                         "original_fee_record": old_fee, "comparisons": own, "disposition": "HOLD",
                         "complete_cost_eligible": False, "owner_adoption_eligible": False})
    ck("complete_counts", len(rows) == 480 and checked_comps == expected_comps and samples_total == 1449984 and
       prefix_total == 657 and accepted_total == 46 and accepted_by_family == {"quarter": 23, "half": 0, "three_quarters": 23},
       "entire original panel and original statistical facts")
    ck("old_summary", {s: sum(v["status"] == s for v in fee["decisions"]) for s in fee["status_counts"]} == fee["status_counts"] and
       fee["matched_baseline_proved_discrete_optimal"] is True, "all original decision status counts")
    summary, prior_summary = [], {}
    for family in C.FAMILIES:
        for f in FEES:
            group = [r for r in rows if r["family"] == family and C.frac(r["fee"]) == f]
            ck("summary_subject", len(group) == 32, "all 32 records per family/fee")
            summary.append({"family": family, "fee": enc(f), "records": 32, "original_risk_acceptances": accepted_by_family[family],
                "comparisons": {name: {
                    "positive_effective_domain_lower": sum(r["comparisons"][name]["positive_lower"] for r in group),
                    "negative_effective_domain_minimum_upper": sum(r["comparisons"][name]["negative_minimum_upper"] for r in group),
                    "original_accepted_and_positive_lower": sum(r["comparisons"][name]["original_accepted_and_positive_lower"] for r in group),
                    "zero_minimum": sum(r["comparisons"][name]["minimum_q128"] == ["0", "0"] for r in group),
                } for name in COMPARISONS}, "all_HOLD": True})
            saved_group = [br[family, i, f] for i in range(32)]
            prior_summary[family, f] = {"family": family, "fee": enc(f), "records": 32, "saved_risk_acceptances": accepted_by_family[family],
                "comparisons": {name: {
                    "positive_effective_domain_lower": sum(int(r["comparisons"][name]["minimum_lower_q128"]) > 0 for r in saved_group),
                    "negative_effective_domain_upper": sum(int(r["comparisons"][name]["minimum_upper_q128"]) < 0 for r in saved_group),
                    "saved_accepted_and_positive_lower": sum(r["risk"]["saved_gate_accepted"] and
                        int(r["comparisons"][name]["minimum_lower_q128"]) > 0 for r in saved_group)
                } for name in BRIDGE_NAMES.values()}, "HOLD": 32}
    ck("bridge_summary", len(bridge["summary"]) == 15 and
       len({(r["family"], C.frac(r["fee"])) for r in bridge["summary"]}) == 15, "complete prior summary subjects")
    for r in bridge["summary"]:
        ck("bridge_summary", equal(r, prior_summary[r["family"], C.frac(r["fee"])]), "all prior signed summary counts")
    costs = bridge["full_cost_requirements"]
    ck("cost_scope", costs["future_uses"] is None and costs["actual_forecast_qualification"] is None and
       costs["original_owner_next_use_receipt"] is None and all(equal(v, {"one_time": None, "per_use_upper": None})
       for v in costs["costs"].values()), "unknown costs/use/owner remain unknown")
    result = {
        "schema": "hepta.fee-risk-saved-independent-review.r0", "status": "passed_saved_data_review",
        "scope": "post hoc exact saved-policy composition, not new statistical replication",
        "checks": A.result(), "log_arithmetic": logs.stats(), "input_identities": pins,
        "actual_counts": {"parameter_words": 55, "saved_Q16_actions_and_full_buffers": 1705,
            "certified_saved_fee_actions": 8525, "policy_trees": 275, "new_wealth_paths": 8800, "old_wealth_paths": 8800,
            "wealth_step_factors": 88000, "original_risk_records": 96, "fee_rows": 480,
            "effective_domain_comparisons": 1920, "effective_endpoint_values": 3840, "known_simulation_law_values": 1920,
            "original_conditional_domain_checks": 480, "original_conditional_endpoint_values": 960,
            "saved_bridge_path_tables": 810, "saved_bridge_path_log_checks": 25920,
            "saved_bridge_endpoint_checks": 2880, "accepted_single_side_rows": 230, "unaccepted_full_domain_rows": 250,
            "neighbor_slots": neighbor_slots, "neighbor_endpoint_values": neighbor_endpoints,
            "conditionally_robust_actions": sum(r["conditional_unique_grid_optimum"] for r in robustness),
            "not_certified_robust_actions": sum(not r["conditional_unique_grid_optimum"] for r in robustness)},
        "original_risk_facts": {"acceptances": accepted_by_family, "native_calls": risk["original_call_counts"],
            "already_consumed_episodes": samples_total, "already_saved_review_checks": risk["checks"]},
        "risk_budget": {"series_id": panel["series_id"], "original_round": 0, "already_spent_round_budget": [1, 40],
            "candidate_budget": [1, 3840], "series_total": [1, 20], "next_unused_round": 1,
            "new_budget_consumed": 0, "acceptance_flags_changed": 0},
        "records": rows, "summary": summary, "original_bridge_summary_preserved": bridge["summary"],
        "original_full_domain_fee_summary_not_substituted": fee["summary"],
        "original_fee_decision_status_counts": fee["status_counts"],
        "interval_consistency_is_not_containment": True, "all_HOLD": True,
        "new_samples": 0, "new_fits": 0, "new_policy_selections": 0, "new_calibration_calls": 0,
        "new_independent_risk_evidence": 0, "original_numerical_module_imports": 0,
        "HIA_calls": 0, "owner_adoptions": 0, "nonfee_costs_measured": False, "nonfee_cost_upper": None,
        "future_uses": None, "complete_cost_eligible": 0,
        "limitations": [
            "The D5 component catalog is an already qualified exact input; its latent oracle is not regenerated.",
            "Only accepted records inherit the single-side coverage domain; other rows use the full original interval.",
            "The prior e-process premise requires the original correctly specified future conditional law; IID and deployed causality are not proved here.",
            "The minimum upper endpoint encloses the worst value, not all values throughout the interval.",
            "A positive lower bound is a sufficient remaining-cost margin, not the largest affordable cost or owner approval.",
            "Fees already inside wealth must not be subtracted again; nonfee costs and future use remain unknown.",
            "Neighbor robustness is conditional on a causal probability within the frozen epsilon; it is not an HIA or forecast proof.",
            "No unqualified 54-model native result is inferred from the seven original mapping fixtures."
        ]}
    return {
        "RESULT_R0.json": result,
        "ACTION_CERTIFICATES_R0.json": {"schema": "hepta.saved-fee-action-certificate.r0", "certificates": certificates,
             "meaning": "certify existing saved choices; no newly selected policy"},
        "POLICY_WEALTH_REVIEW_R0.json": {"schema": "hepta.saved-fee-wealth-review.r0", "policies": policies},
        "ADJACENT_ROBUSTNESS_R0.json": {"schema": "hepta.saved-fee-adjacent-robustness.r0", "probability_epsilon": enc(epsilon),
             "bound_source": pins[NAMES["bound"]], "original_conditions": conditions,
             "endpoint_coordinates": "saved exact_probability minus/plus the single epsilon, without clipping",
             "conditional_only_not_new_forecast_or_native_qualification": True, "records": robustness},
    }
