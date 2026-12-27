"""Exact fee-DAG, restricted teacher and complete conditional payoff measures."""
from collections import defaultdict
from fractions import Fraction as F
from common import require, bounded

LAMBDA, COST = F(5), F(1, 100)
TERMINAL = (0, 4, 5)

def terms(fee, eta):
    require(0 <= fee <= 2 and -1 <= eta <= 3, "TERMINAL_TERM_DOMAIN")
    hm, h0, hp = (max(fee + z - eta, F()) for z in (-1, 0, 1))
    scale = 1 + LAMBDA * (hp - hm) / 2
    shift = LAMBDA * ((hm + hp) / 2 - h0) / scale
    require(1 <= scale <= 6 and 0 <= shift <= F(5, 7), "TERMINAL_SCALE")
    return scale, shift, -fee - LAMBDA * h0

def augment(law, states, counts, cap=32768):
    """Complete structural support, including zero-probability formal edges."""
    fees = [set() for _ in states]
    fees[0].add(F())
    entries = 1
    for i in range(law["n"]):
        for action in (1, 2, 3):
            if not law["masks"][i][action]:
                continue
            for p, child, cost in law["edges"][i][action]:
                require(child > i and states[child]["tick"] == states[i]["tick"] + 1,
                        "FEE_DAG_EDGE")
                for fee in fees[i]:
                    after = bounded(fee + cost)
                    require(0 <= after <= 2, "CANONICAL_FEE_RANGE")
                    if after not in fees[child]:
                        fees[child].add(after)
                        entries += 1
                        require(entries <= cap, "PER_WORLD_AUGMENTED_CAP")
                    counts["formal_fee_edge_visits"] += 1
    require(all(fees), "FULL_GRAPH_STRUCTURAL_REACHABILITY")
    keys = [(i, fee) for i, values in enumerate(fees) for fee in sorted(values)]
    index = {key: i for i, key in enumerate(keys)}
    require(keys[0] == (0, F()) and len(keys) == entries, "AUGMENTED_ROOT")
    edges = []
    for n, (i, fee) in enumerate(keys):
        row = [None] * 6
        for a in (1, 2, 3):
            if law["masks"][i][a]:
                row[a] = [(p, index[j, fee + c], c) for p, j, c in law["edges"][i][a]]
                require(all(j > n for _, j, _ in row[a]), "AUGMENTED_ORDER")
        edges.append(row)
    counts["augmented_states"] += entries
    return {"keys": keys, "index": index, "edges": edges}

def features(np, hidden, states, keys, eta):
    require(hidden.ndim == 2 and hidden.shape[1] == 49
            and np.isfinite(hidden).all(), "HIDDEN49")
    x = np.empty((len(keys), 53), dtype="<f8")
    physical = np.empty(len(keys), dtype="<i8")
    for n, (i, fee) in enumerate(keys):
        scale, shift, _ = terms(fee, eta)
        x[n] = [*hidden[i], float(fee), float(F(6-states[i]["tick"], 6)),
                float(shift), float(scale)]
        physical[n] = i
    require(np.isfinite(x).all() and np.max(abs(x)) <= 6, "FEATURE53_RANGE")
    return physical, x

def fixed_terminal(np, posterior, phi):
    d = float(2 * posterior - 1)
    shift = float(phi[51])
    scores = np.asarray([0., -d-shift, d-shift], dtype="<f8")
    require(np.isfinite(scores).all(), "FINITE_TERMINAL_SCORES")
    offset = int(np.argmax(scores))
    return TERMINAL[offset], F(float(scores[offset])), scores

def decode(np, parent, phi, posterior, mask, delta):
    require(parent.shape == (3,) and phi.shape == (53,)
            and delta.shape == (3, 53), "DECODER_SHAPES")
    q = parent.copy() if not np.any(delta != 0.) else parent + delta @ phi
    d = float(2 * posterior - 1)
    shift = float(phi[51])
    scores = np.asarray([0., *q, -d-shift, d-shift], dtype="<f8")
    require(np.isfinite(scores).all() and len(mask) == 6
            and all(type(x) is bool for x in mask), "DECODER_VALUES")
    return int(np.argmax(np.where(mask, scores, -np.inf))), scores

def terminal_utilities(p, fee, eta):
    """Utility before the current decision's common inclusive-call cost."""
    require(0 <= p <= 1, "POSTERIOR_RANGE")
    _, _, zero = terms(fee, eta)
    plus = 1-fee-LAMBDA*max(fee-1-eta, F())
    minus = -1-fee-LAMBDA*max(fee+1-eta, F())
    return {0: zero, 4: (1-p)*plus+p*minus, 5: p*plus+(1-p)*minus}

def restricted_teacher(np, law, posterior, aug, phi, parent, counts, capture_values=False):
    """V includes current/future calls; U excludes only the current call."""
    require(type(capture_values) is bool, "TEACHER_CAPTURE_BOOLEAN")
    nrows = len(aug["keys"])
    terminal_hex = [None]*nrows if capture_values else None
    values = [F()] * nrows
    free_values = [F()] * nrows
    target = np.full((nrows, 3), np.nan, dtype="<f8")
    target_mask = np.zeros((nrows, 3), dtype="u1")
    actions = bytearray(nrows)
    free_actions = bytearray(nrows)
    terminal_choices = bytearray(nrows)
    max_rounding = F()
    rounded_label_changes = 0
    for n in range(nrows-1, -1, -1):
        i, fee = aug["keys"][n]
        eta = aug["eta"]
        scale, _, _ = terms(fee, eta)
        require(all(law["masks"][i][a] for a in TERMINAL), "ALL_FIXED_TERMINALS_LEGAL")
        terminal, terminal_word, _ = fixed_terminal(np, posterior[i], phi[n])
        if capture_values:
            terminal_hex[n] = float(terminal_word).hex()
        utility = terminal_utilities(posterior[i], fee, eta)
        restricted = {terminal: utility[terminal]-COST}
        unrestricted = {a: utility[a]-COST for a in TERMINAL}
        ideal_q = parent[i, :3].copy()
        for a in (1, 2, 3):
            if not law["masks"][i][a]:
                continue
            expected = bounded(sum((p * values[j] for p, j, _ in aug["edges"][n][a]), F()))
            free_expected = bounded(sum((p * free_values[j] for p, j, _ in aug["edges"][n][a]), F()))
            restricted[a], unrestricted[a] = expected-COST, free_expected-COST
            target_q = bounded(terminal_word + (expected-utility[terminal])/scale)
            exact_residual = bounded(target_q - F(float(parent[i, a-1])))
            residual = float(exact_residual)
            require(np.isfinite(residual), "TARGET_F64_FINITE")
            target[n, a-1], target_mask[n, a-1] = residual, 1
            ideal_q[a-1] = parent[i, a-1] + residual
            max_rounding = max(max_rounding, abs(F(residual)-exact_residual))
            counts["restricted_teacher_continuation_values"] += 1
            counts["unrestricted_diagnostic_continuation_values"] += 1
        action = min(restricted, key=lambda a: (-restricted[a], a))
        free_action = min(unrestricted, key=lambda a: (-unrestricted[a], a))
        values[n], free_values[n] = bounded(restricted[action]), bounded(unrestricted[free_action])
        require(free_values[n] >= values[n], "UNRESTRICTED_TEACHER_DOMINATES")
        actions[n], free_actions[n], terminal_choices[n] = action, free_action, terminal
        d = float(2 * posterior[i] - 1)
        rounded_scores = np.asarray([0., *ideal_q, -d-phi[n,51], d-phi[n,51]], dtype="<f8")
        rounded = int(np.argmax(np.where(law["masks"][i], rounded_scores, -np.inf)))
        rounded_label_changes += rounded != action
        counts["restricted_teacher_Bellman_states"] += 1
        counts["unrestricted_diagnostic_Bellman_states"] += 1
    counts["restricted_teacher_DPs"] += 1
    counts["unrestricted_diagnostic_DPs"] += 1
    diagnostic = {
        "restricted_root_value": str(values[0]),
        "unrestricted_root_value": str(free_values[0]),
        "lost_terminal_freedom_root_gap": str(free_values[0]-values[0]),
        "max_exact_residual_to_f64_error": str(max_rounding),
        "restricted_teacher_actions_changed_by_residual_F64_rounding": rounded_label_changes,
        "nodes": nrows, "target_words": int(target_mask.sum()),
        "not_a_minimum_error_certificate_for_the_159_parameter_class": True,
        "terminal_choices_hex": bytes(terminal_choices).hex(),
        "restricted_actions_hex": bytes(actions).hex(),
        "unrestricted_actions_hex": bytes(free_actions).hex(),
    }
    if capture_values:
        captured = []
        used = 1024 + sum(len(x)+4 for x in terminal_hex)
        complete = True
        for value in values:
            text = str(value)
            used += len(text)+4
            if used > 8 << 20:
                complete = False
                break
            captured.append(text)
        snapshot = {
            "fixed_train_world_ordinal": 0,
            "scope": "values already computed by the planned restricted teacher; no extra DP/PMF/head",
            "complete_restricted_V_saved": complete,
            "terminal_score_f64_hex": terminal_hex,
            "restricted_V": captured if complete else None,
            "status": "complete" if complete else "unavailable_byte_cap_no_replacement_world",
            "node_order": "same ordered exact fee keys and phi rows",
            "exact_A_reconstructible_from_saved_fee_and_eta": True,
            "student_scores_and_occupancy_not_computed_by_TRAIN": True,
        }
        from common import wire
        if len(wire(snapshot)) > 8 << 20:
            snapshot["restricted_V"] = None
            snapshot["complete_restricted_V_saved"] = False
            snapshot["status"] = "unavailable_byte_cap_no_replacement_world"
        diagnostic["already_computed_teacher_snapshot"] = snapshot
    return target, target_mask, bytes(actions), diagnostic

def pmf(law, posterior, aug, actions, counts):
    occupancy = [F()] * len(aug["keys"])
    occupancy[0] = F(1)
    payoff = defaultdict(F)
    calls = fees = completion = F()
    for n, ((i, fee), action) in enumerate(zip(aug["keys"], actions, strict=True)):
        require(law["masks"][i][action], "POLICY_LEGAL")
        mass = occupancy[n]
        if not mass:
            continue
        calls = bounded(calls + mass)
        if action == 0:
            payoff[-fee] = bounded(payoff[-fee] + mass)
        elif action in (4, 5):
            correct = posterior[i] if action == 5 else 1-posterior[i]
            payoff[1-fee] = bounded(payoff[1-fee] + mass*correct)
            payoff[-1-fee] = bounded(payoff[-1-fee] + mass*(1-correct))
            completion = bounded(completion + mass)
        else:
            for p, child, cost in law["edges"][i][action]:
                dest = aug["index"][child, fee+cost]
                require(dest > n, "PMF_DAG_EDGE")
                occupancy[dest] = bounded(occupancy[dest] + mass*p)
                fees = bounded(fees + mass*p*cost)
                counts["PMF_selected_edges"] += 1
        counts["PMF_positive_states"] += 1
    payoff = {r: p for r, p in payoff.items() if p}
    require(sum(payoff.values(), F()) == 1 and 1 <= calls <= 7
            and all(-3 <= r <= 1 for r in payoff), "COMPLETE_PMF")
    counts["complete_conditional_PMFs"] += 1
    return dict(payoff=payoff, mean=bounded(sum((r*p for r,p in payoff.items()), F())),
                calls=calls, fees=fees, completion=completion)

def encode_pmf(x):
    return {"payoff": [[str(r), str(p)] for r,p in sorted(x["payoff"].items())],
            **{k: str(x[k]) for k in ("mean", "calls", "fees", "completion")}}

def decode_pmf(x):
    out = {"payoff": {F(r): F(p) for r,p in x["payoff"]},
           **{k: F(x[k]) for k in ("mean", "calls", "fees", "completion")}}
    require(sum(out["payoff"].values(), F()) == 1, "SAVED_PMF_MASS")
    return out

def pool(distributions):
    n = len(distributions)
    require(n > 0, "NONEMPTY_POOL")
    payoff = defaultdict(F)
    scalar = {k: F() for k in ("mean", "calls", "fees", "completion")}
    for d in distributions:
        for r,p in d["payoff"].items():
            payoff[r] = bounded(payoff[r] + p/n)
        for k in scalar:
            scalar[k] = bounded(scalar[k] + d[k]/n)
    require(sum(payoff.values(), F()) == 1, "POOLED_MASS")
    return dict(payoff=dict(payoff), **scalar)

def metrics(d):
    remaining, total = F(1,20), F()
    eta = None
    for reward, mass in sorted(d["payoff"].items()):
        take = min(remaining, mass)
        total = bounded(total - take*reward)
        remaining -= take
        if remaining == 0:
            eta = -reward
            break
    require(remaining == 0, "CVaR_COMPLETE_TAIL")
    risk = bounded(20*total)
    return {"mean": d["mean"], "risk": risk, "calls": d["calls"],
            "J": bounded(d["mean"]-risk/4-d["calls"]/100), "eta": eta}
