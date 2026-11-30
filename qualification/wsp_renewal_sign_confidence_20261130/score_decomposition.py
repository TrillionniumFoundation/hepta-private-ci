"""Two terminal-word interventions on supplied score caches; no model inference."""
import hashlib
import math
import struct
import numpy as np

TERMINAL = (0, 4, 5)


def digest(value):
    return hashlib.sha256(value.tobytes(order="C")).hexdigest()


def charge(work, key, count=1):
    work[key] = work.get(key, 0) + count


def f64(value, shape):
    if (not isinstance(value, np.ndarray) or value.dtype != np.dtype("<f8")
            or value.shape != shape or not np.isfinite(value).all()):
        raise ValueError("complete finite original F64 array required")
    return value


def actions(scores, masks):
    return np.where(masks, scores, -np.inf).argmax(1)


def policy_class(selected):
    return np.where(selected >= 4, 4, selected)


def transform(keep, full, masks):
    """SIGN keeps KEEP's pair; CONF keeps FULL's pair. Only raw words swap."""
    if (not isinstance(masks, np.ndarray) or masks.dtype != np.dtype(bool)
            or masks.ndim != 2 or masks.shape[1] != 6
            or not 0 < len(masks) <= 20000 or not masks[:, TERMINAL].all()):
        raise ValueError("complete masks with all three terminals required")
    keep, full = (f64(x, masks.shape) for x in (keep, full))
    if keep[:, :4].tobytes() != full[:, :4].tobytes():
        raise ValueError("stored KEEP/FULL changed STOP or continuation words")
    for score in (keep, full):
        if (np.any(score[:, 0] != 0) or np.any(abs(score[:, 4:]) > 1)
                or np.any(score[:, 4] != -score[:, 5])):
            raise ValueError("zero STOP and antisymmetric terminal pair required")
    changed_direction = keep[:, 4:].argmax(1) != full[:, 4:].argmax(1)
    sign, conf = keep.copy(), full.copy()
    for target, source in ((sign, keep), (conf, full)):
        target[changed_direction, 4] = source[changed_direction, 5]
        target[changed_direction, 5] = source[changed_direction, 4]
    selected = {name: actions(score, masks) for name, score in
                (("KEEP", keep), ("FULL", full), ("SIGN", sign), ("CONF", conf))}
    for new, old in (("SIGN", "KEEP"), ("CONF", "FULL")):
        if not np.array_equal(policy_class(selected[new]), policy_class(selected[old])):
            raise ArithmeticError("raw permutation changed continuation/STOP class")
    return {"SIGN": sign, "CONF": conf}, selected


def saved_binding(saved, selected, count):
    action, occupancy, report = saved["actions"], saved["occupancy"], saved["report"]
    if (not isinstance(action, np.ndarray) or action.dtype != np.dtype("i1")
            or action.shape != (count,) or not np.array_equal(action, selected)):
        raise ValueError("saved action words disagree with original score argmax")
    f64(occupancy, (count,))
    if (np.any(occupancy < 0) or not np.any(occupancy > 0)
            or report["complete_state_count"] != count
            or report["action_sha256"] != digest(action.astype("<i8"))
            or report["occupancy_sha256"] != digest(occupancy)):
        raise ValueError("saved report/action/occupancy binding")
    for key in ("utility", "expected_expense", "expected_terminal_reward"):
        if not math.isfinite(report[key]):
            raise ValueError("nonfinite saved report")


def evaluate(graph, keep, full, saved, vg, exact, work, prefix, budget):
    """Caller authenticates graph/cache/source bytes. Completed prefix is retained."""
    before = dict(vg.WORK)
    masks = np.asarray(graph["masks"], dtype=bool)
    variants, selected = transform(keep, full, masks)
    for name in ("KEEP", "FULL"):
        saved_binding(saved[name], selected[name], len(masks))
        charge(work, "saved_reports_reused")
    charge(work, "exact_graph_validation_calls_attempted")
    checked = exact.validate(graph, selected["KEEP"].tolist(), selected["FULL"].tolist())
    charge(work, "exact_graph_validation_calls_completed")
    count, order, initial, _, terminal, _, norm_error, edge_count = checked
    # This is a structural induction certificate, not an extra value DP.
    true_terminal = [max(TERMINAL, key=lambda a: terminal[i][a]) for i in range(count)]
    bank_terminal = np.asarray(TERMINAL)[full[:, TERMINAL].argmax(1)]
    mismatches = [i for i in range(count) if true_terminal[i] != int(bank_terminal[i])]
    certificate = {"full_terminal_winner_matches_graph_everywhere": not mismatches,
                   "terminal_winner_mismatch_indices": mismatches, "pairs": {}}
    for better, worse in (("SIGN", "KEEP"), ("FULL", "CONF")):
        differences = [terminal[i][int(selected[better][i])] - terminal[i][int(selected[worse][i])]
                       for i in range(count) if int(selected[better][i]) in TERMINAL]
        bad = [i for i in range(count) if int(selected[better][i]) in TERMINAL
               and terminal[i][int(selected[better][i])] < terminal[i][int(selected[worse][i])]]
        certificate["pairs"][better + ">=" + worse] = {
            "terminal_payoff_dominance": not bad, "negative_node_indices": bad,
            "minimum_terminal_payoff_difference": exact.pair(min(differences)),
            "exact_stored_graph_weak_nondecrease": not mismatches and not bad}
    charge(work, "structural_certificate_states", count)
    prefix["certificate"] = certificate
    budget()
    for name, reference in (("SIGN", "KEEP"), ("CONF", "FULL")):
        budget()
        charge(work, "policy_evaluate_calls_attempted")
        report, detail = vg.evaluate(graph, variants[name], saved["KEEP"]["occupancy"])
        charge(work, "policy_DP_occupancy_pairs_completed")
        prefix[name] = {"report": report, "detail": detail}
        if not np.array_equal(detail["actions"], selected[name]):
            raise ArithmeticError("original evaluator action identity")
        if detail["occupancy"].tobytes() != saved[reference]["occupancy"].tobytes():
            raise ArithmeticError("same policy class changed actual occupancy words")
        if struct.pack("<d", report["expected_expense"]) != struct.pack(
                "<d", saved[reference]["report"]["expected_expense"]):
            raise ArithmeticError("same occupancy/continuation changed fee words")
        budget()
    delta = {key: vg.WORK[key] - before[key] for key in before}
    if delta != {key: (2 if key == "complete_policy_DPs" else 0) for key in before}:
        raise ArithmeticError("two original policy evaluations only")
    reports = {name: saved[name]["report"] for name in ("KEEP", "FULL")}
    reports.update({name: prefix[name]["report"] for name in ("SIGN", "CONF")})
    values = {name: report["utility"] for name, report in reports.items()}
    contrasts = {a + "-" + b: values[a] - values[b] for a, b in
                 (("SIGN", "KEEP"), ("FULL", "CONF"), ("CONF", "KEEP"), ("FULL", "SIGN"))}
    return {"schema": "hepta-sign-confidence-core-v1", "source_authority": False,
            "whole_world_complete": True, "states": count, "edges": edge_count,
            "exact_normalization_error": exact.pair(norm_error), "certificate": certificate,
            "actual_policy_class_occupancy_fee_equal": True, "reports": reports,
            "utility_contrasts": contrasts, "source_work_delta": delta,
            "exact_policy_DPs": 0, "new_heads_hidden_graphs_gradients": 0,
            "score_sha256": {"KEEP": digest(keep), "FULL": digest(full),
                             **{name: digest(value) for name, value in variants.items()}}}, variants
