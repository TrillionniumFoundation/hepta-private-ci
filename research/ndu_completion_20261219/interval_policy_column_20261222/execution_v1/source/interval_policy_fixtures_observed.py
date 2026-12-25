"""Bounded semantic cases for the new interval contract; no physical generation."""
import copy
import time
from fractions import Fraction as F
import interval_column_lp as lp
import exact_budget as legacy
from interval_policy_columns import solve_bounds, solve_requests, eta_exact, read_pair, json_value
from policy_column_export import export_for_exact_solver
from policy_column_fixtures import base, request, h
from policy_column_information_fixtures import attach_information
from policy_column_math import ColumnError

def run(progress=None):
    deadline = time.monotonic() + 20
    result, work_reports = [], []
    def notify(kind, row):
        if progress is not None:
            progress(kind, row)
    def work():
        return lp.Work(deadline)
    def direct(columns, budget, eta=F(1)):
        w = work()
        value = solve_bounds(columns, budget, eta, w)
        work_reports.append(dict(w.counts))
        return value
    def exported(requests, budget):
        w = work()
        value = solve_requests(requests, budget, w)
        work_reports.append(dict(w.counts))
        return value
    def positive(name, function):
        notify("start", {"name": name})
        row = dict(name=name, outcome="return", detail=function())
        result.append(row)
        notify("return", row)
    def reject(name, message, function, error_type=ValueError):
        notify("start", {"name": name})
        try:
            function()
        except error_type as exc:
            assert str(exc) == message, (name, str(exc), message)
            row = dict(name=name, outcome="specified_reject", code=message)
            result.append(row)
            notify("return", row)
        else:
            raise AssertionError((name, "missing rejection"))

    def interval_tradeoff():
        r = direct([("A", F(1), F(3), F(1), F(1)),
                    ("B", F(2), F(2), F(3), F(3))], F(2))
        assert r["selected_weights"] == [F(1,2), F(1,2)]
        assert r["true_finite_optimum_bounds"] == (F(1), F(5,2))
        assert r["selected_moment_bounds"] == (F(3,2), F(5,2))
        assert r["selected_physical_cost_bounds"] == (F(2), F(2))
        assert r["CE_suboptimality_upper_without_log"] == F(3,2)
        return r
    positive("upper_moment_selects_budget_mixture_lower_LP_bounds_class", interval_tradeoff)

    def exact_recovery():
        columns = [("A", F(3), F(1)), ("B", F(1), F(3))]
        r = direct([(name, m, m, c, c) for name, m, c in columns], F(2))
        old_work = legacy.Work(deadline)
        old = legacy.solve(columns, F(2), old_work)
        checked = legacy.verify(columns, F(2), old, old_work)
        assert checked["verified"]
        assert r["optimistic"]["optimal"] == old["optimal"]
        assert r["conservative"]["optimal"] == old["optimal"]
        assert r["true_finite_optimum_bounds"] == (F(2), F(2))
        assert r["CE_suboptimality_upper_without_log"] == 0
        return dict(new=r, original_exact_counts=old_work.counts)
    positive("point_intervals_recover_original_128bit_exact_solution", exact_recovery)

    def tiny_difference():
        unit = F(1, 1 << 160)
        r = direct([("A", F(1)+2*unit, F(1)+2*unit, F(1), F(1)),
                    ("B", F(1)+unit, F(1)+unit, F(1), F(1))], F(1))
        assert r["selected_weights"] == [F(0), F(1)]
        assert r["true_finite_optimum_bounds"] == (F(1)+unit, F(1)+unit)
        return r
    positive("one_bit_at_160_preserved_and_changes_selection", tiny_difference)

    def infeasible():
        r = direct([("A", F(1), F(2), F(2), F(3))], F(1))
        assert r["status"] == "infeasible_for_all_enclosed_coefficients"
        assert r["selected_weights"] is None and r["true_finite_optimum_bounds"] is None
        return r
    positive("lower_cost_infeasible_proves_all_enclosed_costs_infeasible", infeasible)

    def unresolved():
        r = direct([("A", F(1), F(2), F(1), F(3))], F(2))
        assert r["status"] == "no_certified_feasible_mixture_actual_feasibility_unresolved"
        assert r["selected_weights"] is None and r["CE_suboptimality_upper_without_log"] is None
        return r
    positive("upper_cost_infeasible_does_not_prove_actual_infeasible", unresolved)

    def uncertain_cost():
        r = direct([("A", F(1), F(3), F(0), F(1)),
                    ("B", F(2), F(2), F(2), F(3))], F(2))
        assert r["selected_weights"] == [F(1,2), F(1,2)]
        assert r["selected_physical_cost_bounds"] == (F(1), F(2))
        assert r["true_finite_optimum_bounds"] == (F(1), F(5,2))
        return r
    positive("cost_interval_conservative_choice_and_optimistic_lower", uncertain_cost)

    def zero_budget():
        r = direct([("A", F(1), F(2), F(0), F(0))], F(0))
        assert r["selected_weights"] == [F(1)]
        assert r["selected_physical_cost_bounds"] == (F(0), F(0))
        return r
    positive("zero_cost_zero_budget_is_valid", zero_budget)

    def exact_eta():
        assert eta_exact("4014000000000000") == F(5)
        assert eta_exact("0000000000000001") == F(1, 1 << 1074)
        return dict(eta5=F(5), minimum_positive_subnormal=F(1, 1 << 1074))
    positive("eta_word_decoded_exactly_including_subnormal", exact_eta)

    def saved_export():
        p, law = base(True)
        original = [copy.deepcopy(n["moment"]) for n in p["nodes"] if n["kind"] == "emit"]
        req = request(p, law)
        r = exported([req], ["7", "1"])
        G = 1 << 160
        assert r["selected_moment_bounds"] == (F(G-1, G), F(G+1, G))
        assert r["selected_physical_cost_bounds"] == (F(27,4), F(27,4))
        assert r["eta"] == F(5) and r["authority"] == "deny_all"
        assert [v["evidence"] for v in r["admitted_columns"][0]["original_leaf_moment_evidence"]] == original
        try:
            export_for_exact_solver([req])
        except ColumnError as exc:
            assert exc.code == "interval_requires_new_solver_contract"
        else:
            raise AssertionError("original adapter was weakened")
        return r
    positive("complete_export_160bit_bounds_retained_old_adapter_still_rejects", saved_export)

    def exact_export():
        p, law = base()
        r = exported([request(p, law)], ["7", "1"])
        assert r["selected_moment_bounds"] == (F(1), F(1))
        assert r["CE_suboptimality_upper_without_log"] == 0
        return r
    positive("complete_exact_export_preserves_point_case", exact_export)

    reject("empty_class", "finite interval class", lambda: direct([], F(1)))
    reject("inverted_moments", "ordered coefficient bounds",
        lambda: direct([("A", F(2), F(1), F(0), F(0))], F(1)))
    reject("nonpositive_moment", "nonnegative coefficient",
        lambda: direct([("A", F(0), F(1), F(0), F(0))], F(1)))
    reject("inverted_costs", "ordered coefficient bounds",
        lambda: direct([("A", F(1), F(1), F(2), F(1))], F(2)))
    reject("float_coefficient", "exact Fraction required",
        lambda: direct([("A", 1.0, F(1), F(0), F(0))], F(1)))
    reject("new_profile_bit_cap", "interval input bit cap",
        lambda: direct([("A", F(1 << 4096), F(1 << 4096), F(0), F(0))], F(1)))
    reject("noncanonical_budget", "canonical integer text", lambda: read_pair(["01","1"]))
    reject("nonfinite_eta", "positive finite eta", lambda: eta_exact("7ff0000000000000"))

    def altered_bytes():
        p, law = base(True)
        req = request(p, law)
        exported([(req[0]+b" ", req[1], req[2], req[3])], ["7","1"])
    reject("altered_original_bytes_fail_source_pin", "source_sha_mismatch", altered_bytes, ColumnError)
    reject("prebuilt_column_cannot_skip_original_export", "frozen request tuple",
           lambda: exported([{"status":"bound_complete_column"}], ["7","1"]))

    def different_epoch():
        p, law = base(True)
        p2, law2 = copy.deepcopy(p), copy.deepcopy(law)
        p2["policy_id"] = "fixture.second"
        p2["scope"]["model_sha"] = law2["scope"]["model_sha"] = h("new-model-epoch")
        attach_information(p2, law2)
        exported([request(p, law), request(p2, law2)], ["7","1"])
    reject("different_model_epoch_not_comparable_columns",
           "incomparable policy columns", different_epoch)

    def duplicate_policy():
        p, law = base(True)
        req = request(p, law)
        exported([req, req], ["7","1"])
    reject("duplicate_policy", "bounded unique policy ID", duplicate_policy)

    assert len(result) == 22 and time.monotonic() < deadline
    return json_value(dict(schema="hepta.interval-column.semantic-cases.v1",
        source_only_fixture_inputs=True, cases=result, case_count=22,
        returns=10, specified_rejections=12, LP_work=work_reports,
        new_neural_models=0, new_decoder_calls=0, new_exp_log_calls=0,
        new_AD_calls=0, old_128bit_exact_adapter_unchanged=True,
        authority="deny_all", complete_framework_qualified=False))

