"""Exact audit of fixed-menu journals; no candidate evaluator is called here."""
from fractions import Fraction as F
from r381_general_h_bridge import HSpec
from r381_h_journal_audit import AuditFailure, audit_journal, check
from nonlinear_history_reference import band, coefficients, extrema, q

Z, O = F(0), F(1)


def pair(value):
    return value.lo, value.hi


def mul_pair(x, y):
    values = [a*b for a in x for b in y]
    return min(values), max(values)


def squared(x):
    values = (x[0]*x[0], x[1]*x[1])
    return (Z if x[0] <= Z <= x[1] else min(values), max(values))


def slopes(a, b, domain):
    if domain[1] <= Z:
        return (a-b, a) if b >= Z else (a, a-b)
    if domain[0] >= Z:
        return (a, a+b) if b >= Z else (a+b, a)
    return a-abs(b), a+abs(b)


def payoff(outcome, continuation):
    low, high = mul_pair(pair(outcome.discount), continuation)
    return low-outcome.cost.hi, high-outcome.cost.lo


def audit_roots(case, row, report):
    journal, found = row["candidate_journal"], {}
    for i, item in enumerate(journal["roots"]):
        label, value, bits = item["label"], q(item["radicand"]), item["bits"]
        k, quotient = int(item["integer_root"]), int(item["integer_quotient"])
        scaled = value.numerator*(1 << (2*bits))
        square, following = k*k*value.denominator, (k+1)*(k+1)*value.denominator
        result = (F(k, 1 << bits), F(k if square == scaled else k+1, 1 << bits))
        check(report, row, label not in found and item["status"] == "COMPLETE" and
              bits == case["problem"].profile.sqrt_bits == 48,
              case["id"]+".root."+str(i)+".identity")
        check(report, row, quotient == scaled//value.denominator and
              k*k <= quotient < (k+1)*(k+1) and square <= scaled < following,
              label+".independent_integer_square")
        check(report, row, (int(item["scaled_numerator"]),
              int(item["scaled_lower_square"]), int(item["scaled_next_square"])) ==
              (scaled, square, following) and band(item["result"]) == result,
              label+".retained_square_and_root_endpoints")
        found[label] = (value, result)
    check(report, row, journal["isqrt_started"] == journal["isqrt_returned"] ==
          len(found) == case.get("isqrt_calls", 0), case["id"]+".risk_root_count")
    return found


def audit_lp(item, probabilities, wanted_coefficients, wanted_label, report, row):
    low, high, vertices = extrema(probabilities, wanted_coefficients)
    point = tuple(q(x) for x in item["point"])
    value = high if item["maximize"] else low
    check(report, row, item["status"] == "COMPLETE" and item["label"] == wanted_label and
          tuple(q(x) for x in item["coefficients"]) == tuple(wanted_coefficients),
          wanted_label+".coefficient_identity")
    check(report, row, len(point) == len(probabilities) and sum(point, Z) == O and
          all(lo <= p <= hi for p, (lo, hi) in zip(point, probabilities)) and
          q(item["value"]) == sum((p*c for p, c in zip(point, wanted_coefficients)), Z) == value,
          wanted_label+".independent_vertex_optimum")
    allocations, rebuilt = item["allocations"], [x[0] for x in probabilities]
    remaining = O-sum(rebuilt, Z)
    check(report, row, q(item["initial_remaining"]) == remaining and
          len(allocations) == len(probabilities) and
          sorted(x["index"] for x in allocations) == list(range(len(probabilities))),
          wanted_label+".allocation_prefix_shape")
    for allocation in allocations:
        i, amount = allocation["index"], q(allocation["amount"])
        check(report, row, Z <= amount <= min(remaining, probabilities[i][1]-rebuilt[i]),
              wanted_label+".allocation."+str(i))
        rebuilt[i] += amount
        remaining -= amount
    check(report, row, remaining == Z and tuple(rebuilt) == point,
          wanted_label+".allocation_return_join")
    row["independent_lps"].append(dict(label=wanted_label, vertices=vertices,
                                     coefficient_extrema=(low, high)))


def audit_backups(case, row, report, roots):
    p, journal = case["problem"], row["candidate_journal"]
    expected_actual, used_roots = {}, set()
    for index, item in enumerate(journal["backups"]):
        key, label, phase = item["history"], item["action"], item["phase"]
        node = p.histories[key]
        action = next(a for a in node.actions if a.label == label)
        full = phase+"."+key+"."+label
        check(report, row, item["status"] == "COMPLETE" and
              phase in ("BASELINE_CONTINUATION", "SELECTED_POLICY"),
              full+".backup_identity")
        if action.stop is not None:
            check(report, row, item["operator"] == "DIRECT_STOP" and
                  band(item["result"]) == pair(action.stop) and not item["lp"],
                  full+".direct_stop")
            continue
        values = journal["baseline" if phase == "BASELINE_CONTINUATION" else "candidate"]
        ys = tuple(payoff(o, band(values[o.child])) for o in action.outcomes)
        probabilities = tuple(pair(o.probability) for o in action.outcomes)
        mean = (extrema(probabilities, [y[0] for y in ys])[0],
                extrema(probabilities, [y[1] for y in ys])[1])
        check(report, row, tuple(band(y) for y in item["payoffs"]) == ys and
              band(item["mean"]) == mean, full+".direct_payoffs_and_mean")
        specs = [(False, [y[0] for y in ys], ".mean.lower"),
                 (True, [y[1] for y in ys], ".mean.upper")]
        if p.profile.beta == Z or len(ys) == 1:
            risk = mean
            expected_var = None if p.profile.beta == Z else (Z, Z)
            check(report, row, item["variance"] is None if expected_var is None else
                  band(item["variance"]) == expected_var, full+".trivial_variance")
        else:
            squares = tuple(squared(y) for y in ys)
            second = (extrema(probabilities, [y[0] for y in squares])[0],
                      extrema(probabilities, [y[1] for y in squares])[1])
            mean_square = squared(mean)
            D = p.profile.payoff.hi-p.profile.payoff.lo
            variance = (max(Z, second[0]-mean_square[1]),
                        min(D*D/4, second[1]-mean_square[0]))
            check(report, row, tuple(band(x) for x in item["event_square_bands"]) == squares and
                  band(item["second_moment"]) == second and
                  band(item["mean_square"]) == mean_square and
                  band(item["variance"]) == variance, full+".independent_moment_box")
            specs.extend([(False, [y[0] for y in squares], ".second.lower"),
                          (True, [y[1] for y in squares], ".second.upper")])
            if variance[0] == Z:
                lower_root = (O, O)
            else:
                arg, lower_root = roots[full+".lower"]
                used_roots.add(full+".lower")
                check(report, row, arg == O+variance[0]/p.profile.delta, full+".lower_radicand")
            if variance[1] == variance[0]:
                upper_root = lower_root
            else:
                arg, upper_root = roots[full+".upper"]
                used_roots.add(full+".upper")
                check(report, row, arg == O+variance[1]/p.profile.delta, full+".upper_radicand")
            check(report, row, band(item["square_root_enclosure"]) ==
                  (lower_root[0], upper_root[1]), full+".combined_root_band")
            c = p.profile.beta*p.profile.delta
            risk = (mean[0]-c*(upper_root[1]-O), mean[1]-c*(lower_root[0]-O))
        risk = max(risk[0], min(y[0] for y in ys)), min(risk[1], max(y[1] for y in ys))
        check(report, row, band(item["F_enclosure"]) == risk and len(item["lp"]) == len(specs),
              full+".F_and_LP_count")
        for lp, (maximum, cs, suffix) in zip(item["lp"], specs):
            check(report, row, lp["maximize"] is maximum, full+suffix+".direction")
            audit_lp(lp, probabilities, cs, full+suffix, report, row)
        rhs = risk[0]+p.profile.delta*action.rate.lo, risk[1]+p.profile.delta*action.rate.hi
        check(report, row, full not in expected_actual and band(item["exact_rhs"]) == rhs,
              full+".exact_RHS")
        expected_actual[full+".ACTUAL"] = rhs
    check(report, row, used_roots == set(roots), case["id"]+".all_recorded_risk_roots_consumed")
    if p.setup is not None:
        s, root = p.setup, p.root
        for name, values, extra in (
                ("BASELINE", journal["baseline"], (Z, Z)),
                ("CANDIDATE", journal["candidate"], pair(s.incremental_candidate_cost))):
            low, high = band(values[root])
            rhs = (low-s.common_cost.hi-extra[1]+p.profile.delta*s.common_rate.lo,
                   high-s.common_cost.lo-extra[0]+p.profile.delta*s.common_rate.hi)
            check(report, row, band(journal["setup_evaluation"][name.lower()+"_exact_rhs"]) == rhs,
                  case["id"]+".setup."+name+".exact_RHS")
            expected_actual["SETUP."+name+".ACTUAL"] = rhs
    return expected_actual


def coarse_rhs(problem):
    found = {}
    for key, node in problem.histories.items():
        for action in node.actions:
            if action.stop is None:
                ys = [payoff(o, pair(problem.histories[o.child].domain)) for o in action.outcomes]
                found[key+"."+action.label+".COARSE"] = (
                    min(y[0] for y in ys)+problem.profile.delta*action.rate.lo,
                    max(y[1] for y in ys)+problem.profile.delta*action.rate.hi)
    if problem.setup is not None:
        s, root = problem.setup, problem.histories[problem.root].domain
        found["SETUP.COARSE"] = (
            root.lo-s.common_cost.hi-s.incremental_candidate_cost.hi+
            problem.profile.delta*s.common_rate.lo,
            root.hi-s.common_cost.lo+problem.profile.delta*s.common_rate.hi)
    return found


def audit_compressions(case, row, report, actual):
    journal, p = row["candidate_journal"], case["problem"]
    expected = coarse_rhs(p) if journal["rhs_compressions"] else {}
    if "error" in case:
        expected = {k: v for k, v in expected.items()
                    if k == ("root.C.COARSE" if case["id"] == "X03" else "SETUP.COARSE")}
    expected.update(actual)
    mapped = {}
    for item in journal["rhs_compressions"]:
        label, original = item["label"], band(item["original"])
        force, bits = label.endswith(".COARSE"), p.profile.rhs_grid_bits
        applied = force or max(max(abs(x.numerator).bit_length(), x.denominator.bit_length())
                               for x in original) > 512
        scale = 1 << bits
        result = ((F((original[0].numerator*scale)//original[0].denominator, scale),
                   F(-((-original[1].numerator*scale)//original[1].denominator), scale))
                  if applied else original)
        error = original[0]-result[0], result[1]-original[1]
        check(report, row, label not in mapped and label in expected and
              original == expected[label] and item["status"] == "COMPLETE" and
              item["force"] is force and item["grid_bits"] == bits == 128,
              case["id"]+"."+label+".compression_identity")
        check(report, row, band(item["compressed"]) == result and
              tuple(q(x) for x in item["endpoint_outward_errors"]) == error and
              item["applied"] is applied and all(Z <= x < F(1, scale) for x in error),
              case["id"]+"."+label+".directed_compression")
        mapped[label] = result
    check(report, row, set(mapped) == set(expected), case["id"]+".compression_coverage")
    return mapped


def expected_h_labels(case):
    ident = case["id"]
    if case["h_public_calls"] == 0:
        return ()
    if ident == "X03":
        return ("root.DOMAIN.LOW", "root.DOMAIN.HIGH")
    if ident == "X05":
        return ("SETUP.DOMAIN.LOW", "SETUP.DOMAIN.HIGH")
    result = [] if ident == "N07" else ["root.DOMAIN.LOW", "root.DOMAIN.HIGH"]
    if case["problem"].setup is not None:
        result += ["SETUP.DOMAIN.LOW", "SETUP.DOMAIN.HIGH"]
    if ident != "N07":
        action = "CONT" if ident in ("N01", "N02") else "C"
        result += ["BASELINE_CONTINUATION.root."+action, "SELECTED_POLICY.root."+action]
    if case["problem"].setup is not None:
        result += ["SETUP.BASELINE", "SETUP.CANDIDATE"]
    return tuple(result)


def audit_h_calls(case, row, report, compressed):
    p, journal = case["problem"], row["candidate_journal"]
    labels = expected_h_labels(case)
    check(report, row, tuple(x["label"] for x in journal["h_calls"]) == labels and
          journal["h_entered"] == journal["h_returned"] == len(labels) ==
          case["h_public_calls"] and journal["h_calls_without_final_work"] == 0,
          case["id"]+".fixed_H_public_sequence")
    for index, item in enumerate(journal["h_calls"]):
        label = item["label"]
        domain = pair(p.setup.domain) if label.startswith("SETUP.") else pair(p.histories["root"].domain)
        target, (a, b) = coefficients(case["id"])
        spec = HSpec(target, a, b, *domain)
        is_point = ".DOMAIN." in label
        args = (domain[0 if label.endswith("LOW") else 1],) if is_point else compressed[label+".ACTUAL"]
        dynamic = dict(id=case["id"]+"."+label, spec=spec,
                       mode="POINT" if is_point else "INVERSE",
                       arguments=args, precision=128 if is_point else 48, expected="ENCLOSED")
        check(report, row, item["index"] == index and item["mode"] == dynamic["mode"] and
              item["entered"] and item["returned"] and item["status"] == "COMPLETE" and
              item["first_error"] is None and item["accounting_error"] is None,
              dynamic["id"]+".public_call_complete")
        audit_row = dict(candidate_journal=item["h_journal"], checks=row["checks"])
        audit_journal(dynamic, audit_row, report)
        if not is_point and "plan" in item["h_journal"]:
            plan = item["h_journal"]["plan"]
            expected_bits = 61 if case["id"] == "N04" else 64 if case["id"] == "N07" else 56
            expected_steps = 51 if case["id"] == "N07" else 52 if label.startswith("SETUP.") else 50
            check(report, row, plan["working_bits"] == expected_bits and
                  plan["maximum_steps"] == expected_steps,
                  dynamic["id"]+".fixed_precision_and_step_budget")
        if not is_point:
            bracket = item["h_journal"]["result"]["bracket"]
            if label.startswith("SETUP."):
                name = "baseline_value" if label == "SETUP.BASELINE" else "candidate_value"
                retained = band(journal["setup_evaluation"][name])
            else:
                matches = [x for x in journal["backups"]
                           if x["phase"]+"."+x["history"]+"."+x["action"] == label]
                check(report, row, len(matches) == 1, dynamic["id"]+".unique_backup")
                retained = band(matches[0]["result"])
            check(report, row, retained == bracket, dynamic["id"]+".backup_return_join")
        row["h_audits_completed"] = index+1
    known = sum((x["h_journal"]["work"]["grid"] or {}).get("operations", 0)
                for x in journal["h_calls"])
    check(report, row, journal["h_grid_operations_known"] == known,
          case["id"]+".H_work_sum")
    for label, rhs in compressed.items():
        if not label.endswith(".COARSE"):
            continue
        domain = pair(p.setup.domain) if label == "SETUP.COARSE" else pair(p.histories["root"].domain)
        _, (a, b) = coefficients(case["id"])
        m, M = slopes(a, b, domain)
        lower_H_upper = max(m*domain[0], M*domain[0])
        upper_H_lower = min(m*domain[1], M*domain[1])
        if "error" in case:
            check(report, row, min(m*domain[0], M*domain[0]) > rhs[0],
                  case["id"]+".independent_out_of_domain_refusal")
        else:
            check(report, row, lower_H_upper <= rhs[0] <= rhs[1] <= upper_H_lower,
                  case["id"]+"."+label+".independent_slope_domain_inclusion")
