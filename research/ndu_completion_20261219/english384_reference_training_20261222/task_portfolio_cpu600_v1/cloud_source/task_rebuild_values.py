"""Same original late-reveal semantics on rebuilt task outputs, using one caller meter.
Source only. No fitting, model acquisition, I/O or new exponential implementation.
Unconstrained upper plus an independently evaluated shared-key policy is explicit.
"""
from fractions import Fraction
import common_clock_reference as phase
from common_clock_graph import PhaseGraph, PROFILE, need, pair, public_interval
from english_pair_math import legal, canonical


def frac(raw):
    need(type(raw) is list and len(raw) == 2 and all(
         type(v) is str and 0 < len(v) <= 2500 for v in raw), "bounded public rational")
    v = Fraction(int(raw[0]), int(raw[1]))
    need(pair(v) == raw and v.denominator.bit_length() <= 8192, "canonical rational")
    return v


def unpack_interval(raw):
    need(type(raw) is list and len(raw) == 2, "interval endpoints")
    lo, hi = map(frac, raw)
    need(-4 <= lo <= hi <= 0, "invariant value box")
    return lo, hi


def mix_fraction(values):
    total = sum(n for n, _ in values)
    need(0 < total <= 64 and all(type(n) is int and n > 0 for n, _ in values),
         "positive same-law multiplicities")
    return sum(n * v for n, v in values) / total


def summarize(value, risk, terminal):
    return {"value": public_interval(value),
            "risk": None if risk is None else [pair(v) for v in risk],
            "mean_terminal_utility": None if terminal is None else pair(terminal)}


def evaluate_task_graph(graph, record, work, policy=None):
    """Only the in-memory PhaseGraph instance just built from admitted inputs."""
    need(type(graph) is PhaseGraph and graph.record["complete"] is True,
         "constructor-owned complete graph")
    need(type(record) is dict and not record, "fresh DP record")
    need(type(work) is dict and set(work) == set(phase.CAPS) |
         {"max_bits", "complete", "first_error"} and work["first_error"] is None,
         "one original caller-owned bounded clock meter")
    start_work = dict(work)
    prefix_work = work
    record.update(schema="hepta.english384.shared-task-common-clock-dp.v1", profile=PROFILE,
        complete=False, first_error=None, nodes={}, postprefix={}, episode={},
        prefix_nodes={}, shared_meter=True, kernel_work_start=start_work,
        mode="scalar_utility_oracle" if policy is None else "one_fixed_saved_policy",
        constrained_risk_optimum=False, actual_service_calls=0)
    nodes, memo = graph.nodes, {}
    if policy is not None:
        choices = {gid for gid, row in nodes.items() if row["kind"] == "choice"}
        need(type(policy) is dict and set(policy) == choices, "complete fixed policy")
        need(all(type(policy[g]) is int and 0 <= policy[g] < 4
                 and nodes[g]["legal"][policy[g]] for g in choices), "legal choices")

    def solve(gid):
        if gid in memo:
            return memo[gid]
        graph.tick()
        row = nodes[gid]
        if row["kind"] == "terminal":
            value, risk = unpack_interval(row["value"]), tuple(map(frac, row["risk"]))
            terminal, q = frac(row["mean_terminal_utility"]), None
        elif row["kind"] == "choice":
            if policy is None:
                child = {a: solve(c) for a, c in row["actions"].items()}
                q = [child[str(a)][0] if str(a) in child else None for a in range(4)]
                value = phase.maximum_enclosure(work, [v for v in q if v is not None])
                risk, terminal = None, None
            else:
                value, risk, terminal = solve(row["actions"][str(policy[gid])])
                q = None
        else:
            child = [(count, solve(c)) for c, count in row["edges"]]
            need(sum(n for n, _ in child) == len(row["support"]), "same conditional support")
            value = phase.late_backup(work, tuple(row["held_p"]), row["duration"],
                                     [(n, x[0]) for n, x in child])
            risk = (None if any(x[1] is None for _, x in child) else
                tuple(mix_fraction([(n, x[1][j]) for n, x in child]) for j in (0, 1)))
            terminal = (None if any(x[2] is None for _, x in child) else
                mix_fraction([(n, x[2]) for n, x in child]))
            q = None
        memo[gid] = value, risk, terminal
        report = summarize(value, risk, terminal)
        if q is not None:
            report["q_interval"] = [None if v is None else public_interval(v) for v in q]
        if policy is not None and row["kind"] == "choice":
            report["selected"] = policy[gid]
        record["nodes"][gid] = report
        return memo[gid]

    def root_average(roots):
        values = [(n, solve(g)) for g, n in roots]
        need(sum(n for n, _ in values) == 64, "uniform original64 root masses")
        value = phase.conditional_mean(work, [(n, x[0]) for n, x in values])
        risk = (None if any(x[1] is None for _, x in values) else
            tuple(mix_fraction([(n, x[1][j]) for n, x in values]) for j in (0, 1)))
        terminal = (None if any(x[2] is None for _, x in values) else
            mix_fraction([(n, x[2]) for n, x in values]))
        return value, risk, terminal

    def prefix(program, roots):
        post = []
        for gid, count in roots:
            events = nodes[gid]["events"]
            need(len(events) == 3, "I0 followed by L then R prefix marks")
            post.append((tuple(events), count, solve(gid), gid))
        right_groups = {}
        for events, count, result, gid in post:
            right_groups.setdefault(events[:2], []).append((count, result, gid))
        stage1 = []
        saved = {"prefix_R": [], "prefix_L": [], "duration_units": 2,
                 "postprefix_deadline": 9, "episode_deadline": 11,
                 "P0_held": [0, 0], "no_controller_during_common_prefix": True,
                 "nominal_prefix_encoder_attempts": 2,
                 "prefix_fees_already_in_terminal_G_not_charged_twice": True}
        for key, children in right_groups.items():
            value = phase.late_backup(prefix_work, (0, 0), 1,
                                      [(n, x[0]) for n, x, _ in children])
            risk = (None if any(x[1] is None for _, x, _ in children) else
                tuple(mix_fraction([(n, x[1][j]) for n, x, _ in children]) for j in (0, 1)))
            terminal = (None if any(x[2] is None for _, x, _ in children) else
                mix_fraction([(n, x[2]) for n, x, _ in children]))
            total, result = sum(n for n, _, _ in children), (value, risk, terminal)
            saved["prefix_R"].append({"visible": list(key), "mass": total,
                "children": [[g, n] for n, _, g in children], "result": summarize(*result),
                "start_T": 1, "end_T": 2,
                "ledger_before": {"used": [1, 0, 0, 0, 0], "held": [0] * 5,
                                  "remaining": [3, 2, 24, 12, 2]},
                "ledger_pending": {"used": [1, 0, 0, 0, 0], "held": [1, 0, 0, 0, 0],
                                   "remaining": [2, 2, 24, 12, 2]},
                "ledger_after": {"used": [2, 0, 0, 0, 0], "held": [0] * 5,
                                 "remaining": [2, 2, 24, 12, 2]}})
            stage1.append((key, total, result))
        left_groups = {}
        for key, n, result in stage1:
            left_groups.setdefault(key[:1], []).append((n, result))
        roots0 = []
        for key, children in left_groups.items():
            value = phase.late_backup(prefix_work, (0, 0), 1,
                                      [(n, x[0]) for n, x in children])
            risk = (None if any(x[1] is None for _, x in children) else
                tuple(mix_fraction([(n, x[1][j]) for n, x in children]) for j in (0, 1)))
            terminal = (None if any(x[2] is None for _, x in children) else
                mix_fraction([(n, x[2]) for n, x in children]))
            result, total = (value, risk, terminal), sum(n for n, _ in children)
            saved["prefix_L"].append({"visible": list(key), "mass": total,
                "result": summarize(*result), "start_T": 0, "end_T": 1,
                "ledger_before": {"used": [0] * 5, "held": [0] * 5,
                                  "remaining": list(phase.LIMIT)},
                "ledger_pending": {"used": [0] * 5, "held": [1, 0, 0, 0, 0],
                                   "remaining": [3, 2, 24, 12, 2]},
                "ledger_after": {"used": [1, 0, 0, 0, 0], "held": [0] * 5,
                                 "remaining": [3, 2, 24, 12, 2]}})
            roots0.append((total, result))
        value = phase.conditional_mean(prefix_work, [(n, x[0]) for n, x in roots0])
        risk = (None if any(x[1] is None for _, x in roots0) else
            tuple(mix_fraction([(n, x[1][j]) for n, x in roots0]) for j in (0, 1)))
        terminal = (None if any(x[2] is None for _, x in roots0) else
            mix_fraction([(n, x[2]) for n, x in roots0]))
        record["prefix_nodes"][program] = saved
        return value, risk, terminal

    try:
        programs = graph.record["roots"] if policy is None else {
            "queried": graph.record["roots"]["queried"]}
        for program, roots in programs.items():
            record["postprefix"][program] = summarize(*root_average(roots))
            record["episode"][program] = summarize(*prefix(program, roots))
        record["kernel_work_end"] = dict(work)
        record["kernel_work_delta"] = {key: work[key] - start_work[key] for key in phase.CAPS}
        record["complete"] = True
        return record
    except BaseException as exc:
        record["kernel_work_end"] = dict(work)
        record["kernel_work_delta"] = {key: work[key] - start_work[key] for key in phase.CAPS}
        record["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise



def greedy_shared_policy(graph, teacher, tick, out):
    """One deterministic max-lower table; no parameter fitting or hidden-key split."""
    need(type(graph) is PhaseGraph and teacher["complete"] is True
         and teacher["mode"] == "scalar_utility_oracle", "same rebuilt graph and complete scalar DP")
    need(type(out) is dict and not out, "fresh policy extraction prefix")
    out.update(schema="hepta.FIT64.shared-task-greedy-public-table.v1",
               complete=False, first_error=None, rows=[], by_gid={},
               unique_public_keys=0, parameterized_actor_claimed=False)
    seen = {}
    try:
        for gid, node in graph.nodes.items():
            if node["kind"] != "choice":
                continue
            tick()
            need(node["state"]["paid_mask"] == node["state"]["completed_mask"] == 0,
                 "no task return precedes this query")
            x, legal_mask = node["query_input_q24"], node["legal"]
            public_key = canonical([x, legal_mask]).decode("ascii")
            need(public_key not in seen, "every graph choice has a distinct complete public800+mask key")
            values = teacher["nodes"][gid]["q_interval"]
            need(len(values) == 4 and [v is not None for v in values] == legal_mask,
                 "same complete legal menu")
            available = [(unpack_interval(values[a])[0], -a, a)
                         for a in range(4) if legal_mask[a]]
            selected = max(available)[2]
            seen[public_key] = selected
            out["by_gid"][gid] = selected
            out["rows"].append({"canonical_public_key": public_key,
                                "selected_slot": selected, "audit_new_gid": gid})
        need(len(seen) == len(out["by_gid"]) == 240, "same complete240 public table class")
        out["unique_public_keys"] = len(seen)
        out["complete"] = True
        return out["by_gid"]
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise


def fixed_and_constrained_comparison(graph, teacher, witness, old_teacher,
                                     per_level_errors, old_per_level_errors, work, tick, out):
    """Old/new same fixed programs, then rigorous upper/lower bounds for table classes."""
    need(type(out) is dict and not out, "fresh value comparison prefix")
    out.update(schema="hepta.FIT64.shared-task-value-comparison.v1", complete=False,
        first_error=None, fixed_programs={}, constrained_program_unions={},
        original_parameterized_actor_optimality_claimed=False,
        new_parameterized_actor_supplied=False)
    try:
        need(teacher["complete"] and witness["complete"]
             and old_teacher["complete"] is True, "three complete value records")
        need(old_teacher["schema"] == "hepta.english384.common-clock-dp.v1"
             and old_teacher["profile"] == PROFILE
             and old_teacher["mode"] == "scalar_utility_oracle", "accepted old saved value object")
        programs = [name for name in graph.record["roots"] if name != "queried"]
        need(len(programs) == 10, "same original ten precommitted programs")
        for history in phase.HISTORIES:
            for ending in ("emit", "abstain"):
                name = "fixed_" + ("".join("LR"[s] for s in history) or "empty") + "_" + ending
                tick()
                new = teacher["episode"][name]
                old = old_teacher["episode"][name]
                risk = tuple(frac(x) for x in new["risk"])
                expected_risk = (tuple(Fraction(per_level_errors[s][int(s in history)], 64)
                                       for s in (0, 1)) if ending == "emit"
                                 else (Fraction(1), Fraction(1)))
                cost = Fraction(2 + len(history), 32) + (Fraction(2, 1024) if ending == "emit" else 0)
                need(risk == expected_risk
                     and frac(new["mean_terminal_utility"]) == -sum(risk) - cost,
                     "independent original-head population errors and unmodified fees")
                nlo, nhi = unpack_interval(new["value"])
                olo, ohi = unpack_interval(old["value"])
                oldrisk = tuple(frac(x) for x in old["risk"])
                old_expected = (tuple(Fraction(old_per_level_errors[s][int(s in history)], 64)
                                       for s in (0, 1)) if ending == "emit"
                                else (Fraction(1), Fraction(1)))
                need(oldrisk == old_expected
                     and frac(old["mean_terminal_utility"]) == -sum(oldrisk) - cost,
                     "old saved value uses the same original task scores, law and fees")
                out["fixed_programs"][name] = {
                    "new": new, "old": old, "same_nominal_cost": pair(cost),
                    "enclosed_NDU_gain": public_interval((nlo - ohi, nhi - olo)),
                    "risk_delta": [pair(risk[s] - oldrisk[s]) for s in (0, 1)],
                    "old_science_reexecuted": False}
        need(tuple(map(frac, teacher["episode"]["fixed_LR_emit"]["risk"])) == (0, 0),
             "complete full-LR finite risk zero")
        need(frac(teacher["episode"]["fixed_LR_emit"]["mean_terminal_utility"]) == Fraction(-65, 512),
             "full-LR unchanged terminal cost520/4096")
        # Six independent scalar calls check the entire fixed LR clock, not just T2.
        direct = (Fraction(-65, 512), Fraction(-65, 512))
        phases = [graph.p_table[(0, 1)], graph.p_table[(0, 1)],
                  graph.p_table[(0,)], graph.p_table[()], (0, 0), (0, 0)]
        first = work["flow_calls"]
        for held_p in phases:
            tick()
            direct = phase.flow(work, held_p, 1, direct)
        need(work["flow_calls"] - first == 6
             and direct == unpack_interval(teacher["episode"]["fixed_LR_emit"]["value"]),
             "independent headR/headL/refineR/refineL/prefixR/prefixL value")
        out["full_LR_independent_path"] = {
            "flow_calls": 6, "value": public_interval(direct),
            "postprefix_units": 4, "prefix_units": 2, "fee": ["65", "512"]}

        oracle = teacher["episode"]["queried"]
        actual = witness["episode"]["queried"]
        lo, hi = unpack_interval(oracle["value"])
        plo, phi = unpack_interval(actual["value"])
        risk = tuple(frac(x) for x in actual["risk"])
        need(plo == lo and phi <= hi and hi-lo < Fraction(132, 1 << 96),
             "attained max-lower value and rigorous Q96 global optimality enclosure")
        out["queried"] = {
            "scalar_upper": pair(hi), "feasible_policy_value": actual["value"],
            "error_mass": [pair(64*r) for r in risk],
            "interval_optimality_gap": pair(hi - plo),
            "zero_risk_witness": risk == (0, 0),
            "shared_public_key_class_verified": True,
            "native_parameter_representability_claimed": False}
        # Reporting both constraints does not run another oracle or alter parameters.
        for budget in ((10, 11), (0, 0)):
            cap = tuple(Fraction(x, 64) for x in budget)
            feasible = []
            upper = [hi]
            for name in programs:
                row = teacher["episode"][name]
                rr = tuple(frac(x) for x in row["risk"])
                if all(rr[s] <= cap[s] for s in (0, 1)):
                    value = unpack_interval(row["value"])
                    feasible.append((value[0], name, value))
                    upper.append(value[1])
            if all(risk[s] <= cap[s] for s in (0, 1)):
                feasible.append((plo, "queried_fixed_greedy_table", (plo, phi)))
            need(feasible, "original independent fixed-LR is an available zero-risk lower witness")
            lower, winner, value = max(feasible, key=lambda x: x[0])
            bound = max(upper)
            need(lower <= bound, "valid deterministic program-union enclosure")
            out["constrained_program_unions"][str(budget)] = {
                "budget_mass": list(budget), "root_denominator": 64,
                "lower": pair(lower), "upper": pair(bound), "gap": pair(bound-lower),
                "lower_witness_program": winner, "lower_witness_value": public_interval(value),
                "query_table_constraint_verified": all(risk[s] <= cap[s] for s in (0, 1)),
                "scope": "precommitted10 programs OR queried deterministic shared800 table; no free I0 gate or random mixture"}
        out["complete"] = True
        return out
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise
