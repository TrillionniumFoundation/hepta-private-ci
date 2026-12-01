"""Two frozen B49 sign families, exact exclusion checks and actual B-only ablations."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import copy
import gzip
import hashlib
import json
import math
import os
import sys
import time
import traceback
import zipfile
import numpy as np
from scipy import sparse
from scipy.optimize import linprog

TAU = F(1, 2**20)
CONSTRUCTION_TARGET = F(1, 2**19)
POSTERIOR_ERROR = F(1, 2**41)
EPSILON = F(1, 2**30)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def coefficients(values):
    return [(n, d.bit_length()-1) for n, d in (float(x).as_integer_ratio() for x in values)]


def exact_dot(row, coeff):
    terms = []
    for value, (n, e) in zip(row, coeff):
        hn, hd = float(value).as_integer_ratio()
        terms.append((hn*n, hd.bit_length()-1+e))
    exponent = max(e for _, e in terms)
    return F(sum(n << (exponent-e) for n, e in terms), 1 << exponent)


def lower_float(value):
    result = float(value)
    if F(result) > value:
        result = math.nextafter(result, -math.inf)
    return result


def values(graph, actions):
    result = [F(0)]*len(actions)
    order = sorted(range(len(actions)), key=lambda i: (-graph["states"][i]["tick"], -i))
    for i in order:
        a = int(actions[i])
        assert graph["masks"][i][a]
        result[i] = F(graph["terminal"][i][a]) if a in (0, 4, 5) else sum(
            (F(p)*(result[j]-F(fee)) for p, j, fee in graph["edges"][i][a-1]), F(0))
    return result


def solve_exact(matrix, rhs, budget):
    a = [[F(float(x)) for x in row]+[F(y)] for row, y in zip(matrix, rhs)]
    n = len(a[0])-1
    for j in range(n):
        budget()
        pivot = next((i for i in range(j, len(a)) if a[i][j]), None)
        if pivot is None:
            raise ValueError("dependent dual support; no heuristic reconstruction")
        a[j], a[pivot] = a[pivot], a[j]
        pivot_value = a[j][j]
        a[j] = [x/pivot_value for x in a[j]]
        for i in range(len(a)):
            if i != j and a[i][j]:
                multiplier = a[i][j]
                a[i] = [x-multiplier*y for x, y in zip(a[i], a[j])]
    assert all(any(row[:n]) or row[-1] == 0 for row in a)
    answer = [a[i][-1] for i in range(n)]
    for row, y in zip(matrix, rhs):
        assert sum((F(float(x))*v for x, v in zip(row, answer)), F(0)) == F(y)
    return answer


def solver_summary(solution, cpu, kind):
    return {"kind": kind, "success": bool(solution.success), "status": int(solution.status),
        "message": str(solution.message), "iterations": int(solution.nit),
        "objective": float(solution.fun) if solution.fun is not None else None,
        "cpu_seconds": cpu}


def radius_witness(A, b, original, radius_sq, dual):
    selected = np.flatnonzero(dual > 0)
    if not len(selected):
        return {"available": False}
    lambdas = [F(float(dual[i])) for i in selected]
    n = [sum((l*F(float(A[i, j])) for l, i in zip(lambdas, selected)), F(0)) for j in range(49)]
    norm2 = sum((x*x for x in n), F(0))
    old = sum((x*F(float(y)) for x, y in zip(n, original)), F(0))
    bound = sum((l*F(float(b[i])) for l, i in zip(lambdas, selected)), F(0))
    target_weight = sum((l for l, i in zip(lambdas, selected) if i == len(A)-1), F(0))
    relaxed_bound = EPSILON*sum(lambdas, F(0))-TAU*target_weight
    gap, relaxed_gap = old-bound, old-relaxed_bound
    return {"available": True, "support": [int(i) for i in selected],
        "nonnegative_dyadic_weights": [str(x) for x in lambdas],
        "weighted_normal": [str(x) for x in n], "normal_squared": str(norm2),
        "original_construction_separation": str(gap), "roundoff_relaxed_gate_separation": str(relaxed_gap),
        "construction_ball_excluded": gap > 0 and gap*gap > radius_sq*norm2,
        "roundoff_relaxed_gate_ball_excluded": relaxed_gap > 0 and relaxed_gap*relaxed_gap > radius_sq*norm2,
        "radius_squared": str(radius_sq),
        "scope": "Exact Cauchy-Schwarz necessary lower bound from nonnegative classification multipliers, not a numeric L1-to-L2 equivalence."}


def certificate(A, b, ids, signs, folder, options, budget):
    budget()
    start = time.process_time()
    matrix = sparse.hstack((sparse.csr_matrix(A), -np.ones((len(A), 1))), format="csr")
    solution = linprog(np.r_[np.zeros(49), 1.], A_ub=matrix, b_ub=b,
        bounds=[(None, None)]*49+[(0, None)], method="highs-ds", options=options)
    summary = solver_summary(solution, time.process_time()-start, "single_phaseI_certificate_only")
    summary["exact_Farkas_verified"] = False
    summary["model_candidate_generated"] = False
    if solution.success and solution.fun > 0:
        try:
            support = np.flatnonzero(-solution.ineqlin.marginals > 0)
            assert 0 < len(support) <= 50
            system = np.vstack((A[support].T, np.ones(len(support))))
            weights = solve_exact(system, [0]*49+[1], budget)
            assert all(w >= 0 for w in weights) and sum(weights, F(0)) == 1
            normal = [sum((w*F(float(A[i, j])) for w, i in zip(weights, support)), F(0)) for j in range(49)]
            assert all(x == 0 for x in normal)
            residual = sum((w*F(float(b[i])) for w, i in zip(weights, support)), F(0))
            assert residual < 0
            target_weight = sum((w for w, i in zip(weights, support) if i == len(A)-1), F(0))
            margin_free_acceptance = -TAU*target_weight
            fully_margin_free = F(0)
            roundoff_relaxed = EPSILON-TAU*target_weight
            witness = [{"constraint_row": int(i), "global_state": int(ids[i]), "sign": int(signs[i]),
                "target": bool(i == len(A)-1), "bound_hex": float(b[i]).hex(), "lambda": str(w)}
                for w, i in zip(weights, support)]
            cert = {"schema": "hepta-B49-two-sign-families-exact-Farkas-v1",
                "witnesses": witness, "normal_exact": ["0"]*49, "lambda_sum": "1",
                "target_lambda": str(target_weight),
                "residuals": {"original_construction": str(residual),
                    "zero_protected_margin_target_acceptance_margin": str(margin_free_acceptance),
                    "all_margins_removed": str(fully_margin_free),
                    "roundoff_relaxed_actual_logit_gate_within_radius": str(roundoff_relaxed)},
                "strict_negative": {"original_construction": residual < 0,
                    "zero_protected_margin_target_acceptance_margin": margin_free_acceptance < 0,
                    "all_margins_removed": fully_margin_free < 0,
                    "roundoff_relaxed_actual_logit_gate_within_radius": roundoff_relaxed < 0},
                "target_affine_upper_bound_with_zero_protected_margins": "0" if target_weight > 0 else None,
                "strict_positive_real_target_excluded_under_zero_protected_margins": target_weight > 0,
                "scope": "Only this frozen sign-protection/target family; the actual rounded-logit margin exclusion additionally uses the admitted norm and roundoff bound."}
            write(folder/"FARKAS_CERTIFICATE.private.json", cert)
            np.savez_compressed(folder/"PHASE_I.private.npz", support=support,
                numeric_lambda=-solution.ineqlin.marginals[support], phaseI_solution=solution.x)
            summary.update(exact_Farkas_verified=True, support=len(support),
                residuals={k: float(F(v)) for k, v in cert["residuals"].items()},
                strict_negative=cert["strict_negative"],
                strict_positive_real_target_excluded_under_zero_protected_margins=target_weight > 0,
                certificate_sha256=sha((folder/"FARKAS_CERTIFICATE.private.json").read_bytes()))
        except Exception:
            summary["exact_reconstruction_error"] = traceback.format_exc()
    write(folder/"FARKAS_RESULT.json", summary)
    return summary


def run(root):
    start, wall = time.process_time(), time.monotonic()
    output = root/"result"
    output.mkdir(exist_ok=False)
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    source_input = json.loads((root/"INPUT_PROVENANCE.private.json").read_text())
    state = {"phase": "inputs", "primary_LP_calls": 0, "phaseI_certificate_LP_calls": 0}
    results = []

    def budget():
        if time.process_time()-start > protocol["resources"]["self_cpu_seconds"]:
            raise TimeoutError("frozen total CPU budget")
        if time.monotonic()-wall > protocol["resources"]["wall_seconds"]:
            raise TimeoutError("frozen total wall budget")

    try:
        assert np.__version__ == "2.3.5"
        assert source_input["source_pins"] == protocol["input_pins"]["source_pins"]
        original = Path(source_input["source_root"])
        for name, pin in source_input["source_pins"].items():
            b = (original/name).read_bytes()
            assert len(b) == pin["bytes"] and sha(b) == pin["sha256"]
        sys.path.insert(0, str(original/"authenticated_v1/044/outer/source/reference"))
        import value_graph as vg
        import data_contract as dc
        import own_context
        semantic = original/"authenticated_v1/044/outer/source/semantic"
        ctx = own_context.load({n: dc.pin(semantic/(n+".py")) for n in (
            "checked_replay", "legacy_task", "joint_task", "joint_deploy", "run_head_edit", "planning")})
        archive_path = Path(source_input["archive_path"])
        assert sha(archive_path.read_bytes()) == protocol["input_pins"]["archive_sha256"]
        with zipfile.ZipFile(archive_path) as archive:
            packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert sha(packed) == protocol["input_pins"]["checkpoint_gzip_sha256"]
            model = json.loads(gzip.decompress(packed))
            base = np.c_[np.asarray(model["network"]["w2"]), model["network"]["b2"]]
            policy = ctx.NumpyPolicy(model)
            C = np.asarray(model["confusion"])
            assert C.shape == (2, 2) and np.isfinite(C).all()
            assert np.all(C >= 1/128) and np.all(C <= 1)
            table_rows = 0
            for table in policy.tables.values():
                assert np.asarray(table).shape == (33, 33) and np.isfinite(table).all() and np.min(table) >= 0
                for row in table:
                    s = sum((F(float(x)) for x in row), F(0))
                    assert 1-F(1, 2**30) <= s <= 1+F(1, 2**30)
                    table_rows += 1
            radius_sq = sum((F(float(x))**2 for x in base[:3].flat), F(0))/4
            prior_seal = json.loads(archive.read("repair/candidates/CANDIDATE_SEAL.json"))
            rr = prior_seal["results"]["REPAIR_EDIT"]["exact_radius"]["radius_squared"]
            assert radius_sq == F(int(rr["numerator"]), int(rr["denominator"]))
            R = math.sqrt(float(radius_sq))
            while F(R)**2 < radius_sq:
                R = math.nextafter(R, math.inf)
            assert R < 1
            gamma = F(100, 2**53-100)
            error_bound = gamma*(sum((abs(F(float(x))) for x in base[3]), F(0))+49*F(R)) + 100*(1+gamma)*F(1, 2**1074)
            assert error_bound <= EPSILON
            write(output/"NUMERICAL_ADMISSION.private.json", {"table_rows": table_rows,
                "posterior_absolute_error": str(POSTERIOR_ERROR), "logit_roundoff_bound_exact": str(error_bound),
                "logit_roundoff_epsilon": str(EPSILON), "exact_joint_radius_squared": str(radius_sq),
                "scope": "Fixed supplied raw-table numerical law, no epistemic interval or normalized-market law."})
            observations = [json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128
            parts, score_parts, old_action_parts, margins = [], [], [], []
            law_parts, term_parts, correct_parts, deadline_parts, p_parts = [], [], [], [], []
            contexts, old_values = [], []
            old_coeff = coefficients(base[3])
            offset, ambiguous, exact_old_wrong_sign = 0, 0, 0
            state["phase"] = "causal_source_reconstruction"
            for ordinal, obs in enumerate(observations):
                budget()
                assert obs["ordinal"] == ordinal
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                raw = gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert sha(raw) == obs["graph_sha256"]
                g = json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")), allow_pickle=False) as a:
                    H = a["hidden"].copy()
                    original_scores, old_actions = a["KEEP_scores"].copy(), a["KEEP_actions"].copy()
                assert sha(H.tobytes()) == obs["hidden_sha256"] and np.max(np.abs(H)) <= 1
                assert all(len(s["history"]) <= 3 for s in g["states"])
                X, _ = vg.semantic_inputs(ctx, g["public"], policy, g["states"], budget)
                assert vg.strict_hidden(model, X).tobytes() == H.tobytes()
                scores, _, logits = vg.strict_scores(base, H)
                assert scores.tobytes() == original_scores.tobytes()
                mask = np.asarray(g["masks"], dtype=bool)
                assert np.array_equal(np.where(mask, scores, -np.inf).argmax(1), old_actions)
                term = np.asarray([0, 4, 5])[np.where(mask[:, [0, 4, 5]], scores[:, [0, 4, 5]], -np.inf).argmax(1)]
                direction = np.zeros(len(H), dtype=np.int8)
                for i, p in enumerate(X[:, 83]):
                    lo, hi = F(float(p))-POSTERIOR_ERROR, F(float(p))+POSTERIOR_ERROR
                    assert lo <= F(g["posterior"][i]) <= hi
                    if lo > F(1, 2):
                        direction[i] = 1
                    elif hi < F(1, 2):
                        direction[i] = -1
                correct = ((term == 4) & (direction == -1)) | ((term == 5) & (direction == 1))
                deadline = ~mask[:, 1:4].any(1)
                for i in np.flatnonzero(deadline & correct):
                    assert old_actions[i] == term[i] and F(g["terminal"][i][int(term[i])]) > 0
                for i in range(len(H)):
                    sign = 1 if term[i] == 5 else -1 if term[i] == 4 else 0
                    signed = sign*exact_dot(H[i], old_coeff)
                    exact_old_wrong_sign += int(bool(correct[i]) and signed <= 0)
                    margins.append(lower_float(min(TAU, max(F(0), signed)/2)))
                ambiguous += int(np.sum(direction == 0))
                old_values.append(values(g, old_actions))
                contexts.append({"ordinal": ordinal, "domain": obs["domain"], "start": offset,
                    "end": offset+len(H), "graph_sha256": obs["graph_sha256"], "initial": g["initial"]})
                offset += len(H)
                parts.append(H)
                score_parts.append(scores)
                old_action_parts.append(old_actions)
                law_parts.append(direction); term_parts.append(term)
                correct_parts.append(correct); deadline_parts.append(deadline)
                p_parts.append(X[:, 83].copy())
            H = np.concatenate(parts)
            old_scores = np.concatenate(score_parts)
            old_actions = np.concatenate(old_action_parts)
            direction = np.concatenate(law_parts)
            term = np.concatenate(term_parts)
            correct = np.concatenate(correct_parts)
            deadline = np.concatenate(deadline_parts)
            posterior = np.concatenate(p_parts)
            margins = np.asarray(margins)
            del parts, score_parts, old_action_parts, law_parts, term_parts, correct_parts, deadline_parts, p_parts
            assert len(H) == offset == 59256
            target = protocol["fixed_target"]
            target_global = contexts[target["ordinal"]]["start"]+target["state"]
            assert target_global == target["global_state"] == 37424
            assert old_actions[target_global] == target["old_selected_action"] == 4
            assert term[target_global] == 4 and direction[target_global] == 1 and not correct[target_global]
            np.savez_compressed(output/"SIGN_SOURCE.private.npz", direction=direction,
                old_terminal=term, correct=correct, no_legal_continuation=deadline,
                protected_margin=margins, analytic_probability=posterior)
            write(output/"SOURCE_CONTEXTS.private.json", contexts)
            write(output/"PREPARATION.json", {"worlds": 128, "states": len(H),
                "certified_correct_terminal_heads": int(np.sum(correct)),
                "certified_correct_no_continuation_heads": int(np.sum(correct & deadline)),
                "analytic_sign_unresolved_rows": ambiguous, "old_correct_executed_but_nonpositive_exact_logit_rows": exact_old_wrong_sign,
                "fixed_target_verified": True, "all_source_hidden_and_KEEP_score_words_match": True,
                "new512_used": False, "new_random_worlds": 0})
            options = {"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9, "time_limit": 120.}
            for family in protocol["families"]:
                budget()
                name = family["name"]
                folder = output/name
                folder.mkdir()
                protected = np.flatnonzero(correct & deadline if name == "DEADLINE_CORRECT" else correct)
                ids = np.r_[protected, target_global].astype(np.int64)
                signs = np.r_[np.where(term[protected] == 5, 1, -1), 1].astype(np.int8)
                A = -signs[:, None]*H[ids]
                b = -np.r_[margins[protected], float(CONSTRUCTION_TARGET)]
                np.savez_compressed(folder/"CONSTRAINTS.private.npz", global_state=ids, sign=signs, bounds=b, original_B49=base[3])
                eye = sparse.eye(49, format="csr")
                matrix = sparse.vstack((
                    sparse.hstack((sparse.csr_matrix(A), sparse.csr_matrix((len(A), 49))), format="csr"),
                    sparse.hstack((eye, -eye), format="csr"),
                    sparse.hstack((-eye, -eye), format="csr")), format="csr")
                rhs = np.r_[b, base[3], -base[3]]
                state["phase"] = name+"_single_B_proposal"
                before = time.process_time()
                proposal = linprog(np.r_[np.zeros(49), np.ones(49)], A_ub=matrix, b_ub=rhs,
                    bounds=[(None, None)]*49+[(0, None)]*49, method="highs-ds", options=options)
                state["primary_LP_calls"] += 1
                row = {"family": name, "scope": family["scope"], "protected_states": len(protected),
                    "constraint_rows": len(A), "primary": solver_summary(proposal, time.process_time()-before, "single_minimum_L1_B_proposal"),
                    "qualified_for_Q_stage": False, "accepted_policy_edit": False, "current_production_model_changed": False}
                write(folder/"PRIMARY_SOLVER_RESULT.json", row)
                if proposal.x is not None and len(proposal.x) == 98 and np.isfinite(proposal.x).all():
                    proposed = base.copy()
                    proposed[3] = proposal.x[:49]
                    candidate = copy.deepcopy(model)
                    candidate["network"]["w2"][3] = proposed[3, :48].tolist()
                    candidate["network"]["b2"][3] = float(proposed[3, 48])
                    raw = (json.dumps(candidate, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
                    packed_candidate = gzip.compress(raw, mtime=0)
                    cp = folder/"PROPOSED_B49.MODEL.json.gz"
                    with cp.open("xb") as f:
                        f.write(packed_candidate); f.flush(); os.fsync(f.fileno())
                    reloaded = json.loads(gzip.decompress(cp.read_bytes()))
                    restored = copy.deepcopy(reloaded)
                    restored["network"]["w2"][3] = model["network"]["w2"][3]
                    restored["network"]["b2"][3] = model["network"]["b2"][3]
                    assert restored == model
                    head = np.c_[np.asarray(reloaded["network"]["w2"]), reloaded["network"]["b2"]]
                    delta2 = sum(((F(float(a))-F(float(b0)))**2 for a, b0 in zip(head[3], base[3])), F(0))
                    all_scores, all_logits, actual_terms, metrics = [], [], [], []
                    for context, obs in zip(contexts, observations):
                        budget()
                        lo, hi = context["start"], context["end"]
                        scores, _, logits = vg.strict_scores(head, H[lo:hi])
                        assert scores[:, :4].tobytes() == old_scores[lo:hi, :4].tobytes()
                        prefix = f"repair/confirmation/world_{context['ordinal']:03}/"
                        graph = json.loads(gzip.decompress(archive.read(prefix+"graph.private.json.gz")))
                        masks = np.asarray(graph["masks"], dtype=bool)
                        chosen = np.where(masks, scores, -np.inf).argmax(1)
                        new_values = values(graph, chosen)
                        baseline = old_values[context["ordinal"]]
                        gain = new_values[graph["initial"]]-baseline[graph["initial"]]
                        winner = np.asarray([0, 4, 5])[np.where(masks[:, [0, 4, 5]], scores[:, [0, 4, 5]], -np.inf).argmax(1)]
                        all_scores.append(scores); all_logits.append(logits[:, 3]); actual_terms.append(winner)
                        metrics.append({"ordinal": context["ordinal"], "domain": context["domain"], "states": hi-lo,
                            "root_gain_exact": str(gain), "root_gain": float(gain),
                            "changed_actions": int(np.sum(chosen != old_actions[lo:hi])),
                            "worse_value_states": sum(v < base_v for v, base_v in zip(new_values, baseline))})
                        np.savez_compressed(folder/f"world_{context['ordinal']:03}.B_only.private.npz",
                            terminal_scores=scores[:, 4:6], logit=logits[:, 3], winner=winner, actions=chosen,
                            values=np.asarray([float(v) for v in new_values]))
                    all_scores, all_logits, actual_terms = np.concatenate(all_scores), np.concatenate(all_logits), np.concatenate(actual_terms)
                    direction_ok = bool(np.array_equal(actual_terms[protected], term[protected]))
                    rounded_logit_ok = bool(np.all(signs[:-1]*all_logits[protected] >= 0))
                    target_ok = bool(actual_terms[target_global] == 5 and F(float(all_logits[target_global])) >= TAU)
                    norm_ok = bool(delta2 <= radius_sq)
                    qualified = bool(direction_ok and rounded_logit_ok and target_ok and norm_ok)
                    numeric_violation = float(np.max(matrix@proposal.x-rhs))
                    witness = None
                    if proposal.ineqlin.marginals is not None:
                        dual = np.maximum(0., -proposal.ineqlin.marginals[:len(A)])
                        witness = radius_witness(A, b, base[3], radius_sq, dual)
                        write(folder/"EXACT_RADIUS_WITNESS.private.json", witness)
                        if witness.get("roundoff_relaxed_gate_ball_excluded"):
                            assert not qualified
                    write(folder/"PROPOSAL_READBACK.private.json", {
                        "exact_delta_squared": str(delta2), "exact_joint_radius_squared": str(radius_sq),
                        "target_executed_logit": float(all_logits[target_global]), "protected_direction_changes": int(np.sum(actual_terms[protected] != term[protected])),
                        "protected_signed_rounded_logit_negative": int(np.sum(signs[:-1]*all_logits[protected] < 0)),
                        "numeric_LP_maximum_violation": numeric_violation, "actual_target_gate": target_ok,
                        "actual_direction_gate": direction_ok, "actual_logit_sign_gate": rounded_logit_ok,
                        "actual_norm_gate": norm_ok, "qualified_for_later_Q_compilation": qualified})
                    write(folder/"B_ONLY_PER_WORLD.private.json", metrics)
                    stats = {}
                    for domain in ("IID", "OOD"):
                        rs = [m for m in metrics if m["domain"] == domain]
                        gs = [F(m["root_gain_exact"]) for m in rs]
                        assert len(gs) == 64
                        stats[domain] = {"mean_gain": float(sum(gs, F(0))/64), "mean_gain_exact": str(sum(gs, F(0))/64),
                            "wins": sum(g > 0 for g in gs), "ties": sum(g == 0 for g in gs), "losses": sum(g < 0 for g in gs),
                            "minimum_gain": float(min(gs)), "maximum_gain": float(max(gs)),
                            "worse_value_states": sum(m["worse_value_states"] for m in rs)}
                    row.update(qualified_for_Q_stage=qualified, checkpoint_sha256=sha(packed_candidate),
                        checkpoint_bytes=len(packed_candidate), only_B49_changed=True, delta_norm=math.sqrt(float(delta2)),
                        within_original_joint_radius=norm_ok, all_protected_terminal_winners_retained=direction_ok,
                        all_protected_rounded_logit_signs_retained=rounded_logit_ok, actual_target_margin_gate=target_ok,
                        numeric_LP_maximum_violation=numeric_violation, B_only_ablation=stats,
                        exact_radius_certificate=None if witness is None else {k: witness[k] for k in
                            ("available", "construction_ball_excluded", "roundoff_relaxed_gate_ball_excluded") if k in witness})
                    np.savez_compressed(folder/"PRIMARY_SOLUTION.private.npz", solution=proposal.x,
                        inequality_marginals=np.asarray([]) if proposal.ineqlin.marginals is None else proposal.ineqlin.marginals)
                    del all_scores, all_logits, actual_terms
                if proposal.status == 2:
                    state["phase"] = name+"_single_phaseI_certificate"
                    state["phaseI_certificate_LP_calls"] += 1
                    row["phaseI"] = certificate(A, b, ids, signs, folder, options, budget)
                write(folder/"RESULT.json", row)
                results.append(row)
                print(json.dumps(row), flush=True)
                del A, b, matrix, rhs, proposal
            final = {"status": "COMPLETE_TWO_FROZEN_B_SIGN_FAMILIES", "worlds": 128, "states": 59256,
                "primary_LP_calls": state["primary_LP_calls"], "phaseI_certificate_LP_calls": state["phaseI_certificate_LP_calls"],
                "families": results, "qualified_distinct_B_hashes": sorted({r["checkpoint_sha256"] for r in results if r["qualified_for_Q_stage"]}),
                "new512_used": False, "new_worlds": 0, "Q_synthesis_executed": False,
                "no_numeric_infeasibility_claim_without_exact_certificate": True, "production_adoption": False,
                "scope": protocol["scope"], "cpu_seconds": time.process_time()-start,
                "wall_seconds": time.monotonic()-wall, "protocol_sha256": sha((root/"PROTOCOL.json").read_bytes())}
    except BaseException:
        final = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "phase": state,
            "families": results, "error": traceback.format_exc(), "new512_used": False, "new_worlds": 0,
            "no_global_infeasibility_claim": True, "Q_synthesis_executed": False, "production_adoption": False,
            "cpu_seconds": time.process_time()-start, "wall_seconds": time.monotonic()-wall}
    finally:
        write(output/"RESULT.json", final)
        manifest = {str(p.relative_to(output)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
            for p in sorted(output.rglob("*")) if p.is_file()}
        write(output/"MANIFEST.json", manifest)
        print(json.dumps(final), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
