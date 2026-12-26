"""Fixed finite nonzero recursion; source only, no I/O/model/fit calls.
Both compared programs use the same declared scored/paid protocol.
Original f=0 sources and the original cheap baseline remain unchanged.
"""
from fractions import Fraction
from english_pair_math import (HISTORIES, Q24, Q32, canonical, controls,
                              legal, nominal_budget, pin, terminal_utility)

OBJECTIVE = "hepta.english-pair.refine-y-recursive.v1"
CAPS = {"guards": 200000, "rational_ops": 200000, "phi_calls": 256,
        "groups": 320, "terminal_atoms": 320, "refine_atoms": 256,
        "risk_atoms": 1152, "feature_words": 98304, "target_slots": 896,
        "identity_bytes": 16777216, "identity_hashes": 1}
BITS = 8192


def work_new():
    return {**{k: 0 for k in CAPS}, "max_bits": 0, "phase": "admission",
            "prefix": [], "first_error": None}


def charge(work, key, amount=1):
    if type(amount) is not int or amount < 0 or work[key] + amount > CAPS[key]:
        raise ValueError("cap:" + key)
    work[key] += amount


def require(work, condition, rule):
    charge(work, "guards")
    if not condition:
        raise ValueError(rule)


def bounded(work, value):
    charge(work, "rational_ops")
    x = value if isinstance(value, Fraction) else Fraction(value)
    bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length(), 1)
    work["max_bits"] = max(work["max_bits"], bits)
    require(work, bits <= BITS, "rational8192")
    return x


def public(x):
    return [str(x.numerator), str(x.denominator)]


def exact_mean(work, values):
    require(work, 0 < len(values) <= 64, "positive bounded conditional support")
    total = Fraction(0)
    for value in values:
        total = bounded(work, total + value)
    return bounded(work, total / len(values))


def phi(work, P_q32, value, mode="recursive"):
    charge(work, "phi_calls")
    require(work, len(P_q32) == 2 and all(
        type(p) is int and abs(p) <= Q32 for p in P_q32), "bounded P2")
    y = bounded(work, value)
    require(work, -4 <= y <= 0, "invariant continuation box")
    require(work, mode in ("recursive", "f0"), "fixed operator profile")
    if mode == "f0":
        return y
    a = bounded(work, Fraction(4 * Q32 - sum(P_q32), 256 * Q32))
    require(work, Fraction(1, 128) <= a <= Fraction(3, 128), "coefficient range")
    product = bounded(work, y * bounded(work, y + 4))
    result = bounded(work, y + bounded(work, a * product))
    require(work, -4 <= result <= 0, "operator preserves box")
    return result


def actor_controls(history, true_P, budget, decisions, representation="true-P"):
    """Only critic/actor input is masked; never mutate true_P or the driver."""
    if representation not in ("true-P", "mask-P"):
        raise ValueError("representation")
    row = controls(history, true_P, budget, decisions)
    if representation == "mask-P":
        row[1], row[2] = 0, 0
    return row


def fixed_baseline_table(rows):
    """Fixed L then R then Emit under the same scored/paid protocol."""
    return {row["episode_id"]: {str(h): (1 if 0 not in h else
            (2 if 1 not in h else 0)) for h in HISTORIES} for row in rows}


def _boundary(history, P):
    return {"history": list(history), "P_q32": list(P),
            "budget": nominal_budget(history), "logical_ticks": len(history),
            "paid_mask": [0, 0], "completed_mask": [0, 0],
            "outputs": [None, None]}


def _terminal_counts(history, emit):
    return {"encoder": 2 + len(history), "task_reader": 2 if emit else 0,
            "decisions": len(history) + 1, "preference": len(history)}


def recursive_catalogue(rows, labels, task_scores, feature_q24, P_states,
                        selected=None, mode="recursive",
                        source_scope="nominal_complete_catalogue"):
    """selected=None: physical-menu oracle; otherwise one complete policy table.
    Potential features/labels are offline inputs, not actor arguments.
    P_states contains TRUE P, even for actor representation='mask-P'.
    """
    work = work_new()
    out = {"schema": "hepta.english-pair.recursive-catalogue.v1", "complete": False,
           "first_error": None, "work": work, "teacher": {}, "root": None,
           "actual_forward_calls": 0, "physical_price": None,
           "source_scope": source_scope, "mode": mode, "objective": OBJECTIVE,
           "program": "common-scored-paid", "groups": []}
    try:
        require(work, source_scope == "nominal_complete_catalogue",
                "failure-inclusive production law not supplied")
        require(work, type(rows) is list and 1 <= len(rows) <= 64, "bounded root support")
        require(work, mode in ("recursive", "f0"), "profile")
        require(work, selected is None or type(selected) is dict, "policy table")
        ids = [row["episode_id"] for row in rows]
        require(work, all(type(e) is str and 0 < len(e) <= 128 for e in ids)
                and len(set(ids)) == len(ids), "unique finite episode joins")
        require(work, set(labels) == set(task_scores) == set(feature_q24) == set(ids),
                "one common complete root law")
        require(work, P_states is not None or len(rows) <= 2,
                "explicit true-P table required outside closed two-atom checks")
        require(work, P_states is None or set(P_states) == set(ids), "preference joins")
        require(work, selected is None or set(selected) == set(ids), "policy joins")
        fp, pv, score_for_words, clean_rows = {}, {}, {}, []
        expected_h = {str(h) for h in HISTORIES}
        for row in rows:
            e = row["episode_id"]
            require(work, len(row["sides"]) == 2 and all(
                type(row["sides"][j][level]) is str and
                0 < len(row["sides"][j][level]) <= 4096
                for j in (0, 1) for level in ("prefix", "full")), "visible text shape")
            clean_rows.append({"episode_id": e, "sides": [
                {level: row["sides"][j][level] for level in ("prefix", "full")}
                for j in (0, 1)]})
            require(work, len(labels[e]) == 2 and all(type(x) is int and x in (0, 1)
                    for x in labels[e]), "offline independent outcome bits")
            require(work, len(task_scores[e]) == len(feature_q24[e]) == 2 and all(
                len(task_scores[e][j]) == len(feature_q24[e][j]) == 2
                for j in (0, 1)), "potential catalogue shape")
            fp[e] = [[], []]
            for side in (0, 1):
                for level in (0, 1):
                    score, words = task_scores[e][side][level], feature_q24[e][side][level]
                    require(work, type(score) is int and abs(score) <= 8 * Q24,
                            "original task score profile")
                    require(work, len(words) == 384 and all(type(x) is int and
                            abs(x) <= Q24 for x in words), "full384 exact visible features")
                    charge(work, "feature_words", 384)
                    word_tuple = tuple(words)
                    require(work, word_tuple not in score_for_words or
                            score_for_words[word_tuple] == score,
                            "shared task head is a function of visible full384")
                    score_for_words[word_tuple] = score
                    fp[e][side].append(word_tuple)
            pv[e] = {}
            require(work, P_states is None or set(P_states[e]) == expected_h,
                    "complete preference histories")
            if selected is not None:
                require(work, set(selected[e]) == expected_h, "complete policy histories")
            for history in HISTORIES:
                p = (0, 0) if P_states is None else tuple(P_states[e][str(history)])
                require(work, len(p) == 2 and all(type(x) is int and abs(x) <= Q32 for x in p),
                        "exact preference domain")
                require(work, history != () or p == (0, 0), "initial P0")
                pv[e][history] = p
        for history in HISTORIES:
            require(work, len({pv[e][history] for e in ids}) == 1,
                    "parent P is reconstructible from ordered history")
        # Include true P in the same-input identity. A physical P0 intervention
        # cannot pass compare_catalogues as a same-objective representation ablation.
        common = {"rows": clean_rows, "labels": labels, "task_scores": task_scores,
                  "feature_q24": feature_q24, "root_mass": ["1", str(len(rows))],
                  "true_P": {str(h): list(pv[ids[0]][h]) for h in HISTORIES},
                  "terminal_contract": "original REFERENCE_OBJECTIVE coefficients",
                  "program": "common-scored-paid"}
        identity_raw = canonical(common)
        charge(work, "identity_bytes", len(identity_raw))
        charge(work, "identity_hashes")
        out["common_input_pin"] = pin(identity_raw)
        del identity_raw, common
        work["prefix"].append({"stage": "admitted", "root_atoms": len(ids),
                               "law": "uniform same ordered atoms", "mode": mode})
        work["phase"] = "information"
        groups, by_atom, group_keys = {}, {}, []
        for history in HISTORIES:
            for row in rows:
                e = row["episode_id"]
                # Preserve all previously visible text AND full384 word vectors.
                observed = [("prefix", j, row["sides"][j]["prefix"], fp[e][j][0])
                            for j in (0, 1)]
                observed += [("refine", j, row["sides"][j]["full"], fp[e][j][1])
                             for j in history]
                boundary = _boundary(history, pv[e][history])
                group_key = (history, tuple(observed), canonical(boundary))
                if group_key not in groups:
                    charge(work, "groups")
                    groups[group_key] = []
                    group_keys.append(group_key)
                groups[group_key].append(e)
                by_atom[(e, history)] = group_key
        group_id = {key: i for i, key in enumerate(group_keys)}
        for key in group_keys:
            history, _, _ = key
            atoms = groups[key]
            if selected is not None:
                choices = [selected[e][str(history)] for e in atoms]
                require(work, all(type(a) is int and 0 <= a < 4 and legal(history)[a]
                        for a in choices), "policy legal action")
                require(work, len(set(choices)) == 1,
                        "policy may use only the observed group")
        work["prefix"].append({"stage": "information", "groups": len(groups),
                               "all_policy_histories_checked": selected is not None})
        work["phase"] = "backup"
        memo = {}

        def solve(group_key):
            if group_key in memo:
                return memo[group_key]
            history, _, _ = group_key
            atoms = groups[group_key]
            P = pv[atoms[0]][history]
            q, risks, mean_g = [None] * 4, [None] * 4, [None] * 4
            utilities, errors = [], [[], []]
            for e in atoms:
                predicted = [int(task_scores[e][j][int(j in history)] > 0) for j in (0, 1)]
                pair_error = [int(predicted[j] != labels[e][j]) for j in (0, 1)]
                raw = terminal_utility(pair_error, _terminal_counts(history, True))
                utilities.append(bounded(work, Fraction(raw[0], raw[1])))
                charge(work, "terminal_atoms")
                for j in (0, 1):
                    errors[j].append(Fraction(pair_error[j]))
                    charge(work, "risk_atoms")
            q[0] = exact_mean(work, utilities)
            mean_g[0] = q[0]
            risks[0] = [exact_mean(work, values) for values in errors]
            for action, side in ((1, 0), (2, 1)):
                if side in history:
                    continue
                children = [solve(by_atom[(e, history + (side,))]) for e in atoms]
                # Nonlinearity is applied to EACH conditional child continuation.
                q[action] = exact_mean(work, [phi(work, P, child["value"], mode)
                                              for child in children])
                mean_g[action] = exact_mean(work, [child["mean_g"] for child in children])
                risks[action] = [exact_mean(work, [child["risk"][j] for child in children])
                                 for j in (0, 1)]
                charge(work, "refine_atoms", len(atoms))
                charge(work, "risk_atoms", 2 * len(atoms))
            raw = terminal_utility([1, 1], _terminal_counts(history, False))
            q[3] = bounded(work, Fraction(raw[0], raw[1]))
            mean_g[3] = q[3]
            risks[3] = [Fraction(1), Fraction(1)]
            available = [a for a in range(4) if q[a] is not None]
            if selected is None:
                best = max(q[a] for a in available)
                # This oracle tie rule is not the old actor's unconditional abstain.
                action = min(a for a in available if q[a] == best)
            else:
                action = selected[atoms[0]][str(history)]
            entry = {"q": q, "value": q[action], "risk": risks[action],
                     "mean_g": mean_g[action], "action": action}
            memo[group_key] = entry
            report = {"group": group_id[group_key], "support": list(atoms),
                      "boundary": _boundary(history, P), "q": [
                          None if value is None else public(value) for value in q],
                      "selected": action, "value": public(entry["value"]),
                      "risk": [public(x) for x in entry["risk"]],
                      "mean_terminal_utility": public(entry["mean_g"])}
            out["groups"].append(report)
            work["prefix"].append({"stage": "group_complete", "group": group_id[group_key],
                                   "history": list(history), "selected": action})
            return entry

        for row in rows:
            e = row["episode_id"]
            out["teacher"][e] = {}
            for history in HISTORIES:
                state = solve(by_atom[(e, history)])
                values = state["q"]
                charge(work, "target_slots", sum(x is not None for x in values))
                out["teacher"][e][str(history)] = {
                    "group": group_id[by_atom[(e, history)]],
                    "q": [None if x is None else public(x) for x in values]}
        roots = [solve(by_atom[(e, ())]) for e in ids]
        out["root"] = {"law": "uniform all original ordered atoms",
                       "atoms": len(ids), "value": public(exact_mean(
                           work, [node["value"] for node in roots])),
                       "risk": [public(exact_mean(work, [node["risk"][j] for node in roots]))
                                for j in (0, 1)],
                       "mean_terminal_utility": public(exact_mean(
                           work, [node["mean_g"] for node in roots]))}
        require(work, work["target_slots"] == 14 * len(ids), "complete legal target slots")
        out["oracle_scope"] = "full observable-history physical menu" if selected is None else None
        out["risk_optimality_claim"] = False
        out["fit_or_runtime_called"] = False
        work["phase"] = "complete"
        out["complete"] = True
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "phase": work["phase"]}
        out["complete"] = False
        out["first_error"] = error
        work["first_error"] = error
    return out


def critic_targets(result):
    """Small exact bridge to the ORIGINAL critic_fit target shape; no fit is called."""
    if (result.get("complete") is not True or result.get("first_error") is not None
            or result.get("mode") != "recursive"
            or result.get("oracle_scope") != "full observable-history physical menu"
            or result.get("root", {}).get("atoms") != 64):
        raise ValueError("complete64 recursive teacher required")
    output, slots = {}, 0
    for episode, histories in result["teacher"].items():
        if len(output) >= 64 or set(histories) != {str(h) for h in HISTORIES}:
            raise ValueError("bounded complete teacher rows")
        output[episode] = {}
        for history in HISTORIES:
            row = histories[str(history)]
            if len(row["q"]) != 4:
                raise ValueError("four action slots")
            q = []
            for value in row["q"]:
                if value is None:
                    q.append(None)
                    continue
                if (type(value) is not list or len(value) != 2 or
                        any(type(s) is not str or len(s) > 2500 for s in value)):
                    raise ValueError("bounded public rational")
                n, d = int(value[0]), int(value[1])
                if d <= 0 or not -4 * d <= n <= 0:
                    raise ValueError("unchanged /64 target domain")
                q.append((n, d))
                slots += 1
            if [x is not None for x in q] != legal(history):
                raise ValueError("unchanged legal target mask")
            output[episode][str(history)] = {"q": q}
    if len(output) != 64 or slots != 896:
        raise ValueError("exact320 Ready and896 targets")
    return output


def compare_catalogues(candidate, baseline):
    """Same finite root law, TRUE-P table, operator and cost protocol only."""
    out = {"schema": "hepta.english-pair.recursive-comparison.v1", "complete": False,
           "first_error": None, "same_mu_gain": None, "risk_delta": None,
           "arithmetic_quality_gate_passed": False, "production_adopted": False,
           "physical_resource_gate": None, "generalization_claim": False}
    try:
        for result in (candidate, baseline):
            if result.get("complete") is not True or result.get("first_error") is not None:
                raise ValueError("two complete catalogues required")
        for field in ("common_input_pin", "mode", "objective", "program", "source_scope"):
            if candidate.get(field) != baseline.get(field):
                raise ValueError("same " + field + " required")
        if candidate["objective"] != OBJECTIVE:
            raise ValueError("fixed objective identity")
        def value(pair):
            if (type(pair) is not list or len(pair) != 2 or
                    any(type(s) is not str or len(s) > 2500 for s in pair)):
                raise ValueError("bounded public rational")
            n, d = int(pair[0]), int(pair[1])
            if d <= 0:
                raise ValueError("positive denominator")
            return Fraction(n, d)
        gain = value(candidate["root"]["value"]) - value(baseline["root"]["value"])
        risk_delta = [value(candidate["root"]["risk"][j]) -
                      value(baseline["root"]["risk"][j]) for j in (0, 1)]
        mean_gain = value(candidate["root"]["mean_terminal_utility"]) - value(
            baseline["root"]["mean_terminal_utility"])
        out.update(same_mu_gain=public(gain), risk_delta=[public(x) for x in risk_delta],
                   mean_terminal_utility_gain=public(mean_gain),
                   arithmetic_quality_gate_passed=gain > 0 and all(x <= 0 for x in risk_delta),
                   root_law=candidate["root"]["law"], root_atoms=candidate["root"]["atoms"],
                   mode=candidate["mode"], common_input_pin=candidate["common_input_pin"])
        out["complete"] = True
    except Exception as exc:
        out["complete"] = False
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    return out
