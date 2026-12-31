"""Fixed rational checks. Import is not qualification; run only after source review."""
from fractions import Fraction as F
from dataclasses import replace
from lattice_first_passage import (
    Config, State, advance, normalize_boundary, one_tick, law_record,
    mass_by_first_hit, payoff_law,
)
from reflection_renewal import first_hit_probability, renewal_law


def run_menu(spec, work):
    rows, checks = work["rows"], work["checks"]

    def begin(case_id, kind):
        work["cases_started"] += 1
        work["current_case"] = case_id
        row = {"id": case_id, "kind": kind, "completed": False}
        rows.append(row)
        return row

    def check(label, condition):
        checks.append({"case": work["current_case"], "label": label,
                       "passed": bool(condition)})
        work["checks_completed"] += 1
        if not condition:
            work["checks_failed"] += 1

    def end(row):
        row["completed"] = True
        work["cases_completed"] += 1
        work["current_case"] = None

    for case in spec["first_hit_cases"]:
        row = begin(case["id"], "first_hit_ballot")
        x, steps = case["x"], case["steps"]
        cfg = Config(2, 0)
        state = State(x, 0, 0, steps + 1)
        work["lattice_pairs_started"] += 1
        law, independent = advance(state, cfg, steps), renewal_law(state, cfg, steps)
        work["lattice_pairs_completed"] += 1
        row.update({"initial": state.record(), "steps": steps,
                    "law": law_record(law), "independent_law": law_record(independent)})
        expected_hit = {k: first_hit_probability(x, k) for k in range(1, steps + 1)
                        if first_hit_probability(x, k) > 0}
        row["ballot_first_hits"] = {str(k): str(v) for k, v in expected_hit.items()}
        check("positive_normalized_law", all(p > 0 for p in law.values())
              and sum(law.values(), F(0)) == 1)
        check("whole_state_equals_reflection_renewal", law == independent)
        check("first_hit_time_distribution", mass_by_first_hit(law) == expected_hit)
        check("quota_and_terminal_semantics",
              all(s.resets_used == s.resets_left == 0
                  and s.elapsed + s.ticks_left == steps + 1
                  and ((s.mode == "guard" and s.position == 0
                        and s.elapsed == s.first_hit_tick)
                       or (s.mode == "active" and s.position > 0
                           and s.elapsed == steps)) for s in law))
        end(row)

    for case in spec["reset_cases"]:
        row = begin(case["id"], "reset_refractory_renewal")
        cfg = Config(case["reset"], case["hold"])
        state = State(case["x"], case["age"], case["quota"], case["steps"])
        work["lattice_pairs_started"] += 1
        law, independent = advance(state, cfg, case["steps"]), renewal_law(state, cfg, case["steps"])
        work["lattice_pairs_completed"] += 1
        row.update({"initial": state.record(), "config": {
            "reset_position": cfg.reset_position, "hold_ticks": cfg.hold_ticks},
            "law": law_record(law), "independent_law": law_record(independent)})
        check("positive_normalized_law", all(p > 0 for p in law.values())
              and sum(law.values(), F(0)) == 1)
        check("whole_state_equals_reflection_renewal", law == independent)
        check("reset_budget_ledger",
              all(s.resets_left + s.resets_used == case["quota"]
                  and 0 <= s.resets_used <= case["quota"] for s in law))
        check("time_age_and_terminal_ledger",
              all(s.elapsed + s.ticks_left == case["steps"]
                  and 0 <= s.age <= case["age"] + s.elapsed
                  and ((s.mode == "horizon" and s.ticks_left == 0)
                       or (s.mode == "guard" and s.resets_left == 0
                           and s.position == 0 and s.first_hit_tick >= 0))
                  for s in law))
        end(row)

    boundary = [
        ("B01_horizon_priority", Config(), State(0, 3, 2, 0),
         State(0, 3, 2, 0, mode="horizon"), False),
        ("B02_instant_reset", Config(), State(0, 7, 1, 3),
         State(2, 0, 0, 3, resets_used=1, first_hit_tick=0), False),
        ("B03_zero_quota_guard", Config(), State(0, 4, 0, 3),
         State(0, 4, 0, 3, mode="guard", first_hit_tick=0), False),
        ("B04_refractory_tick", Config(2, 2), State(2, 0, 2, 3),
         State(2, 1, 2, 2, elapsed=1), True),
    ]
    if [item[0] for item in boundary] != spec["boundary_cases"]:
        raise ValueError("boundary_menu_identity")
    for case_id, cfg, state, expected, physical_tick in boundary:
        row = begin(case_id, "boundary_contract")
        law = one_tick(state, cfg) if physical_tick else {normalize_boundary(state, cfg): F(1)}
        row.update({"initial": state.record(), "law": law_record(law),
                    "expected": expected.record(), "physical_tick": physical_tick})
        check("exact_boundary_state", law == {expected: F(1)})
        check("time_and_quota_accounting",
              all(s.elapsed == state.elapsed + int(physical_tick)
                  and s.elapsed + s.ticks_left == state.elapsed + state.ticks_left
                  and s.resets_left + s.resets_used == state.resets_left + state.resets_used
                  for s in law))
        check("boundary_mass", sum(law.values(), F(0)) == 1 and len(law) == 1)
        end(row)

    if spec["risk_join_cases"] != ["J01_same_position_different_state", "J02_instant_clock_and_fee"]:
        raise ValueError("risk_menu_identity")
    row = begin("J01_same_position_different_state", "exact_risk_kkt_witness")
    law = one_tick(State(1, 0, 1, 2), Config(2, 0))
    payoffs = payoff_law(law, lambda s: F(3, 8) if s.resets_used else F(0))
    p, q, y = (F(1, 2), F(1, 2)), (F(17, 40), F(23, 40)), (F(3, 8), F(0))
    beta, delta, kappa, t = F(1), F(1, 16), F(4, 5), F(23, 16)
    chi = sum(((qi - pi) ** 2 / pi for pi, qi in zip(p, q)), F(0))
    penalty = delta * (beta - kappa)
    value = sum((qi * yi for qi, yi in zip(q, y)), F(0)) + penalty
    row.update({"law": law_record(law), "payoff_law": {str(k): str(v) for k, v in payoffs.items()},
                "p": list(map(str, p)), "q": list(map(str, q)), "Y": list(map(str, y)),
                "beta": str(beta), "delta": str(delta), "kappa": str(kappa),
                "t": str(t), "chi": str(chi), "penalty": str(penalty), "value": str(value)})
    check("full_state_payoff_distribution",
          payoffs == {F(3, 8): F(1, 2), F(0): F(1, 2)}
          and len(law) == 2 and {s.position for s in law} == {2}
          and {s.age for s in law} == {0, 1} and {s.resets_left for s in law} == {0, 1})
    check("feasible_probability_witness", sum(q) == 1 and min(q) > 0 and chi == F(9, 400))
    check("exact_penalty_radical_identity", kappa > 0 and kappa ** 2 + chi / delta == beta ** 2)
    check("active_kkt_stationarity", all(t > yi and qi == pi * kappa * (t - yi)
                                        for pi, qi, yi in zip(p, q, y)))
    check("exact_ndu_value", penalty == F(1, 80) and value == F(11, 64))
    end(row)

    row = begin("J02_instant_clock_and_fee", "zero_time_boundary")
    initial = State(0, 7, 1, 2)
    after = normalize_boundary(initial, Config(2, 0))
    direct, fee = F(3, 8), F(1, 8)
    wrong_clock = direct / F(17, 16)
    row.update({"initial": initial.record(), "after": after.record(),
                "direct": str(direct), "fee": str(fee), "net": str(direct - fee),
                "forbidden_extra_h": str(wrong_clock)})
    check("instant_complete_state", after == State(2, 0, 0, 2, resets_used=1, first_hit_tick=0))
    check("no_physical_tick_charged", after.elapsed == initial.elapsed
          and after.ticks_left == initial.ticks_left)
    check("deterministic_direct_value", direct == F(3, 8))
    check("extra_positive_clock_changes_target", wrong_clock == F(6, 17) and wrong_clock != direct)
    check("event_fee_is_not_free", direct - fee == F(1, 4))
    end(row)

    negatives = [
        ("N01_zero_reset_distance", lambda: Config(0, 0).validate()),
        ("N02_negative_quota", lambda: State(1, 0, -1, 2).validate(Config())),
        ("N03_negative_age", lambda: State(1, -1, 1, 2).validate(Config())),
        ("N04_hold_wrong_position", lambda: State(1, 0, 1, 2).validate(Config(2, 2))),
        ("N05_steps_beyond_budget", lambda: advance(State(1, 0, 1, 2), Config(), 3)),
        ("N06_horizon_above_cap", lambda: State(1, 0, 1, 13).validate(Config())),
    ]
    if [item[0] for item in negatives] != spec["negative_cases"]:
        raise ValueError("negative_menu_identity")
    for case_id, call in negatives:
        row = begin(case_id, "contract_rejection")
        rejected = False
        try:
            call()
        except ValueError as exc:
            rejected = True
            row["rejection"] = str(exc)
        check("declared_contract_rejected", rejected)
        end(row)
    if work["cases_completed"] != spec["planned"]["cases"]:
        raise AssertionError("case_count")
    if work["checks_completed"] != spec["planned"]["predicate_checks"]:
        raise AssertionError("check_count")
    if work["lattice_pairs_completed"] != spec["planned"]["full_law_comparisons"]:
        raise AssertionError("law_count")

