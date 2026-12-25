"""Two disjoint fixed-C phases. Functions are inert until the reviewed entry calls them."""
from fractions import Fraction as F

import fixed_path
import path_reference
import terminal_box as tb
from stage_format import (ALPHA, WorkBudgetExceeded, actions, cached_pmf, fraction,
                          pin, pmf_rows, raw_json, restore_collection, restore_witness,
                          unique_json, wire)

CANDIDATE_ROLES = {
    "world", "own_graph", "joint_C_actions", "e6_actions", "r3_actions",
    "C_own_pmf", "e6_own_pmf", "r3_own_pmf"}
EVALUATION_ROLES = {
    "world_with_evaluation_laws", "prior_C_graph_identity", "prior_C_maximum_witness",
    "e6_learned_pmf", "e6_independent_pmf", "r3_learned_pmf", "r3_independent_pmf",
    "joint_C_learned_pmf", "joint_C_independent_pmf"}


def allowed_world(world):
    tb.need(set(world) == {"public", "states", "masks", "root"}, "own-only allowed world")
    tb.need(0 < len(world["states"]) <= 5461 and world["root"] == 0, "fixed graph axis cap")
    return world


def all_atoms(rows):
    atoms = sorted({r["fee"] + d for r in rows
                    for d in ((F(-1), F(0), F(1)) if r["can_commit"] else (F(0),))})
    tb.need(0 < len(atoms) <= tb.MAX_ETA, "complete finite eta support")
    return atoms


def solve_bounded(rows, cap, work, counts):
    tb.validate(rows, ALPHA)
    tb.bounded(cap)
    atoms, completed, best = all_atoms(rows), [], None
    stop = None
    for eta in atoms:
        counts["eta_requested"] += 1
        try:
            work()
            item = tb.solve_eta(rows, ALPHA, cap, eta)
            counts["eta_returned"] += 1
            work()
            tb.verify_eta(rows, ALPHA, cap, item)
            counts["eta_verified"] += 1
        except WorkBudgetExceeded as exc:
            stop = str(exc)
            break
        completed.append(item)
        if item["feasible"] and (best is None or item["mean"] > best["mean"]):
            best = dict(item)
    complete = len(completed) == len(atoms)
    risk_floor = min((x["minimum_eta_risk"] for x in completed), default=None)
    if complete:
        tb.need((risk_floor > cap) == (best is None), "global family feasibility")
    status = "OPTIMAL" if complete and best is not None else (
        "INFEASIBLE" if complete else "INCOMPLETE")
    pmf = None
    if best is not None:
        distribution = tb.payoff_pmf(rows, best["decisions"])
        best["cvar"] = tb.cvar(distribution, ALPHA)
        tb.need(tb.mean(distribution) == best["mean"] and
                best["cvar"] <= best["eta_risk"] <= cap, "selected complete payoff")
        pmf = pmf_rows(distribution)
    upper = tb.bounded(-tb.exact_sum(r["mass"] * r["fee"] for r in rows) +
        tb.exact_sum(r["mass"] * (2 * r["correct"] - 1) for r in rows if tb.enabled(r)))
    return dict(status=status, best=best, eta_count=len(atoms),
                eta_completed=len(completed), eta_witnesses=completed,
                exact_minimum_family_CVaR=risk_floor if complete else None,
                selected_complete_payoff=pmf, resource_stop=stop,
                feasible_lower_bound=None if best is None else best["mean"],
                upper_bound=(None if status == "INFEASIBLE" else
                             best["mean"] if status == "OPTIMAL" else upper),
                information_collection_or_stopping_changes=0)


def verify_saved_solution(rows, cap, saved, work, counts):
    tb.validate(rows, ALPHA)
    atoms = all_atoms(rows)
    witnesses = [restore_witness(x) for x in saved["eta_witnesses"]]
    tb.need(saved["eta_count"] == len(atoms) and
            saved["eta_completed"] == len(witnesses) <= len(atoms), "saved eta axes")
    best = None
    for index, item in enumerate(witnesses):
        work()
        tb.need(item["eta"] == atoms[index], "ordered completed eta prefix")
        counts["saved_eta_witness_checks"] += 1
        tb.verify_eta(rows, ALPHA, cap, item)
        if item["feasible"] and (best is None or item["mean"] > best["mean"]):
            best = dict(item)
    complete = len(witnesses) == len(atoms)
    expected_status = "OPTIMAL" if complete and best is not None else (
        "INFEASIBLE" if complete else "INCOMPLETE")
    tb.need(saved["status"] == expected_status, "saved solver status")
    tb.need((saved["resource_stop"] is None) == complete, "resource stop identity")
    floor = min((x["minimum_eta_risk"] for x in witnesses), default=None)
    if complete:
        tb.need(fraction(saved["exact_minimum_family_CVaR"]) == floor and
                ((floor > cap) == (best is None)), "saved full-family feasibility")
    else:
        tb.need(saved["exact_minimum_family_CVaR"] is None, "no partial global floor")
    if best is None:
        tb.need(saved["best"] is None and saved["selected_complete_payoff"] is None and
                saved["feasible_lower_bound"] is None, "absent feasible candidate")
    else:
        distribution = tb.payoff_pmf(rows, best["decisions"])
        best["cvar"] = tb.cvar(distribution, ALPHA)
        tb.need(restore_witness(saved["best"]) == best and
                saved["selected_complete_payoff"] == wire(pmf_rows(distribution)) and
                fraction(saved["feasible_lower_bound"]) == best["mean"],
                "first maximal saved eta candidate")
    full_mean = tb.bounded(-tb.exact_sum(r["mass"] * r["fee"] for r in rows) +
        tb.exact_sum(r["mass"] * (2 * r["correct"] - 1) for r in rows if tb.enabled(r)))
    upper = None if expected_status == "INFEASIBLE" else (
        best["mean"] if expected_status == "OPTIMAL" else full_mean)
    tb.need(saved["upper_bound"] is None if upper is None else
            fraction(saved["upper_bound"]) == upper, "saved upper bound")
    tb.need(saved["information_collection_or_stopping_changes"] == 0, "fixed path family")
    return best


def original_policy(rows):
    return {r["key"]: F(int(r["can_commit"])) for r in rows}


def baseline_summary(item):
    return {k: item[k] for k in ("mean", "cvar", "calls")}


def construct(case, payload, work, counts):
    refs = case["candidate_files"]
    tb.need(set(refs) == CANDIDATE_ROLES, "candidate input allowlist")
    world, world_raw = payload.json(refs["world"])
    allowed_world(world)
    graph, graph_raw = payload.json(refs["own_graph"])
    n = len(world["states"])
    a, a_raw = actions(payload, refs["joint_C_actions"], world["masks"])
    for role in ("e6_actions", "r3_actions"):
        actions(payload, refs[role], world["masks"])
    baselines = {
        name: cached_pmf(payload, refs[role], n) for name, role in
        (("C", "C_own_pmf"), ("e6", "e6_own_pmf"), ("r3", "r3_own_pmf"))}
    cap = min(baselines["e6"]["cvar"], baselines["r3"]["cvar"])
    counts["fixed_path_forward_requested"] += 1
    collection = fixed_path.collect(world, graph, a, work)
    counts["fixed_path_forward_completed"] += 1
    original = tb.payoff_pmf(collection["rows"],
                             [F(int(r["can_commit"])) for r in collection["rows"]])
    tb.need(original == baselines["C"]["payoff"] and
            collection["calls"] == baselines["C"]["calls"], "cached C PMF/calls identity")
    solution = solve_bounded(collection["rows"], cap, work, counts)
    return dict(schema="fixed-c-candidate-v2", outcome=solution["status"],
                index=case["index"], case_id=case["case_id"], group=case["group"],
                split=case["split"], source_stage=case["source_stage"], states=n,
                inputs=refs, own_world_raw=pin(world_raw), own_graph_raw=pin(graph_raw),
                own_graph_canonical=pin(raw_json(graph)), C_actions=pin(a_raw),
                C_actions_hex=a_raw.hex(), collection=collection, solution=solution,
                own_risk_cap=cap,
                own_baselines={k: baseline_summary(v) for k, v in baselines.items()},
                zero_own_mass_default="STOP", alpha=ALPHA, extra_price=F(0),
                Actor=0, Bellman_max_DP=0, new_worlds=0,
                original_196_weight_equivalence=False, production_NDU=False)


def validate_prior_receipts(identity, witness, graph, graph_raw, n):
    # This is a binding check of already published receipts, not a new max DP.
    tb.need(type(identity) is dict and type(witness) is dict,
            "saved prior graph and Bellman receipts")
    tb.need(witness["passed"] is True and witness["states"] == n and
            witness["new_maxDP"] == 0, "prior full Bellman witness outcome")
    tb.need(identity == {
        "equal": True, "candidate_raw": pin(graph_raw), "evaluation_raw": pin(graph_raw),
        "scope": "legacy terminal-word canonical graph only"},
        "prior graph receipt complete identity")
    tb.need(type(witness["legal_Q"]) is int and n <= witness["legal_Q"] <= 6 * n and
            type(witness["edge_terms"]) is int and witness["edge_terms"] >= 0,
            "prior saved Bellman work axes")
    return {"prior_graph_receipt": identity, "prior_full_witness": witness,
            "new_Bellman_max_DP": 0, "canonical_PMF_optimality_claim": False}


def evaluate(case, candidate, payload, work, counts):
    refs = case["evaluation_files"]
    tb.need(set(refs) == EVALUATION_ROLES, "evaluation input allowlist")
    tb.need(candidate["index"] == case["index"] and candidate["case_id"] == case["case_id"],
            "sealed candidate axis")
    base = dict(schema="fixed-c-evaluation-v2", index=case["index"],
                case_id=case["case_id"], group=case["group"], split=case["split"],
                source_stage=case["source_stage"], candidate_outcome=candidate["outcome"],
                Actor=0, Bellman_max_DP=0, new_worlds=0, extra_price=F(0),
                all_state_gate_claim=False, production_NDU=False)
    if candidate["outcome"] not in ("OPTIMAL", "INFEASIBLE", "INCOMPLETE"):
        return base | dict(outcome="NO_CANDIDATE", root_gate=False,
                           evaluation_law_payload_decoded=False)
    tb.need(candidate["inputs"] == case["candidate_files"] and
            candidate["zero_own_mass_default"] == "STOP" and
            candidate["alpha"] == str(ALPHA), "sealed own-only inputs and rules")
    full, _raw = payload.json(refs["world_with_evaluation_laws"])
    world = {k: full[k] for k in ("public", "states", "masks", "root")}
    allowed_world(world)
    tb.need(pin(raw_json(world)) == candidate["own_world_raw"],
            "candidate/evaluation allowed world raw identity")
    n = len(world["states"])
    own = full["raw_laws"]["learned"]
    own_raw = raw_json(own)
    tb.need(pin(own_raw) == candidate["own_graph_canonical"], "same own canonical graph")
    identity, _ = payload.json(refs["prior_C_graph_identity"])
    witness, _ = payload.json(refs["prior_C_maximum_witness"])
    prior = validate_prior_receipts(identity, witness, own, own_raw, n)
    action_raw = bytes.fromhex(candidate["C_actions_hex"])
    tb.need(pin(action_raw) == candidate["C_actions"] ==
            {k: case["candidate_files"]["joint_C_actions"][k] for k in ("bytes", "sha256")},
            "sealed complete C action bytes")
    a = list(action_raw)
    tb.need(len(a) == n and all(x < 6 and world["masks"][i][x]
                               for i, x in enumerate(a)), "sealed C legality")
    saved = restore_collection(candidate["collection"])
    cap = fraction(candidate["own_risk_cap"])
    baseline = {}
    for law in ("learned", "independent"):
        baseline[law] = {
            name: cached_pmf(payload, refs[role + "_" + law + "_pmf"], n)
            for name, role in (("e6", "e6"), ("r3", "r3"), ("C", "joint_C"))}
    tb.need(cap == min(baseline["learned"][x]["cvar"] for x in ("e6", "r3")),
            "unchanged original risk budget")
    tb.need(candidate["own_baselines"] ==
            wire({k: baseline_summary(v) for k, v in baseline["learned"].items()}),
            "own baseline metric identity")
    best = verify_saved_solution(saved["rows"], cap, candidate["solution"], work, counts)
    reports = {}
    for law in ("learned", "independent"):
        counts["history_forward_requested"] += 1
        audited = path_reference.enumerate_fixed(world, full["raw_laws"][law], a, work)
        counts["history_forward_completed"] += 1
        fixed_path.bind_audit_collection(saved, audited)
        if law == "learned":
            tb.need(audited["rows"] == saved["rows"] and
                    all(audited[k] == saved[k] for k in ("calls", "continuation", "task_fees")),
                    "independent own history/merge identity")
        counts["history_policy_audits"] += 1
        original = path_reference.audit_policy(audited["rows"],
                                               original_policy(audited["rows"]), ALPHA)
        tb.need(original["payoff"] == baseline[law]["C"]["payoff"] and
                audited["calls"] == baseline[law]["C"]["calls"], "cached C audit identity")
        report = dict(prior_C=baseline_summary(baseline[law]["C"]),
                      fixed_C_calls=audited["calls"], continuation_count=audited["continuation"],
                      expected_task_fee=audited["task_fees"],
                      explicit_history_nodes=audited["explicit_history_nodes"],
                      formal_terminal_histories=audited["explicit_terminal_histories"],
                      own_zero_mass_here_positive=tb.exact_sum(
                          b["mass"] for aa, b in zip(saved["rows"], audited["rows"])
                          if aa["mass"] == 0),
                      chosen=None, root_gate=False)
        if best is not None:
            decisions = dict(zip((r["key"] for r in saved["rows"]), best["decisions"]))
            counts["history_policy_audits"] += 1
            chosen = path_reference.audit_policy(audited["rows"], decisions, ALPHA)
            if law == "learned":
                tb.need(chosen["mean"] == best["mean"] and chosen["cvar"] == best["cvar"] and
                        wire(pmf_rows(chosen["payoff"])) ==
                        candidate["solution"]["selected_complete_payoff"],
                        "sealed full-payoff chosen identity")
            comparisons = {}
            for name, old in baseline[law].items():
                gain = tb.bounded(chosen["mean"] - old["mean"])
                comparisons[name] = dict(mean_delta=gain,
                    cvar_delta=tb.bounded(chosen["cvar"] - old["cvar"]),
                    baseline_calls=old["calls"],
                    calls_delta=tb.bounded(audited["calls"] - old["calls"]),
                    break_even_per_terminal_control_call=(
                        tb.bounded(gain / chosen["control_calls"])
                        if chosen["control_calls"] else None))
            report["root_gate"] = candidate["outcome"] == "OPTIMAL" and all(
                comparisons[x]["mean_delta"] >= 0 and comparisons[x]["cvar_delta"] <= 0
                for x in ("e6", "r3"))
            report["chosen"] = {k: v for k, v in chosen.items() if k != "payoff"} | {
                "payoff": pmf_rows(chosen["payoff"]), "comparisons": comparisons}
        reports[law] = report
    return base | dict(outcome="AUDITED", laws=reports, prior_binding=prior,
                       root_gate=all(x["root_gate"] for x in reports.values()),
                       evaluation_law_payload_decoded=True,
                       independent_law_used_for_construction=False)
