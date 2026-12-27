"""Exact post-analysis of one saved nonzero fit. No teacher or policy execution.

Every Bellman check uses saved child values. Forward weights transport saved
local differences; they do not create a new rollout or a replacement teacher.
The caller supplies fully pinned JSON objects and owns every read/write/clock.
"""
from fractions import Fraction

Q24, Q32 = 1 << 24, 1 << 32
HISTORIES = ((), (0,), (1,), (0, 1), (1, 0))
OBJECTIVE = "hepta.english-pair.refine-y-recursive.v1"
NAMES = ("RECURSIVE_FIT_PROBLEM.json", "RECURSIVE_TEACHER.json",
         "RECURSIVE_ACTOR_AUDIT.json", "QUANTIZED_FIT_SCORES.json",
         "RECURSIVE_WORK.json", "RECURSIVE_TRAINED_BUNDLE.json", "SUMMARY.json")
INPUT_PINS = {
    "RECURSIVE_FIT_PROBLEM.json": {
        "bytes": 2262322,
        "sha256": "d22492089998922d03c0c198398e253a847e6b6787b129df46021b5f2a720379"
    },
    "RECURSIVE_TEACHER.json": {
        "bytes": 221069,
        "sha256": "0b5a6c61aa6cb05a7cc310066333afff10a17ccc550c592483e990b2b2b260c2"
    },
    "RECURSIVE_ACTOR_AUDIT.json": {
        "bytes": 92279,
        "sha256": "a8f6f4379d8a6e56b972bac152ca68413110b9c098d3b1bd49f46e51e4cc9fd7"
    },
    "QUANTIZED_FIT_SCORES.json": {
        "bytes": 112727,
        "sha256": "4d52b6770fc3a4c095d386a0ca25cadf330277b678a5ef1e40d2f38ef2d4ae4d"
    },
    "RECURSIVE_WORK.json": {
        "bytes": 18664,
        "sha256": "a3a7b73b5cb0f4fefb4ac9cee722c75fce1007a55c5b2fdf3b62007ae2429803"
    },
    "RECURSIVE_TRAINED_BUNDLE.json": {
        "bytes": 6699,
        "sha256": "8a66caaad87b9b1498f02de6d746c7d2c79618835146a0355b92a2f816af6565"
    },
    "SUMMARY.json": {
        "bytes": 1954,
        "sha256": "a17b4b8b173555070a0ab163ee6c22c5b8f6c45a209b71a06c7a44e5648bc311"
    }
}
CAPS = {"guards": 1000000, "rational_results": 250000, "rational_adds": 100000,
        "rational_subtracts": 100000, "rational_multiplies": 100000,
        "rational_divides": 10000, "rational_parses": 20000,
        "feature_words": 256000, "score_words": 1280, "target_slots": 896,
        "nodes": 320, "kernel_edges": 256, "saved_backup_checks": 4096,
        "selected_edges": 256, "transport_updates": 1536,
        "representation_classes": 320, "representation_action_slots": 1280,
        "clock_callbacks": 10000, "phi_checks": 10000, "secant_checks": 1024,
        "integer_string_parses": 40000}
BITS = 8192


def analyze_saved(records, state, tick):
    """One bounded deterministic analysis; no alternate data or policy argument."""
    if type(state) is not dict or state:
        raise ValueError("fresh caller-owned analysis state")
    state.update(schema="hepta.english384.saved-secant-analysis.v1",
        complete=False, first_error=None, phases={}, input_admission={},
        nodes={}, transports={}, representation={}, root=None,
        work={**{key: 0 for key in CAPS}, "max_bits": 0, "max_pre_reduction_bit_upper": 0, "phase": "admission",
              "completed_node_prefix": []},
        new_teacher_calls=0, new_fit_calls=0, new_actor_rollouts=0,
        new_encoder_forwards=0, new_head_calls=0, new_preference_steps=0,
        calibration_rows_read=0, test_rows_read=0, production_adopted=False,
        population_or_failure_law_claim=False, beats_original_cheap_baseline=None)
    w = state["work"]

    def charge(key, amount=1):
        if type(amount) is not int or amount < 0 or w[key] + amount > CAPS[key]:
            raise ValueError("cap:" + key)
        w[key] += amount

    def check(ok, rule):
        charge("guards")
        if not ok:
            raise ValueError(rule)

    def clock():
        charge("clock_callbacks")
        tick()

    def checked(x):
        charge("rational_results")
        check(type(x) is Fraction, "exact Fraction result")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length(), 1)
        w["max_bits"] = max(w["max_bits"], bits)
        check(bits <= BITS, "rational8192")
        if w["rational_results"] % 256 == 0:
            clock()
        return x

    def prebound(x, y, kind):
        xn, xd = abs(x.numerator).bit_length(), x.denominator.bit_length()
        yn, yd = abs(y.numerator).bit_length(), y.denominator.bit_length()
        if kind == "sum":
            bound = max(xn + yd, yn + xd) + 1
            bound = max(bound, xd + yd)
        elif kind == "product":
            bound = max(xn + yn, xd + yd)
        else:
            bound = max(xn + yd, xd + yn)
        w["max_pre_reduction_bit_upper"] = max(w["max_pre_reduction_bit_upper"], bound)
        check(bound <= 2 * BITS + 1, "bounded pre-reduction operands")

    def add(x, y):
        charge("rational_adds")
        prebound(x, y, "sum")
        return checked(x + y)

    def sub(x, y):
        charge("rational_subtracts")
        prebound(x, y, "sum")
        return checked(x - y)

    def mul(x, y):
        charge("rational_multiplies")
        prebound(x, y, "product")
        return checked(x * y)

    def div(x, y):
        charge("rational_divides")
        check(y != 0, "nonzero exact denominator")
        prebound(x, y, "quotient")
        return checked(x / y)

    def rat(n, d=1):
        check(type(n) is int and type(d) is int and d > 0
              and max(abs(n).bit_length(), d.bit_length(), 1) <= BITS,
              "bounded integer rational construction")
        return checked(Fraction(n, d))

    def unpack(pair):
        charge("rational_parses")
        check(type(pair) is list and len(pair) == 2 and all(
              type(s) is str and 0 < len(s) <= 2467 for s in pair),
              "two bounded decimal strings")
        for i, s in enumerate(pair):
            t = s[1:] if i == 0 and s.startswith("-") else s
            check(t and all("0" <= c <= "9" for c in t)
                  and (t == "0" or not t.startswith("0"))
                  and s != "-0", "canonical rational integer")
        charge("integer_string_parses", 2)
        n, d = int(pair[0]), int(pair[1])
        x = rat(n, d)
        check([str(x.numerator), str(x.denominator)] == pair,
              "reduced canonical saved rational")
        return x

    def pub(x):
        return [str(x.numerator), str(x.denominator)]

    def total(values):
        result = ZERO
        for value in values:
            result = add(result, value)
        return result

    def available(history):
        return [0] + ([1] if 0 not in history else []) + (
            [2] if 1 not in history else []) + [3]

    def phi(a, y):
        charge("phi_checks")
        check(NEG4 <= y <= ZERO, "saved continuation in invariant box")
        return add(y, mul(a, mul(y, add(y, FOUR))))

    def secant(a, x, y):
        charge("secant_checks")
        k = add(ONE, mul(a, add(add(x, y), FOUR)))
        check(LOW <= k <= HIGH and k > ZERO, "positive exact secant")
        check(sub(phi(a, x), phi(a, y)) == mul(k, sub(x, y)),
              "exact polynomial secant identity")
        return k

    ZERO, ONE, FOUR = rat(0), rat(1), rat(4)
    NEG4, LOW, HIGH = rat(-4), rat(29, 32), rat(35, 32)
    try:
        clock()
        check(type(records) is dict and set(records) == set(NAMES),
              "exact seven saved records")
        problem, teacher, audit, scores, oldwork, bundle, summary = (
            records[name] for name in NAMES)
        check(problem["schema"] == "hepta.english384.nonzero-fit-problem.v1"
              and problem["complete"] is True and problem["first_error"] is None
              and problem["fit_calls"] == problem["model_calls"] == 0,
              "original completed prepared problem")
        check(teacher == problem["teacher"]
              and teacher["schema"] == "hepta.english-pair.recursive-catalogue.v1"
              and teacher["complete"] is True and teacher["first_error"] is None
              and teacher["objective"] == OBJECTIVE and teacher["mode"] == "recursive"
              and teacher["program"] == "common-scored-paid"
              and teacher["source_scope"] == "nominal_complete_catalogue"
              and teacher["oracle_scope"] == "full observable-history physical menu"
              and teacher["root"]["atoms"] == 64,
              "separate saved teacher equals embedded original")
        check(audit["schema"] == "hepta.english384.nonzero-actor-audit.v1"
              and audit["complete"] is True and audit["first_error"] is None
              and audit["representation"] == "true-P"
              and audit["fits"] == audit["model_calls"] == 0
              and audit["production_adopted"] is False,
              "original completed actor audit")
        check(scores["schema"] == "hepta.english384.nonzero-fit-scores.v1"
              and scores["complete"] is True and scores["representation"] == "true-P"
              and scores["selector"] == "original_unique_else_abstain"
              and scores["actual_encoder_forwards"] == scores["live_episodes_executed"] == 0,
              "saved actual exported scores and original selector")
        check(bundle["schema"] == "hepta.english384.nonzero-trained-bundle.v1"
              and bundle["same_true_P"] is True and bundle["new_fit_count"] == 1
              and bundle["production_adopted"] is False,
              "same original fitted artifact provenance")
        check(summary["schema"] == "hepta.english384.recursive-summary.v1"
              and summary["passed"] is summary["reference_complete"] is True
              and summary["first_error"] is summary["late_output_error"] is None
              and summary["cleanup_errors"] == []
              and summary["fit_comparison"] == audit["comparison"]
              and summary["critic_completed_updates"] == oldwork["fit_completed_updates"] == 200
              and summary["critic_fit_attempts"] == summary["critic_fit_returns"] == 1
              and summary["recursive_teacher_attempts"] == summary["recursive_teacher_returns"] == 1
              and summary["constructor_returns"] == summary["actual_forward_attempts"]
                  == summary["actual_forward_returns"] == summary["task_fits"]
                  == summary["preference_fits"] == summary["calibration_rows_consumed"]
                  == summary["test_rows_consumed"] == 0,
              "old H summary is not new computation")
        check(oldwork["teacher"] == teacher["work"]
              and oldwork["prepare"] == problem["work"]
              and oldwork["audit"]["work"] == audit["work"]
              and oldwork["readout"] == scores["work"]
              and oldwork["teacher_rebuild_attempts"] == oldwork["teacher_rebuild_returns"] == 1
              and oldwork["critic_fit_attempts"] == oldwork["critic_fit_returns"] == 1
              and oldwork["original_task_reader_calls"] == oldwork["original_P_step_calls"]
                  == oldwork["encoder_forwards"] == oldwork["calibration_rows"]
                  == oldwork["test_rows"] == 0 and oldwork["live_physical_paid_Emit"] is False,
              "same-run original work, without replay")
        def named(name):
            return dict(INPUT_PINS[name], name=name)
        check(bundle["teacher"] == named("RECURSIVE_TEACHER.json")
              and bundle["problem"] == scores["problem"] == named("RECURSIVE_FIT_PROBLEM.json")
              and oldwork["audit"]["pin"] == named("RECURSIVE_ACTOR_AUDIT.json")
              and scores["model"] == bundle["artifacts"]["CRITIC_Q24.json"],
              "original named artifact and problem receipts")
        kernel = problem["kernel"]
        check(kernel["objective"] == OBJECTIVE and kernel["mode"] == "recursive"
              and kernel["program"] == "common-scored-paid"
              and kernel["source_scope"] == "nominal_complete_catalogue"
              and kernel["root_denominator"] == 64
              and kernel["common_input_pin"] == teacher["common_input_pin"]
                  == audit["comparison"]["common_input_pin"],
              "same root law and operator")
        nodes, joins = kernel["nodes"], problem["joins"]
        check(type(nodes) is dict and 1 <= len(nodes) <= 320
              and len(joins) == len(problem["feature_rows_q24"])
                  == len(problem["target_rows"]) == len(problem["legal_rows"])
                  == len(scores["rows"]) == 320, "fixed320 design")
        gids = set(nodes)
        check(gids == set(audit["policy"]) == set(audit["node_bounds"])
              == set(audit["candidate"]["nodes"]) == set(audit["baseline"]["nodes"])
              and all(type(g) is str and g.isascii() and g.isdecimal()
                      and str(int(g)) == g and 0 <= int(g) < 320 for g in gids),
              "complete saved node joins")
        reports = {str(row["group"]): row for row in teacher["groups"]}
        check(len(reports) == len(teacher["groups"]) == len(nodes)
              and set(reports) == gids, "unique original teacher groups")
        ids = list(teacher["teacher"])
        check(len(ids) == len(set(ids)) == 64 and all(
              type(e) is str and 0 < len(e) <= 128 for e in ids), "same64 fit identities")
        check(all(set(teacher["teacher"][e]) == {str(h) for h in HISTORIES} for e in ids),
              "all five original histories")
        q, value, base, risk, base_risk, coeff, lipschitz = {}, {}, {}, {}, {}, {}, {}
        edges, actions, groups_by_feature, estimates = {}, {}, {}, {}
        for gid in sorted(gids, key=int):
            clock()
            charge("nodes")
            node, report = nodes[gid], reports[gid]
            history, support = tuple(node["history"]), node["support"]
            check(history in HISTORIES and type(support) is list
                  and 0 < len(support) <= 64 and len(set(support)) == len(support)
                  and set(support) <= set(ids), "exact observed support")
            boundary = report["boundary"]
            check(report["support"] == support and boundary["history"] == node["history"]
                  and boundary["P_q32"] == node["P_q32"]
                  and boundary["paid_mask"] == boundary["completed_mask"] == [0, 0]
                  and boundary["outputs"] == [None, None]
                  and boundary["logical_ticks"] == len(history),
                  "original Ready boundary and ordered history retained")
            P = node["P_q32"]
            check(type(P) is list and len(P) == 2 and all(
                  type(p) is int and abs(p) <= Q32 for p in P), "same true P2")
            coeff[gid] = rat(4 * Q32 - sum(P), 256 * Q32)
            check(rat(1, 128) <= coeff[gid] <= rat(3, 128), "coefficient box")
            lipschitz[gid] = unpack(node["L"])
            check(lipschitz[gid] == add(ONE, mul(FOUR, coeff[gid])),
                  "original full-box Lipschitz upper")
            legal = available(history)
            rawq = node["q_star"]
            check(rawq == report["q"] and type(rawq) is list and len(rawq) == 4
                  and [i for i, x in enumerate(rawq) if x is not None] == legal,
                  "same saved complete legal q_star")
            q[gid] = {a: unpack(rawq[a]) for a in legal}
            check(all(NEG4 <= x <= ZERO for x in q[gid].values()),
                  "all unscaled utility values in box")
            vmax = max(q[gid].values())
            check(report["value"] == pub(vmax)
                  and report["selected"] == min(a for a in legal if q[gid][a] == vmax),
                  "stored oracle maximum; no new teacher")
            actions[gid] = audit["policy"][gid]
            check(type(actions[gid]) is int and actions[gid] in legal,
                  "same original selected legal action")
            for name, dst, risk_dst in (("candidate", value, risk), ("baseline", base, base_risk)):
                old = audit[name]
                check(old["complete"] is True and old["name"] == name,
                      "complete saved policy evaluation")
                row = old["nodes"][gid]
                expected_action = actions[gid] if name == "candidate" else (
                    1 if 0 not in history else (2 if 1 not in history else 0))
                check(row["action"] == expected_action, "original candidate or fixedLR action")
                dst[gid] = unpack(row["value"])
                risk_dst[gid] = [unpack(v) for v in row["risk"]]
                check(NEG4 <= dst[gid] <= ZERO and len(risk_dst[gid]) == 2
                      and all(ZERO <= v <= ONE for v in risk_dst[gid]),
                      "saved value and independent risk domains")
            expected_actions = [a for a in legal if a in (1, 2)]
            check(set(node["children"]) == {str(a) for a in expected_actions},
                  "exact Refine menu")
            edges[gid] = {}
            for a in expected_actions:
                saved = node["children"][str(a)]
                check(type(saved) is list and 1 <= len(saved) <= 64
                      and all(type(t) is list and len(t) == 2 for t in saved),
                      "bounded saved edge rows")
                expected = {}
                for e in support:
                    child = str(teacher["teacher"][e][str(history + (a - 1,))]["group"])
                    expected[child] = expected.get(child, 0) + 1
                check(saved == [[g, n] for g, n in sorted(expected.items())],
                      "same joint-atom conditional multiplicities, no pasting")
                converted = []
                for child, count in saved:
                    charge("kernel_edges")
                    check(child in gids and type(count) is int and 1 <= count <= 64
                          and nodes[child]["history"] == list(history + (a - 1,))
                          and count == len(set(support) & set(nodes[child]["support"])),
                          "positive adjacent same-atom edge")
                    converted.append((child, rat(count, len(support))))
                check(total([p for _, p in converted]) == ONE, "full child mass")
                edges[gid][a] = converted
            for a in (0, 3):
                rr = node["terminal_risk"][str(a)]
                check(type(rr) is list and len(rr) == 2
                      and all(ZERO <= unpack(v) <= ONE for v in rr), "two terminal risks")
            check(node["terminal_risk"]["3"] == [["1", "1"], ["1", "1"]],
                  "unchanged abstention error")
        check(sum(len(nodes[g]["support"]) for g in gids) == 320,
              "five histories per atom")
        for history in HISTORIES:
            flattened = [e for g in gids if nodes[g]["history"] == list(history)
                         for e in nodes[g]["support"]]
            check(len(flattened) == 64 and set(flattened) == set(ids),
                  "each history is a partition of the same root law")
        roots = kernel["roots"]
        root_counts = {}
        for e in ids:
            g = str(teacher["teacher"][e]["()"]["group"])
            root_counts[g] = root_counts.get(g, 0) + 1
        check(roots == [[g, n] for g, n in sorted(root_counts.items())]
              and sum(n for _, n in roots) == 64
              and all(nodes[g]["history"] == [] for g, _ in roots),
              "unchanged uniform root multiplicities")

        seen, feature_for_group = set(), {}
        for i, join in enumerate(joins):
            clock()
            e, history, gid = join["episode_id"], tuple(join["history"]), str(join["group"])
            check(e in ids and history in HISTORIES and gid in gids
                  and (e, history) not in seen and nodes[gid]["history"] == list(history)
                  and e in nodes[gid]["support"]
                  and teacher["teacher"][e][str(history)] == {
                      "group": int(gid), "q": nodes[gid]["q_star"]},
                  "original row-to-observable-group join")
            seen.add((e, history))
            x, mask, targets = (problem[k][i] for k in
                               ("feature_rows_q24", "legal_rows", "target_rows"))
            legal = available(history)
            check(type(x) is list and len(x) == 800 and all(
                  type(v) is int and abs(v) <= Q24 for v in x), "full saved800 input")
            charge("feature_words", 800)
            check(type(mask) is list and len(mask) == 4
                  and all(type(v) is bool for v in mask)
                  and mask == [a in legal for a in range(4)]
                  and type(targets) is list and len(targets) == 4,
                  "same fixed legal training mask")
            for a in range(4):
                if a in legal:
                    charge("target_slots")
                    check(unpack(targets[a]) == div(q[gid][a], rat(64)),
                          "original target divided by64 once; analysis uses utility")
                else:
                    check(targets[a] is None, "unavailable target remains absent")
            row = scores["rows"][i]
            raw = row["scores_q32"]
            check(row["episode_id"] == e and row["history"] == list(history)
                  and row["P_q32"] == nodes[gid]["P_q32"] and row["complete"] is True
                  and row["projection_returned"] is row["control_returned"] is True
                  and type(raw) is list and len(raw) == 4
                  and all(type(v) is int and abs(v) <= 4 * Q32 for v in raw),
                  "actual complete original four-score row")
            charge("score_words", 4)
            best = max(raw[a] for a in legal)
            ties = [a for a in legal if raw[a] == best]
            check(row["ties"] == ties and row["selected"] == actions[gid]
                  and actions[gid] == (ties[0] if len(ties) == 1 else 3),
                  "unchanged original unique-maximum/abstain selector")
            check(gid not in estimates or estimates[gid] == raw,
                  "saved scores constant on original observable groups")
            estimates[gid] = list(raw)
            feature_key = (tuple(x), tuple(mask))
            check(gid not in feature_for_group or feature_for_group[gid] == feature_key,
                  "one deterministic input vector per original observable group")
            feature_for_group[gid] = feature_key
            bucket = groups_by_feature.setdefault(feature_key, {
                "groups": set(), "rows": 0, "representative_row": i})
            bucket["groups"].add(gid)
            bucket["rows"] += 1
        check(len(seen) == 320 and set(estimates) == gids
              and w["feature_words"] == 256000 and w["score_words"] == 1280
              and w["target_slots"] == 896, "full original design and score coverage")
        state["input_admission"] = {
            "same64_atoms": True, "saved_design_rows": 320, "saved_feature_words": 256000,
            "saved_scores": 1280, "legal_target_slots": 896, "observed_groups": len(gids),
            "common_input_pin": kernel["common_input_pin"], "new_teacher": False,
            "new_actor_or_head_execution": False, "all_scientific_inputs_are_original": True}
        state["phases"]["saved_input_join"] = "completed"
        w["phase"] = "saved_one_step_identities"
        vstar = {g: max(q[g].values()) for g in gids}

        def backup(gid, a, saved_values):
            charge("saved_backup_checks")
            if a not in edges[gid]:
                check(a in (0, 3), "same terminal menu")
                return q[gid][a]
            return total([mul(p, phi(coeff[gid], saved_values[c]))
                          for c, p in edges[gid][a]])

        def risk_backup(gid, a, saved_risks, side):
            charge("saved_backup_checks")
            if a not in edges[gid]:
                return unpack(nodes[gid]["terminal_risk"][str(a)][side])
            return total([mul(p, saved_risks[c][side]) for c, p in edges[gid][a]])

        for gid in sorted(gids, key=int):
            clock()
            for a in edges[gid]:
                check(backup(gid, a, vstar) == q[gid][a],
                      "saved q_star obeys per-child parent-P Phi")
            for name, saved_values, saved_risks in (
                    ("candidate", value, risk), ("baseline", base, base_risk)):
                a = audit[name]["nodes"][gid]["action"]
                check(backup(gid, a, saved_values) == saved_values[gid]
                      and all(risk_backup(gid, a, saved_risks, side) == saved_risks[gid][side]
                              for side in (0, 1)),
                      "saved policy one-step identity; no rollout")
        state["phases"]["saved_one_step_identities"] = "completed"
        w["phase"] = "statewise_exact_decomposition"
        order = sorted(gids, key=lambda g: (-len(nodes[g]["history"]), int(g)))
        exact_regret, coarse, exact_local_L, span_bound = {}, {}, {}, {}
        local, local_gain, local_risk, D, G, DR = {}, {}, {}, {}, {}, {}
        selected_edges = {}
        for gid in order:
            clock()
            a, raw, legal = actions[gid], estimates[gid], list(q[gid])
            qhat = {b: rat(raw[b], Q32) for b in legal}
            errors = {b: sub(qhat[b], q[gid][b]) for b in legal}
            delta = max(checked(abs(x)) for x in errors.values())
            alpha = sub(max(qhat.values()), qhat[a])
            span = sub(max(errors.values()), min(errors.values()))
            e = add(mul(rat(2), delta), alpha)
            r = sub(vstar[gid], q[gid][a])
            common_offset_slack = sub(mul(rat(2), delta), span)
            action_envelope_slack = sub(add(span, alpha), r)
            check(r >= ZERO and alpha >= ZERO and common_offset_slack >= ZERO
                  and action_envelope_slack >= ZERO and r <= add(span, alpha) <= e,
                  "exact local regret and offset-invariant upper")
            best_star = min(b for b in legal if q[gid][b] == vstar[gid])
            check(r == add(sub(qhat[best_star], qhat[a]),
                           sub(errors[a], errors[best_star])),
                  "signed score-error cancellation")
            prior = audit["node_bounds"][gid]
            check(unpack(prior["absolute_Qstar_error"]) == delta
                  and unpack(prior["actual_selector_gap"]) == alpha
                  and unpack(prior["local_regret_upper"]) == e,
                  "saved delta alpha and local envelope unchanged")
            D[gid], G[gid] = sub(vstar[gid], value[gid]), sub(value[gid], base[gid])
            DR[gid] = [sub(risk[gid][j], base_risk[gid][j]) for j in (0, 1)]
            check(D[gid] >= ZERO, "saved oracle dominates this original policy")
            ell = sub(backup(gid, a, base), base[gid])
            b_risk = [sub(risk_backup(gid, a, base_risk, j), base_risk[gid][j])
                      for j in (0, 1)]
            selected_edges[gid] = []
            terms_D, terms_G, terms_risk = [], [], [[], []]
            terms_E, terms_exact_local_L, terms_span, terms_lip = [], [], [], []
            terms_slack = []
            for child, p in edges[gid].get(a, []):
                charge("selected_edges")
                kr = secant(coeff[gid], vstar[child], value[child])
                kg = secant(coeff[gid], value[child], base[child])
                check(kr <= lipschitz[gid], "secant below original state upper")
                selected_edges[gid].append((child, p, kr, kg))
                terms_D.append(mul(mul(p, kr), D[child]))
                terms_G.append(mul(mul(p, kg), G[child]))
                for j in (0, 1):
                    terms_risk[j].append(mul(p, DR[child][j]))
                lp = mul(p, lipschitz[gid])
                terms_E.append(mul(lp, coarse[child]))
                terms_exact_local_L.append(mul(lp, exact_local_L[child]))
                terms_span.append(mul(lp, span_bound[child]))
                t_lip = mul(mul(p, sub(lipschitz[gid], kr)), D[child])
                terms_lip.append(t_lip)
                terms_slack.append(add(mul(lp, sub(coarse[child], D[child])), t_lip))
            check(D[gid] == add(r, total(terms_D))
                  and G[gid] == add(ell, total(terms_G))
                  and all(DR[gid][j] == add(b_risk[j], total(terms_risk[j])) for j in (0, 1)),
                  "three saved-value recurrences with distinct weights")
            coarse[gid] = add(e, total(terms_E))
            exact_local_L[gid] = add(r, total(terms_exact_local_L))
            span_bound[gid] = add(add(span, alpha), total(terms_span))
            exact_regret[gid] = D[gid]
            transport_slack = total(terms_lip)
            check(unpack(prior["recursive_gap_upper"]) == coarse[gid]
                  and ZERO <= D[gid] <= exact_local_L[gid] <= span_bound[gid] <= coarse[gid]
                  and sub(coarse[gid], D[gid]) == add(sub(e, r), total(terms_slack)),
                  "original coarse bound and exact nonnegative slack identity")
            local[gid], local_gain[gid], local_risk[gid] = r, ell, b_risk
            state["nodes"][gid] = {
                "history": list(nodes[gid]["history"]), "support": list(nodes[gid]["support"]),
                "selected": a, "P_q32": list(nodes[gid]["P_q32"]),
                "a": pub(coeff[gid]), "L": pub(lipschitz[gid]),
                "Vstar": pub(vstar[gid]), "Vpolicy": pub(value[gid]), "Vbaseline": pub(base[gid]),
                "actual_scores_q32": list(raw),
                "signed_Q_error": {str(b): pub(errors[b]) for b in legal},
                "delta": pub(delta), "alpha": pub(alpha), "error_span": pub(span),
                "error_midpoint": pub(div(add(max(errors.values()), min(errors.values())), rat(2))),
                "e": pub(e), "r": pub(r), "D": pub(D[gid]), "E": pub(coarse[gid]),
                "range_error_gap_upper": pub(span_bound[gid]),
                "exact_local_L_gap_upper": pub(exact_local_L[gid]),
                "common_offset_slack": pub(common_offset_slack),
                "action_envelope_slack": pub(action_envelope_slack),
                "local_envelope_slack": pub(sub(e, r)),
                "local_Lipschitz_slack": pub(transport_slack),
                "total_saved_bound_slack": pub(sub(coarse[gid], D[gid])),
                "ell": pub(ell), "G": pub(G[gid]),
                "b_risk": [pub(x) for x in b_risk],
                "risk_difference": [pub(x) for x in DR[gid]],
                "selected_edges": [{"child": c, "p": pub(p),
                    "kappa_regret": pub(kr), "kappa_gain": pub(kg)}
                    for c, p, kr, kg in selected_edges[gid]],
                "all_statewise_identities": True}
            w["completed_node_prefix"].append(gid)
        state["phases"]["statewise_exact_decomposition"] = "completed"
        w["phase"] = "positive_forward_transport"
        weights = {name: {g: ZERO for g in gids}
                   for name in ("regret", "gain", "probability", "coarse")}
        for g, n in roots:
            for name in weights:
                weights[name][g] = add(weights[name][g], rat(n, 64))
        for gid in sorted(gids, key=lambda g: (len(nodes[g]["history"]), int(g))):
            clock()
            for child, p, kr, kg in selected_edges[gid]:
                factors = {"regret": mul(p, kr), "gain": mul(p, kg),
                           "probability": p, "coarse": mul(p, lipschitz[gid])}
                for name, factor in factors.items():
                    charge("transport_updates")
                    weights[name][child] = add(weights[name][child],
                                               mul(weights[name][gid], factor))
            for name in weights:
                check(weights[name][gid] >= ZERO, "nonnegative accumulated incoming mass")
        def root_mean(table):
            return total([mul(rat(n, 64), table[g]) for g, n in roots])
        Droot, Groot, Eroot = root_mean(D), root_mean(G), root_mean(coarse)
        riskroot = [root_mean({g: DR[g][j] for g in gids}) for j in (0, 1)]
        transported_D = total([mul(weights["regret"][g], local[g]) for g in gids])
        transported_G = total([mul(weights["gain"][g], local_gain[g]) for g in gids])
        transported_risk = [total([mul(weights["probability"][g], local_risk[g][j])
                                   for g in gids]) for j in (0, 1)]
        offset_slack = total([mul(weights["coarse"][g],
                                 unpack(state["nodes"][g]["common_offset_slack"])) for g in gids])
        envelope_slack = total([mul(weights["coarse"][g],
                                   unpack(state["nodes"][g]["action_envelope_slack"])) for g in gids])
        lip_slack = total([mul(weights["coarse"][g],
                              unpack(state["nodes"][g]["local_Lipschitz_slack"])) for g in gids])
        check(Droot == transported_D and Groot == transported_G and riskroot == transported_risk,
              "exact three root transport identities")
        check(sub(Eroot, Droot) == add(add(offset_slack, envelope_slack), lip_slack)
              and sub(Eroot, root_mean(span_bound)) == offset_slack
              and sub(root_mean(span_bound), root_mean(exact_local_L)) == envelope_slack
              and sub(root_mean(exact_local_L), Droot) == lip_slack,
              "coarse-minus-exact is three nonnegative contributions")
        oracle_root, candidate_root, baseline_root = root_mean(vstar), root_mean(value), root_mean(base)
        check(oracle_root == unpack(teacher["root"]["value"])
              and candidate_root == unpack(audit["candidate"]["root"]["value"])
              and baseline_root == unpack(audit["baseline"]["root"]["value"])
              and Droot == sub(oracle_root, candidate_root)
              and Groot == sub(candidate_root, baseline_root),
              "same saved root utility values")
        for j in (0, 1):
            check(root_mean({g: risk[g][j] for g in gids}) ==
                      unpack(audit["candidate"]["root"]["risk"][j])
                  and root_mean({g: base_risk[g][j] for g in gids}) ==
                      unpack(audit["baseline"]["root"]["risk"][j]),
                  "separate saved root risk identity")
        comparison = audit["comparison"]
        lower = sub(sub(oracle_root, baseline_root), Eroot)
        check(comparison["root_law_changed"] is False
              and comparison["fit_table_only"] is True
              and comparison["population_or_failure_law_claim"] is False
              and comparison["beats_original_cheap_baseline"] is None
              and comparison["same_mu"] == "uniform original64 fit atoms"
              and unpack(comparison["oracle_minus_policy"]) == Droot
              and unpack(comparison["gap_upper"]) == Eroot
              and unpack(comparison["exact_recursive_gain"]) == Groot
              and [unpack(v) for v in comparison["per_output_risk_delta"]] == riskroot
              and unpack(comparison["baseline_relative_gain_lower"]) == lower
              and comparison["positive_lower_bound"] is (lower > ZERO)
              and comparison["arithmetic_quality_passed"] is (
                  Groot > ZERO and all(x <= ZERO for x in riskroot)),
              "exact original comparison fields, not a new adoption gate")
        for g in sorted(gids, key=int):
            state["transports"][g] = {
                "weights": {name: pub(weights[name][g]) for name in weights},
                "oracle_regret_contribution": pub(mul(weights["regret"][g], local[g])),
                "baseline_gain_contribution": pub(mul(weights["gain"][g], local_gain[g])),
                "risk_contributions": [pub(mul(weights["probability"][g], x)) for x in local_risk[g]],
                "common_offset_slack_contribution": pub(mul(weights["coarse"][g],
                    unpack(state["nodes"][g]["common_offset_slack"]))),
                "action_envelope_slack_contribution": pub(mul(weights["coarse"][g],
                    unpack(state["nodes"][g]["action_envelope_slack"]))),
                "Lipschitz_slack_contribution": pub(mul(weights["coarse"][g],
                    unpack(state["nodes"][g]["local_Lipschitz_slack"])))}
        state["root"] = {
            "oracle_minus_policy": pub(Droot), "exact_regret_transport": pub(transported_D),
            "original_coarse_gap_upper": pub(Eroot),
            "range_error_gap_upper": pub(root_mean(span_bound)),
            "exact_local_L_gap_upper": pub(root_mean(exact_local_L)),
            "common_offset_slack": pub(offset_slack),
            "action_envelope_slack": pub(envelope_slack), "Lipschitz_slack": pub(lip_slack),
            "exact_recursive_gain": pub(Groot), "exact_gain_transport": pub(transported_G),
            "per_output_risk_delta": [pub(v) for v in riskroot],
            "probability_risk_transport": [pub(v) for v in transported_risk],
            "original_baseline_relative_gain_lower": pub(lower),
            "original_comparison": dict(comparison), "all_root_identities": True,
            "weights_are_probabilities": {"regret": False, "gain": False, "coarse": False,
                                        "probability": "node reach probabilities; summed over depths need not be one"}}
        state["phases"]["positive_forward_transport"] = "completed"
        w["phase"] = "finite_representation_diagnostics"
        classes, collision_groups, positive_value_spread = [], 0, 0
        maximum_alias_lower = ZERO
        for feature_key, bucket in groups_by_feature.items():
            clock()
            charge("representation_classes")
            members = sorted(bucket["groups"], key=int)
            shared_mask = list(feature_key[1])
            legal = [a for a, yes in enumerate(shared_mask) if yes]
            check(all(list(q[g]) == legal for g in members), "shared physical menu")
            check(all(estimates[g] == estimates[members[0]]
                      and actions[g] == actions[members[0]] for g in members),
                  "identical complete800 inputs cannot select hidden-group actions")
            ranges, unavoidable = {}, ZERO
            for a in legal:
                charge("representation_action_slots")
                low_q, high_q = min(q[g][a] for g in members), max(q[g][a] for g in members)
                spread = sub(high_q, low_q)
                half = div(spread, rat(2))
                unavoidable = max(unavoidable, half)
                ranges[str(a)] = {"min": pub(low_q), "max": pub(high_q), "spread": pub(spread)}
            # This is a local representability diagnostic. It is not a new policy
            # and its minimax value is not claimed to be a global regret lower bound.
            local_minimax = min(max(sub(vstar[g], q[g][a]) for g in members) for a in legal)
            actual_max_regret = max(local[g] for g in members)
            actual_error = max(unpack(state["nodes"][g]["delta"]) for g in members)
            check(actual_error >= unavoidable and actual_max_regret >= local_minimax,
                  "finite same-input scalar and action impossibility bounds")
            if len(members) > 1:
                collision_groups += 1
            if unavoidable > ZERO:
                positive_value_spread += 1
            maximum_alias_lower = max(maximum_alias_lower, unavoidable)
            classes.append({
                "class": len(classes), "representative_design_row": bucket["representative_row"],
                "rows": bucket["rows"], "original_groups": members,
                "histories": [list(nodes[g]["history"]) for g in members],
                "legal_mask": shared_mask, "q_star_ranges": ranges,
                "uniform_Q_approximation_error_lower": pub(unavoidable),
                "actual_max_Q_error": pub(actual_error),
                "local_common_action_minimax_regret": pub(local_minimax),
                "actual_max_local_regret": pub(actual_max_regret),
                "global_regret_lower_claim": False})
        check(sum(row["rows"] for row in classes) == 320
              and len(classes) == w["representation_classes"], "complete finite representation partition")
        state["representation"] = {
            "same_input_definition": "all800 saved Q24 words plus exact four-entry legal mask",
            "classes": classes, "classes_containing_distinct_observed_groups": collision_groups,
            "classes_with_nonzero_Qstar_spread": positive_value_spread,
            "maximum_finite_alias_Q_error_lower": pub(maximum_alias_lower),
            "no_state_or_LR_RL_merge_performed": True,
            "absence_of_alias_is_not_general_sufficiency": True,
            "linear_capacity_optimization_encoder_quantization_not_separately_identified": True,
            "no_new_fit_or_action_table": True}
        state["phases"]["finite_representation_diagnostics"] = "completed"
        state["work_scope"] = {
            "new_exact_rational_post_analysis": True,
            "saved_one_step_checks_not_recursive_teacher_or_rollout": True,
            "signed_gain_and_two_risks_use_distinct_transports": True,
            "original_nominal_paid_fees_preserved_in_saved_values": True,
            "new_physical_paid_Emit_calls": 0,
            "Fraction_internal_gcd_calls": None,
            "Fraction_internal_integer_instruction_count": None,
            "recorded_counts": "explicit wrapper arithmetic, rational parses, input words, nodes, edges and guards",
            "max_pre_reduction_bits_is_conservative_operand_bound": True,
            "actual_physical_energy_or_price": None}
        clock()
        w["phase"] = "complete"
        state["complete"] = True
    except BaseException as exc:
        state["complete"] = False
        if state["first_error"] is None:
            state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000],
                                    "phase": w["phase"]}
    return state
