"""Deterministic post-processing of pinned D5 risk and fee-aware policy records."""
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

Q, K, D = 1 << 24, 1 << 16, 7372800
FULL_DOMAIN = [Q // 4, 3 * Q // 4]
COMPARISONS = ("same_model_old_RNE", "old_global_baseline", "fee_aware_global_baseline")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def verified_bytes(path, pin):
    raw = path.read_bytes()
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
         "pinned bytes changed: " + str(path))
    return raw


def risk_domain(record, frozen, panel):
    """Validate identity/stopping, then retain the full domain unless this gate accepted."""
    for key in ("family", "replica", "alternate_word", "shrink_word"):
        need(type(record[key]) is type(frozen[key]) and record[key] == frozen[key], "risk subject mismatch")
    a, c, b = frozen["alternate_word"], frozen["shrink_word"], Q // 2
    need(type(a) is int and type(c) is int and FULL_DOMAIN[0] <= a <= FULL_DOMAIN[1], "invalid parameter")
    expected_c = b + (1 if a >= b else -1) * (abs(a-b) // 2)
    d = c + (1 if b >= c else -1) * (abs(b-c) // 4)
    need(c == expected_c and type(record["risk_boundary_word"]) is int
         and record["risk_boundary_word"] == d, "frozen a/c/d recipe mismatch")
    need(type(panel["series_round"]) is int and panel["series_round"] == 0 and panel["candidate_error_budget"] == [1, 3840]
         and panel["round_error_budget"] == [1, 40] and panel["threshold"] == 3840,
         "original risk budget changed")
    accepted, n = record["accepted"], record["samples"]
    need(type(accepted) is bool and type(n) is int and n in panel["checkpoints"], "invalid stopping data")
    prefix = record["prefixes"]
    need([p["n"] for p in prefix] == [v for v in panel["checkpoints"] if v <= n], "missing/reordered prefix")
    for index, p in enumerate(prefix):
        need(type(p["accepted"]) is bool and p["accepted"] == (accepted and index == len(prefix)-1),
             "first crossing was changed")
        need(p["id"] == f"fresh_{record['family']}_{record['replica']}_{p['n']}", "prefix subject mismatch")
    need(record["first_crossing_n"] == (n if accepted else None), "stopping receipt mismatch")
    exact = record["exact_final_product"]
    need(exact["native_implies_exact"] is True and exact["normalized_at_most_C_times_exact"] is True
         and (not accepted or exact["exact_threshold_passes"] is True), "saved exact-gate review missing")
    need(c != b or not accepted, "NoUpdate cannot narrow a domain")
    proposed = [FULL_DOMAIN[0], d] if c < b else [d, FULL_DOMAIN[1]]
    if c == b:
        proposed = list(FULL_DOMAIN)
    need(all(row["risk_domain_words"] == proposed for row in record["fees"]), "published domain mismatch")
    return {"a": a, "c": c, "d": d, "saved_gate_accepted": accepted,
            "proposed_domain_words": proposed, "effective_domain_words": proposed if accepted else list(FULL_DOMAIN),
            "source": "saved_single_side_event" if accepted else "unshrunk_declared_domain"}


def path_wealth(actions, fee, numerical):
    need(set(actions) == {(depth, prefix) for depth in range(5) for prefix in range(1 << depth)},
         "complete 31-prefix policy required")
    values = []
    for history in range(32):
        value = F(1)
        for depth in range(5):
            word = actions[depth, history >> (5-depth)]
            need(type(word) is int and -K < word < K, "invalid Q16 action")
            factor = numerical.multiplier(word, 1 if history >> (4-depth) & 1 else -1, fee)
            need(factor > 0, "nonpositive wealth on a supported path")
            value *= factor
        values.append(value)
    return values


def endpoint_bounds(intervals, domain, catalog, log_reference):
    need(len(intervals) == 32 and len(domain) == 2 and all(type(x) is int for x in domain)
         and FULL_DOMAIN[0] <= domain[0] <= domain[1] <= FULL_DOMAIN[1], "invalid endpoint subject")
    endpoints = []
    for theta in domain:
        weights = [((Q-theta)*u + theta*v, Q*D) for u, v in catalog]
        lo, hi = log_reference.weighted_sum(intervals, weights)
        endpoints.append({"word": theta, "lower_q128": str(lo), "upper_q128": str(hi)})
    return {"endpoints": endpoints, "minimum_lower_q128": str(min(int(x["lower_q128"]) for x in endpoints)),
            "minimum_upper_q128": str(min(int(x["upper_q128"]) for x in endpoints))}


def main(output, risk_directory=None):
    if output.exists():
        raise FileExistsError("preserve prior bridge output")
    start, root = time.monotonic(), Path(__file__).resolve().parent
    protocol_raw = (root / "PROTOCOL_R0.json").read_bytes()
    protocol = json.loads(protocol_raw)
    risk_directory = root.parent / "risk_boundary_r0" if risk_directory is None else risk_directory
    for name, pin in protocol["pins"].items():
        verified_bytes(root/name, pin)
    provenance = json.loads((root / "INPUT_PROVENANCE_R0.json").read_bytes())
    inputs = {name: json.loads(verified_bytes(risk_directory/pin["relative_path"], pin))
              for name, pin in provenance.items()}
    frozen, risk = inputs["FROZEN_CANDIDATES_R0.json"], inputs["SAVED_RISK_REVIEW_R3.json"]
    original, risk_protocol = inputs["RISK_ORIGINAL_RESULT_R2.json"], inputs["RISK_PROTOCOL_R0.json"]
    panel = risk_protocol["fresh_panel"]
    fee_raw = gzip.decompress((root / "../fee_aware_action_r0/RESULT_R0.json.gz").read_bytes())
    need(len(fee_raw) == protocol["fee_result"]["bytes"]
         and hashlib.sha256(fee_raw).hexdigest() == protocol["fee_result"]["sha256"], "fee result identity mismatch")
    fee_saved = json.loads(fee_raw)
    fee_execution = json.loads((root / "../fee_aware_action_r0/EXECUTION_R0.json").read_bytes())
    fee_protocol = json.loads((root / "../fee_aware_action_r0/PROTOCOL_R0.json").read_bytes())
    need(fee_execution["exit_code"] == 0 and fee_execution["result"] == protocol["fee_result"]
         and fee_protocol["source_sha256"] == fee_saved["source_sha256"]
         and fee_protocol["frozen_input_sha256"] == protocol["original_frozen_sha256"], "fee execution binding mismatch")
    spec = importlib.util.spec_from_file_location("saved_risk_fee_reference", root/"../fee_aware_action_r0/fee_aware_action.py")
    numerical = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(numerical)
    G = numerical.G
    need((G.A.Q, G.A.ACTION_Q, G.A.D5) == (Q, K, D), "numerical ABI mismatch")
    catalog = frozen["catalog"]
    G.A.validate(catalog, Q//2, 0, 0)
    need(frozen["origin"]["sha256"] == risk["original_input_identities"]["old_frozen"]["sha256"]
         == protocol["original_frozen_sha256"], "original candidate source mismatch")
    need(risk["scientific_protocol"] == {k: provenance["RISK_PROTOCOL_R0.json"][k] for k in ("bytes", "sha256")},
         "risk protocol binding mismatch")
    need(risk_protocol["inputs"]["FROZEN_CANDIDATES_R0.json"] == {
        k: provenance["FROZEN_CANDIDATES_R0.json"][k] for k in ("bytes", "sha256")}, "risk candidate binding mismatch")
    need(original["inputs_before"] == original["inputs_after"] and original["fresh_panel_summary"] == risk["families"],
         "original execution/review disagree")
    controls, outer = risk["original_controls_verified"], risk["original_saved_outer"]
    need(controls["provider_exit_code"] == 0 and controls["provider_stopped"] is True
         and controls["provider_process_group_alive"] is False and outer["child_returncode"] == 0
         and outer["group_observed_empty"] is True and risk["checks"]["failed"] == 0,
         "published terminal/review incomplete")
    need(risk["complete_cost_eligible"] == risk["owner_adoptions"] == 0, "unexpected prior adoption")
    fees = [F(*map(int, pair)) for pair in panel["fee_fractions"]]
    need([G.encoded(f) for f in fees] == protocol["fees"], "fee panel changed")
    subjects = {(r["family"], r["replica"]): r for r in frozen["records"]}
    records = risk["fresh_records"]
    need(len(subjects) == len(records) == 96 and set(subjects) == {(r["family"], r["replica"]) for r in records},
         "incomplete risk subjects")
    need(sum(r["samples"] for r in records) == risk["original_fresh_validation_episodes"] == 1449984,
         "saved sample accounting changed")
    domains = [risk_domain(r, subjects[r["family"], r["replica"]], panel) for r in records]
    words = sorted({Q//2} | {r["shrink_word"] for r in frozen["records"]})
    grouped = {(w, f): {} for w in words for f in fees}
    for decision in fee_saved["decisions"]:
        key = decision["model_word"], F(*map(int, decision["fee"]))
        prefix = decision["depth"], decision["prefix"]
        need(key in grouped and prefix not in grouped[key], "duplicate/unexpected saved action")
        grouped[key][prefix] = decision
    policies, decoded = {}, {}
    for (word, fee), decisions in grouped.items():
        key = f"{word}:{fee}"
        old, new = {}, {}
        masses = [(Q-word)*u + word*v for u, v in catalog]
        for prefix, decision in decisions.items():
            old[prefix], new[prefix] = decision["baseline_action_word"], decision["selected_action_word"]
            expected = G.A.evaluate(catalog, word, *prefix)
            need(old[prefix] == int(expected["quantized_action"]*K), "old RNE behavior mismatch")
            depth, history = prefix
            selected = [m for i, m in enumerate(masses) if i >> (5-depth) == history]
            probability = F(sum(selected[len(selected)//2:]), sum(selected))
            need(F(*map(int, decision["probability"])) == probability, "policy conditional law mismatch")
        new_paths, old_paths = path_wealth(new, fee, numerical), path_wealth(old, fee, numerical)
        saved = fee_saved["policy_paths"][key]
        need(new_paths == [F(*map(int, x)) for x in saved["new_wealth"]]
             and old_paths == [F(*map(int, x)) for x in saved["old_wealth"]], "saved complete wealth mismatch")
        identity = {"model_word": word, "fee": G.encoded(fee), "catalog_sha256": digest(catalog),
                    "fee_result_sha256": protocol["fee_result"]["sha256"]}
        new_id = digest({**identity, "rule": "fee_aware", "actions": [[*p, new[p]] for p in sorted(new)]})
        old_id = digest({**identity, "rule": "old_RNE", "actions": [[*p, old[p]] for p in sorted(old)]})
        policies[key] = {**identity, "actions_q16": [[*p, new[p]] for p in sorted(new)],
                         "old_RNE_actions_q16": [[*p, old[p]] for p in sorted(old)],
                         "new_wealth": saved["new_wealth"], "old_wealth": saved["old_wealth"],
                         "policy_sha256": new_id, "old_RNE_policy_sha256": old_id}
        decoded[key] = new_paths, old_paths
    need(len(policies) == 275 and len(fee_saved["decisions"]) == 8525, "policy panel incomplete")
    comparisons, rows = {}, []
    for record, domain in zip(records, domains):
        need([r["fee"] for r in record["fees"]] == [G.encoded(f) for f in fees], "saved fee mapping changed")
        for fee, original_fee in zip(fees, record["fees"]):
            key, base_key = f"{domain['c']}:{fee}", f"{Q//2}:{fee}"
            candidate, same_old = decoded[key]
            new_base, old_base = decoded[base_key]
            baselines = [(same_old, policies[key]["old_RNE_policy_sha256"]),
                         (old_base, policies[base_key]["old_RNE_policy_sha256"]),
                         (new_base, policies[base_key]["policy_sha256"])]
            results = {}
            for name, (baseline, baseline_id) in zip(COMPARISONS, baselines):
                comp_key = key + ":" + name
                if comp_key not in comparisons:
                    ratios = [a/b for a, b in zip(candidate, baseline)]
                    intervals = [G.L.log_ratio(r.numerator, r.denominator) for r in ratios]
                    comparisons[comp_key] = {"candidate_policy_sha256": policies[key]["policy_sha256"],
                        "baseline_policy_sha256": baseline_id, "path_log_intervals_q128": [list(map(str, p)) for p in intervals]}
                intervals = [tuple(map(int, p)) for p in comparisons[comp_key]["path_log_intervals_q128"]]
                bounds = endpoint_bounds(intervals, domain["effective_domain_words"], catalog, G.L)
                results[name] = {"path_comparison": comp_key, **bounds,
                                 "conditional_gross_lower_positive": int(bounds["minimum_lower_q128"]) > 0}
            rows.append({"family": record["family"], "replica": record["replica"], "fee": G.encoded(fee),
                "saved_risk_record_sha256": digest(record), "first_crossing_n": record["first_crossing_n"],
                "samples_already_consumed": record["samples"], "risk": domain, "policy_key": key,
                "original_fee_record": original_fee, "comparisons": results, "disposition": "HOLD",
                "complete_cost_eligible": False, "deployment_authorized": False})
    summary = []
    for family in panel["families"]:
        for fee in fees:
            group = [r for r in rows if r["family"] == family and r["fee"] == G.encoded(fee)]
            summary.append({"family": family, "fee": G.encoded(fee), "records": len(group),
                "saved_risk_acceptances": sum(r["risk"]["saved_gate_accepted"] for r in group),
                "comparisons": {name: {
                    "positive_effective_domain_lower": sum(r["comparisons"][name]["conditional_gross_lower_positive"] for r in group),
                    "negative_effective_domain_upper": sum(int(r["comparisons"][name]["minimum_upper_q128"]) < 0 for r in group),
                    "saved_accepted_and_positive_lower": sum(r["risk"]["saved_gate_accepted"] and r["comparisons"][name]["conditional_gross_lower_positive"] for r in group)
                } for name in COMPARISONS}, "HOLD": len(group)})
    result = {"schema": "hepta.saved-risk-fee-aware-bridge.r0", "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
        "input_provenance": provenance, "series_id": panel["series_id"], "reused_round": 0,
        "already_consumed_round_budget": [1, 40], "candidate_budget": [1, 3840], "new_validation_budget_consumed": 0,
        "policy_count": len(policies), "record_count": len(rows), "policies": policies,
        "path_comparisons": comparisons, "records": rows, "summary": summary,
        "full_cost_requirements": {"unit": G.UNIT, "future_uses": None,
            "costs": {name: {"one_time": None, "per_use_upper": None} for name in G.CATEGORIES},
            "sufficient_condition": "N*L > C0 + N*c under the same future conditional law",
            "actual_forecast_qualification": None, "original_owner_next_use_receipt": None},
        "new_samples": 0, "new_fits": 0, "new_independent_risk_evidence": 0, "native_calls": 0, "owner_adoptions": 0,
        "all_HOLD": all(r["disposition"] == "HOLD" for r in rows), "elapsed_seconds": time.monotonic()-start,
        "scope": "pinned saved-event conditional post-processing, not independent risk requalification or deployment"}
    need(len(rows) == 480 and result["all_HOLD"], "complete retained mapping required")
    for name, pin in protocol["pins"].items():
        verified_bytes(root/name, pin)
    for pin in provenance.values():
        verified_bytes(risk_directory/pin["relative_path"], pin)
    raw = canonical(result) + b"\n"
    need(len(raw) <= protocol["output_limit_bytes"], "output limit exceeded")
    with output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"records": len(rows), "policies": len(policies), "all_HOLD": True,
                      "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "summary": summary}))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else None)
