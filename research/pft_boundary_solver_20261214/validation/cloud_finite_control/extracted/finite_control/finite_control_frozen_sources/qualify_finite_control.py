"""Frozen exact qualification; no raw model data or gradient training required."""

import argparse
import copy
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import time
import traceback

import mpmath as mp

import finite_control as fc


def rational(value):
    return f"{value.numerator}/{value.denominator}"


def mpf(value):
    return mp.mpf(value.numerator)/mp.mpf(value.denominator)


def mptext(value):
    return mp.nstr(value, 75)


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def power(matrix, count):
    out = fc.identity(len(matrix))
    for _ in range(count):
        out = fc.matmul(out, matrix)
    return out


def run_case(case, beta, epoch, tolerance):
    started = time.perf_counter()
    rates, horizon = case["rates"], case["steps"]
    family, epsilon = case["family"], F(case["epsilon"])
    fc.validate_model(rates, horizon, family, epsilon)
    count = len(rates)
    states = list(product(range(3), repeat=count))
    index = {state: i for i, state in enumerate(states)}
    initial = index[(1,)*count]
    total = len(states)
    passive = fc.joint_kernel(rates)
    generator = fc.joint_generator(rates)
    coeff, terminal_factors = fc.terminal_factors(count, family, epsilon)
    outputs = [fc.output_at(state, family) for state in states]
    terminal = [epsilon+(1-epsilon)*value for value in outputs]
    check(min(terminal) >= epsilon and max(terminal) <= 1, "terminal positive domain")
    checks = {}
    for rate in rates:
        for remaining in range(horizon+1):
            check(power(fc.kernel(rate), remaining) == fc.kernel(rate, remaining), "exact spectral semigroup")
    checks["spectral_kernel_and_power_exact"] = True
    h = [None]*(horizon+1)
    h[horizon] = terminal
    for step in reversed(range(horizon)):
        h[step] = fc.apply(passive, h[step+1])
    z = h[0][initial]
    rates_checked = message_packets = zero_factor_packets = 0
    rate_min, rate_max = None, F(0)
    model = fc.model_identity(rates, horizon, family, epsilon)
    for step in range(horizon+1):
        local = fc.local_potentials(rates, terminal_factors, horizon-step)
        factor = [fc.factor_value(coeff, local, state) for state in states]
        check(factor == h[step], "joint versus factor backward action")
        check(min(factor) >= epsilon and max(factor) <= 1, "backward bounds")
        joint_action = fc.apply(generator, h[step])
        local_actions = [[fc.apply([[F(rate*x) for x in row] for row in fc.BASE_GENERATOR], channel)
                          for channel in cell] for rate, cell in zip(rates, local)]
        for i, state in enumerate(states):
            derivative = sum((coeff[r]*local_actions[k][r][state[k]]
                              *fc.multiply(local[j][r][state[j]] for j in range(count) if j != k)
                              for k in range(count) for r in range(2)), F(0))
            check(derivative == joint_action[i], "continuous generator tensor action")
            packets = fc.messages(local, state, epoch, step, model)
            message_packets += len(packets)
            zero_factor_packets += sum(any(F(v) == 0 for v in p["values"]) for p in packets)
            excluded = fc.exclusion_products(list(reversed(packets)), count, epoch, step, model)
            for k in range(count):
                direct_products = [fc.multiply(local[j][r][state[j]] for j in range(count) if j != k) for r in range(2)]
                check(excluded[k] == direct_products, "zero-aware exclusion product")
                values = fc.rates_from_messages(rates[k], coeff, local[k], state[k], excluded[k])
                for destination, actual in values.items():
                    other = state[:k]+(destination,)+state[k+1:]
                    j = index[other]
                    base = generator[i][j]
                    check(actual == base*h[step][j]/h[step][i], "message versus joint controlled rate")
                    check(epsilon*base <= actual <= base/epsilon, "rate domain")
                    rate_min = actual if rate_min is None else min(rate_min, actual)
                    rate_max = max(rate_max, actual)
                    rates_checked += 1
    checks["all_joint_factor_backward_values_exact"] = True
    checks["all_generator_and_message_rates_exact"] = True
    checks["zero_factor_reduction_and_rate_bounds"] = zero_factor_packets > 0

    controlled = [fc.controlled_kernel(passive, h[step], h[step+1]) for step in range(horizon)]
    rho = [F(i == initial) for i in range(total)]
    reference = rho.copy()
    chain_kl = mp.mpf(0)
    for step, kernel in enumerate(controlled):
        log_next = [mp.log(mpf(value)) for value in h[step+1]]
        log_current = [mp.log(mpf(value)) for value in h[step]]
        for i in range(total):
            if rho[i]:
                # log(K/P)=log(h_next)-log(h_current), after exact ratio verification.
                for j in range(total):
                    check(kernel[i][j]*h[step][i] == passive[i][j]*h[step+1][j], "kernel ratio")
                    chain_kl += mpf(rho[i]*kernel[i][j])*(log_next[j]-log_current[i])
        rho = fc.row_apply(rho, kernel)
        reference = fc.row_apply(reference, passive)
        check(rho == [reference[i]*h[step+1][i]/z for i in range(total)], "actual forward marginal")
    checks["all_controlled_rows_and_forward_marginals_exact"] = True

    path_reference = path_controlled = F(0)
    terminal_from_paths = [F(0)]*total
    paths = 0
    for destinations in product(range(total), repeat=horizon):
        old = initial
        a = b = F(1)
        for step, destination in enumerate(destinations):
            a *= passive[old][destination]
            b *= controlled[step][old][destination]
            old = destination
        check(b*z == a*terminal[old], "complete path likelihood ratio")
        path_reference += a
        path_controlled += b
        terminal_from_paths[old] += b
        paths += 1
    check(path_reference == path_controlled == 1 and terminal_from_paths == rho, "path normalization and terminal marginal")
    checks["every_finite_path_ratio_and_total_exact"] = True

    check(rho == [reference[i]*terminal[i]/z for i in range(total)], "endpoint tilt")
    terminal_kl = sum((mpf(rho[i])*mp.log(mpf(rho[i]/reference[i])) for i in range(total)), mp.mpf(0))
    terminal_cost = sum((-mpf(beta*rho[i])*mp.log(mpf(terminal[i])) for i in range(total)), mp.mpf(0))
    optimum = -mpf(beta)*mp.log(mpf(z))
    kl_defect = abs(chain_kl-terminal_kl)
    objective_defect = abs(terminal_cost+mpf(beta)*terminal_kl-optimum)
    check(kl_defect <= tolerance and objective_defect <= tolerance, "fixed precision entropy diagnostic")
    checks["entropy_chain_and_optimum_diagnostic"] = True

    base_mean = sum((p*y for p, y in zip(reference, outputs)), F(0))
    edited_mean = sum((p*y for p, y in zip(rho, outputs)), F(0))
    variance = sum((p*(y-base_mean)**2 for p, y in zip(reference, outputs)), F(0))
    analytic_mean = F(1,2**count) if family == "AND" else 1-F(1,2**count)
    second_moments = [F(5,12)-F(1,6*2**(3*rate*horizon)) for rate in rates]
    analytic_variance = fc.multiply(second_moments)-F(1,4**count)
    check(base_mean == analytic_mean and variance == analytic_variance, "independent spectral moments")
    check(z == epsilon+(1-epsilon)*analytic_mean, "independent symmetry normalizer")
    gain = edited_mean-base_mean
    check(gain == (1-epsilon)*variance/z and gain >= 0, "same-input expected gain identity")
    future_outputs = [fc.output_at(state, family, -1) for state in states]
    future_before = sum((p*y for p, y in zip(reference, future_outputs)), F(0))
    future_after = sum((p*y for p, y in zip(rho, future_outputs)), F(0))
    cross_moments = [F(1,12)+F(1,6*2**(3*rate*horizon)) for rate in rates]
    covariance = fc.multiply(cross_moments)-F(1,4**count)
    check(future_after-future_before == (1-epsilon)*covariance/z, "independent other-input covariance")
    checks["same_input_variance_identity_exact"] = True
    checks["independent_spectral_moments_and_covariance"] = True
    result = {"name":case["name"], "config":case, "passed":all(checks.values()), "checks":checks,
              "joint_states":total, "time_snapshots":horizon+1, "enumerated_paths":paths,
              "message_packets_checked":message_packets, "zero_factor_packets":zero_factor_packets,
              "instantaneous_edges_checked":rates_checked, "normalizer":rational(z),
              "terminal_reference":[rational(x) for x in reference], "terminal_controlled":[rational(x) for x in rho],
              "h_initial_all_states":[rational(x) for x in h[0]],
              "rate_min":rational(rate_min), "rate_max":rational(rate_max),
              "same_input_output_before":rational(base_mean), "same_input_output_after":rational(edited_mean),
              "same_input_gain":rational(gain), "variance":rational(variance),
              "other_input_output_before":rational(future_before), "other_input_output_after":rational(future_after),
              "entropy":{"path_kl":mptext(chain_kl), "terminal_kl":mptext(terminal_kl),
                         "terminal_cost":mptext(terminal_cost), "optimum":mptext(optimum),
                         "chain_identity_defect":mptext(kl_defect), "objective_identity_defect":mptext(objective_defect),
                         "comparison_tolerance":str(tolerance), "strict_machine_bound_claimed":False},
              "elapsed_seconds":time.perf_counter()-started}
    return result, {"case":case,"states":states,"initial":initial,"passive":passive,"terminal":terminal,
                    "h":h,"reference":reference,"controlled_terminal":rho,"z":z,"model":model,
                    "local_terminal":terminal_factors,"coeff":coeff}


def coupling_check(context, config, beta, tolerance):
    p0 = context["passive"]
    size = len(p0)
    eta = F(config["mixture_weight"])
    destination = context["states"].index(tuple(config["destination"]))
    coupled = [[(1-eta)*p0[i][j]+eta*F(j == destination) for j in range(size)] for i in range(size)]
    fc.validate_kernel(coupled)
    horizon = context["case"]["steps"]
    powered, base_powered = power(coupled, horizon), power(p0, horizon)
    g = context["terminal"]
    h, h0 = fc.apply(powered, g), context["h"][0]
    one_step = max(sum(abs(coupled[i][j]-p0[i][j]) for j in range(size)) for i in range(size))
    all_rows = max(sum(abs(powered[i][j]-base_powered[i][j]) for j in range(size)) for i in range(size))
    h_difference = max(abs(a-b) for a, b in zip(h, h0))
    i0 = context["initial"]
    p, base = powered[i0], base_powered[i0]
    z, z0 = h[i0], h0[i0]
    pi = [p[i]*g[i]/z for i in range(size)]
    pi0 = context["controlled_terminal"]
    passive_l1 = sum(abs(a-b) for a, b in zip(p, base))
    tv = sum(abs(a-b) for a, b in zip(pi, pi0))/2
    epsilon = F(context["case"]["epsilon"])
    bound = min(F(1), passive_l1/epsilon)
    check(h_difference > 0 and tv > 0, "coupled model must differ from independent model")
    check(all_rows <= horizon*one_step and h_difference <= horizon*one_step*max(g), "coupling telescoping")
    check(tv <= bound, "tilted total variation bound")
    value_difference = abs(mpf(beta)*mp.log(mpf(z/z0)))
    value_bound = beta*passive_l1/epsilon
    check(value_difference <= mpf(value_bound)+tolerance, "coupled value bound diagnostic")
    return {"passed":True,"positive_difference_exact":rational(h_difference),
            "one_step_operator_difference":rational(one_step),"multi_step_operator_difference":rational(all_rows),
            "telescoping_bound":rational(horizon*one_step),"passive_terminal_l1":rational(passive_l1),
            "tilted_terminal_tv":rational(tv),"tv_upper_bound":rational(bound),
            "value_difference":mptext(value_difference),
            "value_upper_bound":rational(value_bound),
            "value_diagnostic_passed":True,
            "scope":"Exact discrete-time coupling counterexample; not asserted to be the original CTMC semigroup"}


def rejection_checks(context, epoch):
    requests = [
        ("invalid_rate", lambda:fc.kernel(0)),
        ("invalid_steps", lambda:fc.kernel(1,-1)),
        ("invalid_epsilon", lambda:fc.terminal_factors(2,"AND",F(0))),
        ("invalid_family", lambda:fc.terminal_factors(2,"X",F(1,16))),
        ("invalid_factor_shape", lambda:fc.local_potentials([1,2],[[(F(1),)*3]],1)),
        ("nonstochastic_kernel", lambda:fc.validate_kernel([[F(1,2)]])),
        ("backward_inconsistency", lambda:fc.controlled_kernel([[F(1)]],[F(1)],[F(1,2)])),
    ]
    local = fc.local_potentials([1,2],context["local_terminal"],1)
    packets = fc.messages(local,(1,1),epoch,2,context["model"])
    duplicate, stale = copy.deepcopy(packets), copy.deepcopy(packets)
    duplicate[1]["cell"] = 0
    stale[1]["epoch"] += "-stale"
    for name, batch in [("duplicate_cell",duplicate),("missing_cell",packets[:1]),("stale_epoch",stale)]:
        requests.append((name,lambda b=batch:fc.exclusion_products(b,2,epoch,2,context["model"])))
    result = []
    for name, request in requests:
        try:
            request()
        except ValueError as error:
            result.append({"name":name,"rejected":True,"reason":str(error)})
        else:
            raise AssertionError("invalid input accepted: "+name)
    return result


def qualify(directory):
    config = json.loads((directory/"fixed_inputs.json").read_bytes())
    mp.mp.dps = config["comparison"]["mpmath_digits"]
    tolerance = mp.mpf(config["comparison"]["absolute_tolerance"])
    beta = F(config["beta"])
    started, cpu = time.perf_counter(), time.process_time()
    report = {"schema":"hepta.finite-parameter-control.qualification.v1","passed":False,
              "cases":[],"failure":None,"scope":config["scope"]}
    contexts = {}
    try:
        for case in config["cases"]:
            result, context = run_case(case,beta,config["epoch"],tolerance)
            report["cases"].append(result)
            contexts[case["name"]] = context
        report["coupling_counterexample"] = coupling_check(contexts[config["coupling"]["baseline"]],config["coupling"],beta,tolerance)
        g = [F(1,3),F(2,3),F(1)]
        right_rates = [g[1]/g[0],g[2]/g[1]]
        check(right_rates == [F(2),F(3,2)] and right_rates[0] != right_rates[1],"shared-rate counterexample")
        report["shared_rate_counterexample"] = {"passed":True,"right_rates":[rational(x) for x in right_rates],"single_shared_rate_possible":False}
        report["rejections"] = rejection_checks(contexts["two_and"],config["epoch"])
        report["passed"] = all(x["passed"] for x in report["cases"])
    except Exception:
        report["failure"] = traceback.format_exc()
    report["source_sha256"] = {name:hashlib.sha256((directory/name).read_bytes()).hexdigest()
                               for name in ["finite_control.py","qualify_finite_control.py","fixed_inputs.json","PROTOCOL.zh-CN.md"]}
    report["execution"] = {"python":platform.python_version(),"mpmath":mp.__version__,
                            "wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu}
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("keep original results; choose a fresh output")
    result = qualify(Path(__file__).resolve().parent)
    with args.output.open("x") as handle:
        json.dump(result,handle,ensure_ascii=False,indent=2)
        handle.write("\n")
    print(json.dumps({"passed":result["passed"],"completed_cases":len(result["cases"]),
                      "failure":result["failure"],"execution":result["execution"]},ensure_ascii=False))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
