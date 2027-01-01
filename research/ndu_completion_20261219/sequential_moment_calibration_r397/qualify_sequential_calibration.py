"""One fixed finite qualification; no provider, model, HIA or budget mutations."""
from dataclasses import asdict, is_dataclass, replace
from fractions import Fraction as F
from math import isqrt

import sequential_calibration as candidate


def plain(value):
    if is_dataclass(value):
        return plain(asdict(value))
    if type(value) is dict:
        return {key: plain(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [plain(item) for item in value]
    return value


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def call(report, name, arguments, refusal=None):
    row = dict(name=name, arguments=plain(arguments), journal={}, returned_value=None,
               returned_value_recorded=False, expected_refusal=refusal, error=None)
    report["calls"].append(row)
    report["calls_entered"] += 1
    try:
        value = getattr(candidate, name)(*arguments, row["journal"])
        row["returned_value"] = plain(value)
        row["returned_value_recorded"] = True
        report["calls_returned"] += 1
    except ValueError as error:
        row["error"] = dict(type=type(error).__name__, message=str(error))
        if refusal is None or str(error) != refusal:
            raise
        require(row["journal"].get("status") == "REFUSED", "refusal journal terminal")
        report["expected_refusals"] += 1
        return None
    require(refusal is None, "expected refusal instead returned")
    require(row["journal"]["status"] == "COMPLETE", "candidate completion")
    return value


def check_radius(arguments, answer, journal):
    alpha, epoch, keys, coordinates, count, precision = arguments
    allocation, q, radius = answer
    require(allocation == alpha / (epoch * (epoch + 1) * keys * coordinates * count * (count + 1)),
            "full union allocation")
    require(F(1, 1 << (q - 1)) <= allocation < F(1, 1 << (q - 2)), "minimal integer q")
    root = journal["ceil_sqrt"]
    numerator, denominator = q * (1 << (2 * precision)), 2 * count
    require(root * root * denominator >= numerator, "outward square bound")
    require(root > 0 and (root - 1) ** 2 * denominator < numerator, "minimal outward square")
    require(radius == min(F(1), F(root, 1 << precision)), "radius scale and support clamp")


def feature(state, discount, fee, dimension=2):
    return tuple(value if j == state else F(0)
                 for value in (discount, discount * discount, discount * fee)
                 for j in range(dimension)) + (fee, fee * fee)


def point_group(count, state, discount, fee, dimension=2):
    values = feature(state, discount, fee, dimension)
    return candidate.ReceiptGroup(count, state, discount, fee, values, values, True)


def direct_moments(groups, dimension):
    total = sum(group.count for group in groups)
    return tuple(sum((F(group.count, total) * feature(group.next_state,
                     group.discount_anchor, group.fee_anchor, dimension)[j] for group in groups), F(0))
                 for j in range(3 * dimension + 2))


def flattened(moment):
    return (*moment.m, *moment.a, *moment.b, moment.c0, moment.d0)


def direct_payoffs(groups, values):
    total = sum(group.count for group in groups)
    law = [(F(group.count, total), group.discount_anchor * values[group.next_state] - group.fee_anchor)
           for group in groups]
    mean = sum((p * y for p, y in law), F(0))
    variance = sum((p * (y - mean) ** 2 for p, y in law), F(0))
    return mean, variance


def risk_interval(mean, variance, beta=F(1, 4), delta=F(1, 8)):
    x = 1 + variance / delta
    scale = 1 << 24
    numerator = x.numerator * scale * scale
    root = isqrt(numerator // x.denominator)
    upper = root if root * root * x.denominator == numerator else root + 1
    return (mean - beta * delta * (F(upper, scale) - 1),
            mean - beta * delta * (F(root, scale) - 1))


def qualify(report):
    require(type(report) is dict and not report, "fresh report")
    report.update(schema="hepta.sequential-moment.fixed-qualification.v1", status="RUNNING",
                  calls=[], calls_entered=0, calls_returned=0, expected_refusals=0,
                  current_case=None, first_error=None, h_calls=0, model_calls=0,
                  provider_calls=0, old_fixed8_panel_calls=0, hia_calls=0)
    try:
        report["current_case"] = "outward_radius_edges"
        settings = ((F(1, 20), 1, 4, 8, 1, 8), (F(1, 20), 1, 4, 8, 64, 8),
                    (F(1, 20), 1, 1, 1, 64, 16), (F(1, 100), 3, 7, 26, 1000, 12),
                    (F(1, 1024), 17, 19, 11, 1_000_000, 32), (F(1, 3), 1, 1, 1, 16, 0))
        for arguments in settings:
            answer = call(report, "outward_radius", arguments)
            check_radius(arguments, answer, report["calls"][-1]["journal"])

        report["current_case"] = "fair_bernoulli_anytime_exact_paths"
        horizon, alpha = 128, F(1, 10)
        alive, absorbed, path_rows = {0: 1}, 0, []
        report["finite_paths"] = dict(horizon=horizon, law="iid_Bernoulli_1/2", rows=path_rows,
                                      completed_prefix=0, inference_scope="THIS_FINITE_LAW_ONLY")
        for count in range(1, horizon + 1):
            arguments = (alpha, 1, 1, 1, count, 16)
            path_row = dict(n=count, radius=None, status="RADIUS_PENDING", first_crossing_paths=0,
                            ever_crossed_paths=2 * absorbed, surviving_counts={})
            path_rows.append(path_row)
            answer = call(report, "outward_radius", arguments)
            radius = answer[2]
            path_row.update(radius=radius, status="COUNTING_PATHS")
            check_radius(arguments, answer, report["calls"][-1]["journal"])
            next_alive = path_row["surviving_counts"]
            for successes, paths in alive.items():
                for new_successes in (successes, successes + 1):
                    if abs(F(new_successes, count) - F(1, 2)) > radius:
                        path_row["first_crossing_paths"] += paths
                        path_row["ever_crossed_paths"] += paths
                    else:
                        next_alive[new_successes] = next_alive.get(new_successes, 0) + paths
            absorbed = path_row["ever_crossed_paths"]
            alive = next_alive
            require(sum(alive.values()) + absorbed == 1 << count, "all binary paths conserved")
            path_row["status"] = "COMPLETE"
            report["finite_paths"]["completed_prefix"] = count
        crossing_probability = F(absorbed, 1 << horizon)
        finite_allocated_budget = alpha * F(1, 2) * F(horizon, horizon + 1)
        report["finite_paths"].update(crossing_probability=crossing_probability,
                                       finite_allocated_budget=finite_allocated_budget)
        require(crossing_probability <= finite_allocated_budget, "exact anytime crossing coverage")
        require(crossing_probability > 0, "finite panel actually reaches a crossing boundary")

        report["current_case"] = "outcome_dependent_delay_and_same_prefix_settlement"
        first = point_group(4096, 0, F(1), F(0))
        pending = candidate.ReceiptGroup(4096, 1, F(0), F(0), (F(0),) * 8, (F(1),) * 8, False)
        unknown_groups = (first, pending)
        completed_groups = (first, point_group(4096, 1, F(1), F(1)))
        common = (2, F(1), F(1), F(1, 20), 1, 4, 16, (F(0),) * 8, (F(0),) * 8)
        comparisons = []
        delay = dict(physical_prefix=8192, pending=4096, comparisons=comparisons,
                     real_fee_accounting_mutations=0)
        report["delay"] = delay
        unresolved = call(report, "calibrate", (unknown_groups, *common))
        delay["anchor_moments"] = flattened(unresolved.moments)
        completed = call(report, "calibrate", (completed_groups, *common))
        target = direct_moments(completed_groups, 2)
        delay["target_moments"] = target
        require(flattened(unresolved.moments) == direct_moments(unknown_groups, 2), "anchor law moments")
        require(flattened(completed.moments) == target, "settled joint law moments")
        require(unresolved.submitted_count == completed.submitted_count == 8192, "same submitted prefix")
        require(unresolved.unsettled_count == 4096 and completed.unsettled_count == 0, "pending ownership")
        require(unresolved.unresolved_width == (F(1, 2),) * 8, "full-support pending width")
        require(completed.unresolved_width == (F(0),) * 8, "settlement removes width")
        require(all(abs(x - y) <= w for x, y, w in zip(flattened(unresolved.moments), target,
                                                       unresolved.unresolved_width)), "pathwise missing-data bridge")
        require(all(a >= b for a, b in zip(unresolved.errors, completed.errors)), "same-prefix resolution narrows bounds")
        partial = direct_moments((first,), 2)
        delay["completion_only_moments"] = partial
        require(partial[0] == 1 and target[0] == F(1, 2), "completion-only estimator is selected")
        require(unresolved.moments.c0 == 0 and target[-2] == F(1, 2), "anchor zero is not actual fee zero")
        pending_bound = call(report, "backup_error", (unresolved, F(2), F(1, 4), F(2)))
        delay["pending_bound"] = pending_bound
        completed_bound = call(report, "backup_error", (completed, F(2), F(1, 4), F(2)))
        delay["completed_bound"] = completed_bound
        for values in ((F(0), F(0)), (F(-2), F(0)), (F(0), F(-2)),
                       (F(-2), F(-2)), (F(-1), F(-2)), (F(-1), F(0))):
            comparison = dict(values=values, status="REFERENCE_STARTED")
            comparisons.append(comparison)
            target_mean, target_var = direct_payoffs(completed_groups, values)
            comparison.update(target_mean=target_mean, target_variance=target_var)
            anchor_mean, anchor_var = direct_payoffs(unknown_groups, values)
            comparison.update(anchor_mean=anchor_mean, anchor_variance=anchor_var)
            target_risk = risk_interval(target_mean, target_var)
            comparison["target_risk"] = target_risk
            anchor_risk = risk_interval(anchor_mean, anchor_var)
            comparison["anchor_risk"] = anchor_risk
            risk_difference_upper = max(abs(a - b) for a in target_risk for b in anchor_risk)
            comparison["risk_difference_upper"] = risk_difference_upper
            require(abs(target_mean - anchor_mean) <= pending_bound["mean_error"], "mean error domination")
            require(abs(target_var - anchor_var) <= pending_bound["variance_error"], "variance error domination")
            require(risk_difference_upper <= pending_bound["risk_function_error"], "outward risk comparison")
            comparison["status"] = "COMPLETE"
        require(pending_bound["backup_error"] >= completed_bound["backup_error"], "settlement tightens backup bound")

        report["current_case"] = "zero_support_and_legal_partial_anchor"
        zero = point_group(1, 0, F(0), F(0), 1)
        zero_result = call(report, "calibrate", ((zero,), 1, F(0), F(0), F(1, 20), 1, 1, 16,
                                               (F(0),) * 5, (F(0),) * 5))
        require(zero_result.errors == zero_result.radius == zero_result.unresolved_width == (F(0),) * 5,
                "deterministic coordinates have zero uncertainty")
        known_gamma = candidate.ReceiptGroup(1024, 0, F(1), F(1, 2),
            (F(1), F(0), F(1), F(0), F(0), F(0), F(0), F(0)),
            (F(1), F(0), F(1), F(0), F(1), F(0), F(1), F(1)), False)
        partial_result = call(report, "calibrate", ((known_gamma,), *common[:-2],
                                                  (F(1, 64),) * 8, (F(1, 32),) * 8))
        require(partial_result.unresolved_width == (F(0), F(0), F(0), F(0), F(1, 2), F(0), F(1, 2), F(3, 4)),
                "joint partial anchor width")
        require(flattened(partial_result.moments) == feature(0, F(1), F(1, 2)), "partial anchor is one joint atom")
        require(partial_result.errors == tuple(min(F(1), r + F(3, 64) + w)
                for r, w in zip(partial_result.radius, partial_result.unresolved_width)),
                "sampling and deployment errors are both retained")

        report["current_case"] = "same_predictive_law_different_learning_state"
        diffuse = call(report, "one_observation_value", (F(1), F(1, 24)))
        concentrated = call(report, "one_observation_value", (F(100), F(1, 24)))
        require(diffuse == dict(stop_value=F(-1, 2), observe_value=F(-11, 24),
                               net_information_value=F(1, 24), prefer_observation=True), "diffuse posterior choice")
        require(concentrated == dict(stop_value=F(-1, 2), observe_value=F(-869, 1608),
                                    net_information_value=F(-65, 1608), prefer_observation=False), "concentrated posterior choice")
        report["belief"] = dict(same_one_step_predictive_probability=F(1, 2),
                                diffuse=diffuse, concentrated=concentrated, beta=0,
                                h="identity", finite_horizon=True, infinite_horizon_contraction_claim=False)

        report["current_case"] = "declared_input_refusals"
        radius_arguments = (F(1, 20), 1, 1, 1, 1, 16)
        for index, replacement, message in (
                (0, F(0), "alpha outside (0,1)"),
                (4, 0, "submitted count; zero is not identified"),
                (1, True, "epoch bound"),
                (5, 33, "precision bound"),
                (3, 0, "coordinate count bound"),
                (0, F(1, 1 << 256), "fraction bit bound")):
            arguments = list(radius_arguments)
            arguments[index] = replacement
            call(report, "outward_radius", tuple(arguments), message)
        for groups, sample_bias, deploy_bias, message in (
                ((), common[-2], common[-1], "receipt group bound"),
                ((replace(first, count=0),), common[-2], common[-1], "positive grouped physical count"),
                ((replace(first, discount_anchor=F(2)),), common[-2], common[-1], "anchor outside support"),
                ((replace(pending, settled=True),), common[-2], common[-1], "settled receipt must be an exact observed joint atom"),
                ((first,), (F(-1),) + (F(0),) * 7, common[-1], "negative sampling conditional-mean bias"),
                ((first,), common[-2], (F(-1),) + (F(0),) * 7, "negative deployment conditional-mean bias")):
            call(report, "calibrate", (groups, *common[:-2], sample_bias, deploy_bias), message)
        require((report["calls_entered"], report["calls_returned"], report["expected_refusals"])
                == (154, 142, 12), "fixed candidate call accounting")
        report.update(status="PASS", current_case=None,
                      conclusion="FINITE_EXACT_ARITHMETIC_AND_DECLARED_LAW_QUALIFICATION_ONLY",
                      encoder_calibrated=False, real_receipts_admitted=False,
                      real_model_gain_measured=False, production_policy_activated=False)
        return report
    except BaseException as error:
        report["status"] = "FAIL"
        report["first_error"] = dict(type=type(error).__name__, message=str(error))
        raise
