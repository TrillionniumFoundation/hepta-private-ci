"""Three fixed reference fits and same-law finite teacher; no external effects."""
from english_pair_math import (ACTIONS, HISTORIES, Q24, Q32, add, canonical, controls,
    count, f64words, greater, head, legal, mean, need, neg, nominal_budget, pin,
    quantize, r, real, rnd, sub, terminal_utility)


def visible(row, history):
    return tuple(row["sides"][side]["full" if side in history else "prefix"]
                 for side in (0, 1))


def teacher(rows, labels, task_scores, preference_states, trace):
    """Condition across all fixed root atoms; no hidden family/case conditioning."""
    need(len(rows) == 64 and set(labels) == {row["episode_id"] for row in rows},
         "fixed fit teacher support")
    groups = {}
    for history in HISTORIES:
        for row in rows:
            episode = row["episode_id"]
            p = [0, 0] if preference_states is None else preference_states[episode][str(history)]
            # Exact budget, paid state and logical clock are shared within a
            # declared history, included explicitly in the conditioning key.
            boundary = {"history": history, "P": p, "budget": nominal_budget(history),
                        "logical_ticks": len(history), "paid_mask": [0, 0]}
            key = (visible(row, history), canonical(boundary))
            groups.setdefault((history, key), []).append(episode)
    by_case = {}
    for (history, key), atoms in groups.items():
        for episode in atoms:
            by_case[(episode, history)] = (history, key)
    memo = {}
    def solve(group_key):
        if group_key in memo:
            return memo[group_key]
        history, _ = group_key
        atoms = groups[group_key]
        need(0 < len(atoms) <= 64 and len(memo) <= 320, "bounded positive teacher group")
        base = {"encoder": 2 + len(history), "task_reader": 2,
                "decisions": len(history) + 1, "preference": len(history)}
        values = []
        for episode in atoms:
            predicted = [int(task_scores[episode][side][int(side in history)] > 0)
                         for side in (0, 1)]
            errors = [int(predicted[side] != labels[episode][side]) for side in (0, 1)]
            values.append(terminal_utility(errors, base))
            count(trace, "terminal_atom_evaluations")
        q = [mean(values), None, None, None]
        for action, side in ((1, 0), (2, 1)):
            if side not in history:
                child = history + (side,)
                # Each atom keeps its original conditional mass. Repeated
                # child groups contribute with their actual multiplicity.
                q[action] = mean([solve(by_case[(episode, child)])["value"]
                                  for episode in atoms])
                count(trace, "refine_conditional_backups")
        abstain_cost = dict(base)
        abstain_cost["task_reader"] = 0
        q[3] = terminal_utility([1, 1], abstain_cost)
        available = [x for x in q if x is not None]
        best = available[0]
        for x in available[1:]:
            if greater(x, best):
                best = x
        row = {"history": list(history), "support": list(atoms),
               "q": q, "value": best, "conditioning": "full public transcript/boundary"}
        memo[group_key] = row
        return row
    output = {}
    for row in rows:
        episode = row["episode_id"]
        output[episode] = {str(history): solve(by_case[(episode, history)])
                           for history in HISTORIES}
    need(sum(sum(x is not None for x in output[row["episode_id"]][str(h)]["q"])
             for row in rows for h in HISTORIES) == 896, "exact896 legal labels")
    trace["groups"] = len(memo)
    trace["ready_rows"] = 320
    trace["legal_action_rows"] = 896
    trace["uses_general_recursive_psi"] = False
    return output


def fit_matrix(np, X, target, mask, blocks, bias_bound, trace, tick):
    """Exactly200 full-batch projected gradient updates; NumPy actual epoch applies."""
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(target, dtype=np.float64)
    M = np.asarray(mask, dtype=np.float64)
    need(X.ndim == Y.ndim == M.ndim == 2 and Y.shape == M.shape
         and X.shape[0] == Y.shape[0] and X.shape[0] <= 320
         and X.shape[1] <= 800 and Y.shape[1] <= 4,
         "fixed bounded fit shape")
    need(np.isfinite(X).all() and np.isfinite(Y).all()
         and np.isin(M, [0.0, 1.0]).all() and (M.sum(axis=0) > 0).all(),
         "finite fit and positive legal support")
    W = np.zeros((X.shape[1], Y.shape[1]), dtype=np.float64)
    B = np.zeros(Y.shape[1], dtype=np.float64)
    divisor = M.sum(axis=0)
    trace.update(rows=int(X.shape[0]), features=int(X.shape[1]),
                 outputs=int(Y.shape[1]), iterations=[], attempted_updates=0,
                 completed_updates=0, matrix_multiply_attempts=0, matrix_multiply_returns=0,
                 logical_multiply_terms_attempted=0, logical_multiply_terms_returned=0,
                 projection_interior_factor="65535/65536", actual_epoch_required=True)
    terms = int(X.shape[0] * X.shape[1] * Y.shape[1])
    interior = 65535.0 / 65536.0
    for iteration in range(200):
        tick()
        trace["attempted_updates"] += 1
        trace["matrix_multiply_attempts"] += 1
        trace["logical_multiply_terms_attempted"] += terms
        projected = X @ W
        trace["matrix_multiply_returns"] += 1
        trace["logical_multiply_terms_returned"] += terms
        prediction = projected + B
        error = (prediction - Y) * M
        trace["matrix_multiply_attempts"] += 1
        trace["logical_multiply_terms_attempted"] += terms
        product = X.T @ error
        trace["matrix_multiply_returns"] += 1
        trace["logical_multiply_terms_returned"] += terms
        gradient = (2.0 * product / divisor) + (2.0 / 1024.0) * W
        gb = 2.0 * error.sum(axis=0) / divisor
        W -= 0.125 * gradient
        B = np.clip(B - 0.125 * gb, -bias_bound * interior, bias_bound * interior)
        projections = 0
        for start, end, kind, radius in blocks:
            for column in range(Y.shape[1]):
                block = W[start:end, column]
                norm = float(np.linalg.norm(block)) if kind == "l2" else float(np.abs(block).sum())
                inner_radius = radius * interior
                if norm > inner_radius:
                    # The later exact exporter rejects a numerical boundary
                    # violation; this floating projection is not a proof.
                    block *= inner_radius / norm
                    projections += 1
        need(np.isfinite(W).all() and np.isfinite(B).all(), "finite fitted coefficients")
        loss = float(((error * error).sum(axis=0) / divisor).sum())
        trace["iterations"].append({"iteration": iteration,
            "pre_update_masked_mse_f64_le": f64words([loss])[0],
            "projections": projections})
        trace["completed_updates"] += 1
    trace["weights_f64_le_columns"] = [f64words(W[:, j]) for j in range(Y.shape[1])]
    trace["bias_f64_le"] = f64words(B)
    trace["complete"] = True
    return W, B


def quantized_preference(W, B):
    weights = [[quantize(x, 32) for x in W[:, j]] for j in range(2)]
    bias = [quantize(x, 32) for x in B]
    need(all(len(w) == 32 and sum(map(abs, w)) <= Q32 // 8 for w in weights)
         and len(bias) == 2 and all(abs(b) <= Q32 // 16 for b in bias),
         "exact preference coefficient bounds")
    return {"weights_q32": weights, "bias_q32": bias}


def preference_step(model, history, P, budget, decisions, work, keep_P0=False):
    c = controls(history, P, budget, decisions)
    candidate = []
    drift = []
    count(work, "preference_attempts")
    for coordinate in range(2):
        value = model["bias_q32"][coordinate]
        for j in range(32):
            count(work, "preference_multiplies")
            value += rnd(model["weights_q32"][coordinate][j] * (c[j] << 8), Q32)
        limited = max(-(Q32 // 8), min(Q32 // 8, value))
        count(work, "drift_clip_count", int(limited != value))
        advanced = P[coordinate] + limited  # dt_Q32=2^32 exactly one declared second.
        clipped = max(-Q32, min(Q32, advanced))
        count(work, "P_projection_count", int(clipped != advanced))
        candidate.append(clipped)
        drift.append(limited)
    actual = [0, 0] if keep_P0 else candidate
    count(work, "preference_returns")
    return actual, {"before_q32": list(P), "drift_q32": drift,
                    "candidate_q32": candidate, "after_q32": actual,
                    "P0_ablation": keep_P0, "logical_dt_us": 1000000}


def all_preferences(rows, model, work, tick):
    output = {}
    for row in rows:
        episode = row["episode_id"]
        states = {str(()): [0, 0]}
        for history in HISTORIES[1:]:
            tick()
            before = states[str(history[:-1])]
            states[str(history)], _ = preference_step(model, history, before,
                nominal_budget(history), len(history), work)
        output[episode] = states
    return output


def quantized_critic(W, B):
    heads = []
    control = []
    for action in range(4):
        pair = []
        for side in range(2):
            w = [quantize(x, 24) for x in W[side * 384:(side + 1) * 384, action]]
            need(len(w) == 384 and sum(map(abs, w)) <= 3 * Q24
                 and all(abs(x) <= Q24 for x in w), "exact critic head bounds")
            pair.append(w)
        row = [quantize(x, 24) for x in W[768:800, action]]
        b = quantize(B[action], 24)
        need(sum(map(abs, row)) <= Q24 // 2 and abs(b) <= Q24 // 8,
             "exact critic control bounds")
        heads.append(pair)
        control.append({"weights_q24": row, "bias_q24": b})
    return {"heads_q24": heads, "control": control, "utility_scale": 64,
            "normalized_value_clip_q24": [-(Q24 // 16), Q24 // 16]}


def critic_projections(model, features, work):
    return [[head(model["heads_q24"][a][side], 0, features[side], work)
             for side in range(2)] for a in range(4)]


def critic_scores(model, projections, control, work):
    scores = []
    for action in range(4):
        row = model["control"][action]
        total = row["bias_q24"] * Q24
        for j in range(32):
            count(work, "control_multiplies")
            total += row["weights_q24"][j] * control[j]
        mixed = projections[action][0] + projections[action][1] + rnd(total, Q24)
        need(abs(mixed) <= 53 * Q24 // 8, "complete exact critic bound")
        limited = max(-(Q24 // 16), min(Q24 // 16, mixed))
        count(work, "critic_value_clips", int(limited != mixed))
        scores.append((limited << 8) * model["utility_scale"])
        count(work, "control_returns")
    return scores
