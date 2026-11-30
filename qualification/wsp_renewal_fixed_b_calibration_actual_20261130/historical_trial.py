"""Historical five-arm fit and original evaluator; no input/owner authority here."""
from fractions import Fraction
import gzip
import time

import numpy as np
import ball_quadratic as Q
import calibration as C
from records import encoded, parsed, sha


def measured(label, work, budget, store, function, capture=None):
    work[label + "_attempted"] = work.get(label + "_attempted", 0) + 1
    store.event("OPERATION_INTENT", dict(operation=label, attempt=work[label+"_attempted"],
        completed=work.get(label+"_completed", 0)))
    begin_cpu, begin_wall = time.process_time(), time.monotonic()
    try:
        budget()
        answer = function()
        work[label + "_completed"] = work.get(label + "_completed", 0) + 1
        if capture is not None:
            capture(answer)
        return answer
    finally:
        cpu, wall = time.process_time()-begin_cpu, time.monotonic()-begin_wall
        key = str(store.scope.get("fit")) + "/" + label
        cost = store.phase_costs.setdefault(key, dict(cpu_seconds=0.0, wall_seconds=0.0, calls=0))
        cost["cpu_seconds"] += cpu; cost["wall_seconds"] += wall; cost["calls"] += 1
        store.event("OPERATION_RETURNED_OR_FAILED", dict(operation=label,
            completed=work.get(label+"_completed", 0), cpu_seconds=cpu, wall_seconds=wall,
            scope_note="function, budget and synchronous raw capture; excludes intent/final event persistence"))


def brief(report):
    return {key: report[key] for key in ("utility", "optimal_utility", "expected_terminal_reward",
        "expected_expense", "PDI_residual", "PDI_tolerance", "reached_state_count")}


def fit_parent(fit, base, worlds, modules, store, work, budget, result, reused=None):
    """Caller authenticates all original bytes and any fixed fit53 teacher first."""
    dc, vg, exact = modules
    head = dc.head(base)
    Q.finite(head, (4, 49))
    prepared, all_h, all_legal, all_raw, all_aligned = [], [], [], [], []
    result.update(completed=False, worlds=[], arms={}, stages={}, teacher_reuse=(reused is not None))
    for item in worlds:
        budget(); graph, h, index = item["graph"], item["h"], item["world_index"]
        store.scope = dict(fit=fit, world_index=index, arm="KEEP")
        Q.finite(h, (len(graph["states"]), 49))
        if np.any(abs(h) > 1) or not np.all(h[:, -1] == 1):
            raise ValueError("complete cached tanh48+bias contract before readout")
        scores, _, _ = measured("original_strict_readout", work, budget, store,
            lambda: vg.strict_scores(head, h),
            lambda answer: store.frame(fit, "KEEP_SCORES", dict(world_index=index), dict(scores=answer[0])))
        if reused is None:
            captured = {}
            def capture_target(target):
                captured.update(actions=np.asarray(target["exact"]["actions"], dtype="i1"),
                    winners=np.asarray(target["exact"]["terminal_winners"], dtype="i1"),
                    upper=target["exact"]["values"][target["exact"]["initial"]])
                store.frame(fit, "TEACHER_TARGETS", dict(world_index=index, reused=False,
                    exact_upper_initial=Q.fraction_pair(captured["upper"])),
                    dict(raw_q=target["raw_q"], aligned_q=target["aligned_q"], legal=target["legal"],
                        actions=captured["actions"], terminal_winners=captured["winners"]))
            target = measured("target_build", work, budget, store,
                lambda: C.target_snapshot(graph, scores, work, budget), capture_target)
            raw, aligned, legal = target["raw_q"], target["aligned_q"], target["legal"]
            actions, winners, upper = (captured[k] for k in ("actions", "winners", "upper"))
        else:
            if fit != 53:
                raise ValueError("only the fixed fit53 teacher can be reused")
            saved = reused[index]
            Q.finite(saved["scores"], scores.shape)
            if saved["scores"].tobytes() != scores.tobytes() or saved["scores"].shape != scores.shape:
                raise ValueError("new full six-score words differ from authenticated fit53 snapshot")
            raw, aligned, actions, winners = (saved[k] for k in ("raw_q", "aligned_q", "actions", "terminal_winners"))
            legal = np.asarray(graph["masks"], dtype="bool")[:, 1:4].copy()
            for value in (raw, aligned):
                Q.finite(value, (len(h), 3))
                if np.any(value[~legal] != 0):
                    raise ValueError("reused illegal targets")
            if actions.dtype != np.dtype("i1") or winners.dtype != np.dtype("i1") or actions.shape != (len(h),) or winners.shape != actions.shape:
                raise ValueError("reused complete target action arrays")
            checked = measured("reused_target_validation", work, budget, store,
                lambda: exact.validate(graph, actions.tolist(), actions.tolist()))
            observed = [max((a for a in (0, 4, 5) if mask[a]), key=lambda a: (float(scores[i, a]), -a))
                        for i, mask in enumerate(checked[3])]
            if observed != winners.tolist():
                raise ValueError("reused actual terminal winner")
            upper = None
            store.frame(fit, "TEACHER_TARGETS", dict(world_index=index, reused=True, exact_upper_initial=None),
                dict(raw_q=raw, aligned_q=aligned, legal=legal, actions=actions, terminal_winners=winners))
        keep_report, keep_detail = measured("ordered_policy_pair", work, budget, store,
            lambda: vg.evaluate(graph, scores),
            lambda answer: store.frame(fit, "KEEP_POLICY", dict(world_index=index, report=answer[0]),
                {k: answer[1][k] for k in ("actions", "values", "occupancy")}))
        row = dict(world_index=index, reports={"KEEP": brief(keep_report)}, exact_deltas={}, exact_values={},
            exact_upper_initial=None if upper is None else Q.fraction_pair(upper))
        result["worlds"].append(row)
        prepared.append((graph, h, keep_detail, row, raw, aligned, legal))
        all_h.append(h); all_legal.append(legal); all_raw.append(raw); all_aligned.append(aligned)
    store.scope = dict(fit=fit, phase="SHARED_LEAST_SQUARES")
    problem = measured("shared_least_squares_setup", work, budget, store,
        lambda: Q.prepare(head[:3], np.concatenate(all_h), np.concatenate(all_legal),
            np.concatenate(all_raw), np.concatenate(all_aligned), work, budget))
    result["shared"] = dict(legal_rows=problem["rows"], rows_by_action=[b["rows"] for b in problem["blocks"]],
        radius_squared=Q.fraction_pair(problem["radius2"]), step_size=1.0/problem["L"],
        gram_sha256=[Q.words(b["gram"]) for b in problem["blocks"]],
        cross_sha256=[Q.words(b["cross"]) for b in problem["blocks"]],
        clipped_negative_eigenvalues=[b["clipped"] for b in problem["blocks"]])
    candidates = {}
    for name in C.ARM_ORDER:
        store.scope = dict(fit=fit, arm=name, phase="FIT_AND_SAVE")
        if name == "KEEP":
            q, method = head[:3].copy(), dict(status="KEEP")
        else:
            target_index = int(name.startswith("ALIGNED"))
            solver = Q.direct if name.endswith("DIRECT") else Q.projected_gd
            q, method = measured(name+"_solver", work, budget, store,
                lambda: solver(problem, target_index, work, budget),
                lambda answer: store.frame(fit, "RAW_SOLVER_RETURN", dict(arm=name, method=answer[1]), dict(q=answer[0])))
        full = head.copy(); full[:3] = q
        candidate, radius = dc.model_with_head(base, full, "Q")
        protected = parsed(encoded(candidate))
        protected["network"]["w2"], protected["network"]["b2"] = base["network"]["w2"], base["network"]["b2"]
        if encoded(protected) != encoded(base) or full[3].tobytes() != head[3].tobytes():
            raise ValueError("canonical non-head and B49 protection")
        raw_model = gzip.compress(encoded(candidate), mtime=0)
        fitting = measured(name+"_fitting_loss", work, budget, store, lambda: Q.losses(problem, q, work, budget))
        record = dict(method=method, radius=radius, head_sha256=Q.words(full), model_sha256=sha(raw_model),
            fitting_losses=fitting, B49_bytes_unchanged=True, nonhead_canonical_bytes_unchanged=True)
        item, (_meta, actual) = store.frame(fit, "SAVED_CANDIDATE", dict(arm=name, **record),
            dict(head=full, model_gzip=np.frombuffer(raw_model, dtype="u1")))
        reloaded = parsed(gzip.decompress(actual["model_gzip"].tobytes()))
        actual_head = dc.head(reloaded)
        if actual_head.tobytes() != full.tobytes() or actual["head"].tobytes() != full.tobytes() or encoded(reloaded) != encoded(candidate):
            raise ValueError("saved actual model/head word roundtrip")
        if not dc.exact_radius(head, actual_head)["within_shared_ball"]:
            raise ValueError("independent saved model ball")
        candidates[name] = actual_head
        result["arms"][name] = dict(**record, frame=item)
    store.event("ALL_FIVE_PARENT_HEADS_DURABLE", dict(fit=fit, heads={k: Q.words(v) for k, v in candidates.items()}))
    for graph, h, keep, row, raw, aligned, legal in prepared:
        index = row["world_index"]
        for name in C.ARM_ORDER[1:]:
            store.scope = dict(fit=fit, world_index=index, arm=name, phase="ACTUAL_TASK_EVALUATION")
            budget()
            score, _, _ = measured("candidate_strict_readout", work, budget, store,
                lambda: vg.strict_scores(candidates[name], h),
                lambda answer: store.frame(fit, "CANDIDATE_SCORES", dict(world_index=index, arm=name), dict(scores=answer[0])))
            if score[:, [0, 4, 5]].tobytes() != keep["scores"][:, [0, 4, 5]].tobytes():
                raise ValueError("actual frozen terminal score words")
            report, detail = measured("ordered_policy_pair", work, budget, store,
                lambda: vg.evaluate(graph, score, keep["occupancy"]),
                lambda answer: store.frame(fit, "CANDIDATE_POLICY", dict(world_index=index, arm=name, report=answer[0]),
                    {k: answer[1][k] for k in ("actions", "values", "occupancy")}))
            row["reports"][name] = brief(report)
            certificate = measured("exact_policy_certificate", work, budget, store,
                lambda: exact.certify(graph, keep["actions"].tolist(), detail["actions"].tolist()),
                lambda answer: store.frame(fit, "EXACT_POLICY_CERTIFICATE", dict(world_index=index, arm=name, certificate=answer), {}))
            row["exact_deltas"][name] = certificate["initial_delta"]
            old_value, new_value = certificate["old_initial_value"], certificate["new_initial_value"]
            if row["exact_values"].get("KEEP", old_value) != old_value:
                raise ArithmeticError("unchanged exact KEEP policy value")
            row["exact_values"].update(KEEP=old_value, **{name: new_value})
    result["stages"] = {k: v for k, v in store.phase_costs.items() if k.startswith(str(fit)+"/")}
    result["completed"] = True
    return result


def summarize(records):
    """Exact arithmetic on observed F64 utility words, not fresh inference."""
    if not records or any(set(row["reports"]) != set(C.ARM_ORDER) for row in records):
        raise ValueError("all predeclared arms on every world")
    summary = {}
    for name in C.ARM_ORDER:
        values = [Fraction.from_float(row["reports"][name]["utility"]) for row in records]
        changes = [x - Fraction.from_float(row["reports"]["KEEP"]["utility"]) for x, row in zip(values, records)]
        summary[name] = dict(mean_of_F64_words=Q.fraction_pair(sum(values, Fraction(0))/len(values)),
            displayed_mean=float(sum(values, Fraction(0))/len(values)),
            mean_change=Q.fraction_pair(sum(changes, Fraction(0))/len(changes)),
            worst_change=Q.fraction_pair(min(changes)), improved=sum(x > 0 for x in changes),
            harmed=sum(x < 0 for x in changes), unchanged=sum(x == 0 for x in changes))
        if any(set(row["exact_values"]) != set(C.ARM_ORDER) for row in records):
            raise ValueError("all exact stored-DAG values required")
        exact_values = [Fraction(int(row["exact_values"][name]["numerator"]),
                                 int(row["exact_values"][name]["denominator"])) for row in records]
        exact_old = [Fraction(int(row["exact_values"]["KEEP"]["numerator"]),
                              int(row["exact_values"]["KEEP"]["denominator"])) for row in records]
        exact_changes = [a-b for a, b in zip(exact_values, exact_old)]
        summary[name]["exact_stored_DAG"] = dict(mean=Q.fraction_pair(sum(exact_values, Fraction(0))/len(records)),
            mean_change=Q.fraction_pair(sum(exact_changes, Fraction(0))/len(records)),
            worst_change=Q.fraction_pair(min(exact_changes)), improved=sum(x > 0 for x in exact_changes),
            harmed=sum(x < 0 for x in exact_changes), unchanged=sum(x == 0 for x in exact_changes))
    return summary
