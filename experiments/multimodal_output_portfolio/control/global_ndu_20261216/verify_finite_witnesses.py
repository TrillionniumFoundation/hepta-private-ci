"""Exact finite witnesses for nested global NDU interfaces; no training or RNG."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time
import traceback


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def binomial(m, theta):
    return [(k, F(math.comb(m, k))*theta**k*(1-theta)**(m-k)) for k in range(m+1)]


def falling(k, degree):
    return 0 if k < degree else math.prod(range(k-degree+1, k+1))


def nested_case(degree, a, b):
    theta = F(1, 4)
    psi = lambda y: a*y+b*y**degree
    derivative = lambda y: a+degree*b*y**(degree-1)
    truth, true_grad = psi(theta), derivative(theta)
    rows = []
    for m in (1, 2, 4, 8, 16, 32):
        law = binomial(m, theta)
        mean = lambda fn: sum((prob*fn(F(k, m), k) for k, prob in law), F(0))
        require(sum(prob for _, prob in law) == 1, "binomial normalization")
        require(mean(lambda x, k: x/theta) == 1, "child law-gradient mean")
        plug_value = mean(lambda x, k: psi(x))
        same_gradient = mean(lambda x, k: derivative(x)*x/theta)
        cross_gradient = mean(lambda x, k: derivative(x))*mean(lambda x, k: x/theta)
        variance = theta*(1-theta)/m
        if degree == 2:
            value_bias = b*variance
            same_bias = 2*b*(1-theta)/m
            cross_bias = F(0)
        else:
            value_bias = b*(3*theta**2*(1-theta)/m+theta*(1-theta)*(1-2*theta)/m**2)
            same_bias = 3*b*(3*theta*(1-theta)/m+(1-theta)*(1-2*theta)/m**2)
            cross_bias = 3*b*variance
        require(plug_value-truth == value_bias, "value bias identity")
        require(same_gradient-true_grad == same_bias, "same-batch gradient bias identity")
        require(cross_gradient-true_grad == cross_bias, "cross-fit gradient bias identity")
        row = dict(inner_samples=m, plug_value=plug_value, value_bias=value_bias,
                   same_batch_gradient=same_gradient, same_batch_bias=same_bias,
                   cross_fit_gradient=cross_gradient, cross_fit_bias=cross_bias)
        if m >= degree:
            denominator = falling(m, degree)
            u_value = mean(lambda x, k: a*x+b*F(falling(k, degree), denominator))
            u_grad = mean(lambda x, k: a*x/theta+degree*b*F(falling(k, degree), denominator)/theta)
            require(u_value == truth and u_grad == true_grad, "polynomial U-statistic debiasing")
            row.update(polynomial_u_value=u_value, polynomial_u_gradient=u_grad)
        rows.append(row)
    return dict(theta=theta, degree=degree, a=a, b=b, true_value=truth,
                true_gradient=true_grad, derivative_range=[a, a+degree*b], cases=rows)


def nested_quadratic():
    return nested_case(2, F(1, 2), F(1, 5))


def nested_cubic():
    return nested_case(3, F(2, 5), F(1, 10))


def shared_multimodal_score():
    theta, modalities = F(1, 4), 4
    shared, wrong = F(0), F(0)
    for x in (0, 1):
        probability = theta if x else 1-theta
        score = (x-theta)/(theta*(1-theta))
        reward = F(x)
        shared += probability*reward*score
        wrong += probability*reward*modalities*score
    independent = F(0)
    for outputs in itertools.product((0, 1), repeat=modalities):
        probability = math.prod(theta if x else 1-theta for x in outputs)
        score = sum((x-theta)/(theta*(1-theta)) for x in outputs)
        independent += probability*F(sum(outputs), modalities)*score
    require(shared == independent == 1, "correct joint gradient")
    require(wrong == 4, "duplicated shared score factor")
    return dict(modalities=modalities, true_gradient=F(1), shared_law_gradient=shared,
                duplicated_shared_score_gradient=wrong, independent_joint_gradient=independent,
                shared_support_size=2, independent_support_size=16)


def encoder_state_aliasing():
    reward = lambda state, action: F(int(state == action))
    optimal = {str(state): max((0, 1), key=lambda action: reward(state, action)) for state in (0, 1)}
    full = sum(F(1, 2)*reward(state, optimal[str(state)]) for state in (0, 1))
    aliases = []
    for numerator in range(11):
        p = F(numerator, 10)
        value = sum(F(1, 2)*((1-p)*reward(state, 0)+p*reward(state, 1)) for state in (0, 1))
        require(value == F(1, 2), "aliased policy cannot recover erased bit")
        aliases.append(value)
    require(full == 1 and optimal["0"] != optimal["1"], "full state optimal actions")
    return dict(encoder="E(0)=E(1)=0", full_state_actions=optimal, full_state_value=full,
                every_aliased_random_policy_value=aliases[0], value_gap=full-aliases[0])


def simplex_quadratic_program():
    g, q = (F(1, 5), F(2)), (F(1), F(4))
    objective = lambda x: g[0]*x+g[1]*(1-x)-(q[0]*x*x+q[1]*(1-x)**2)/2
    multiplier = (g[0]/q[0]+g[1]/q[1]-1)/(1/q[0]+1/q[1])
    optimum = (g[0]-multiplier)/q[0]
    require((g[1]-multiplier)/q[1] == 1-optimum, "equality KKT")
    unconstrained = (g[0]/q[0], g[1]/q[1])
    normalized = unconstrained[0]/sum(unconstrained)
    grid = [F(k, 175) for k in range(176)]
    best = max(grid, key=objective)
    require(best == optimum and objective(optimum) > objective(normalized), "naive normalization fails")
    return dict(Q_diagonal=q, g=g, equality_multiplier=multiplier,
                constrained_optimum=[optimum, 1-optimum], optimum_value=objective(optimum),
                clipped_normalized=[normalized, 1-normalized], naive_value=objective(normalized),
                exact_grid_denominator=175, improvement=objective(optimum)-objective(normalized))


def local_qp_finite_step_failure():
    true_objective = lambda x: x-x*x/2-2*x**3
    quadratic = lambda x: x-x*x/2
    origin, qp_step, trusted, optimum = F(0), F(1), F(1, 4), F(1, 3)
    require(quadratic(qp_step) > quadratic(origin), "local QP predicts improvement")
    require(true_objective(qp_step) < true_objective(origin), "actual finite step decreases")
    require(true_objective(trusted) > true_objective(origin), "small trusted step")
    remainder_bound = F(12)*trusted**3/6
    require(quadratic(trusted)-true_objective(trusted) == remainder_bound, "Taylor cubic remainder")
    require(max((F(k, 12) for k in range(13)), key=true_objective) == optimum, "true finite-grid optimum")
    return dict(H="a-a^2/2-2a^3 on [0,1]", H_prime_at_zero=F(1), local_Q=F(1),
                qp_action=qp_step, predicted_gain=quadratic(qp_step), actual_gain=true_objective(qp_step),
                true_optimum=optimum, true_optimum_value=true_objective(optimum),
                trust_action=trusted, trust_actual_gain=true_objective(trusted),
                trust_taylor_error_bound=remainder_bound)


def selected_backup_order():
    psi = lambda y: y/2+y*y/5
    theta, constant = F(1, 4), F(7, 25)
    expectation_of_psi = theta*psi(F(1))+(1-theta)*psi(F(0))
    psi_of_expectation = psi(theta)
    constant_value = psi(constant)
    require(expectation_of_psi > constant_value > psi_of_expectation, "finite-step policy reversal")
    return dict(scope="two explicitly different discrete backups; neither is uniquely canonical NDU",
                A_mean=theta, B_constant=constant, A_E_psi=expectation_of_psi,
                A_psi_E=psi_of_expectation, B_value=constant_value,
                E_psi_choice="A", psi_E_choice="B", psi_derivative_range=[F(1, 2), F(9, 10)])


def nested_error_recurrence():
    horizon, q, coupling, value_noise, gradient_noise = 5, F(4, 5), F(2), F(1, 1000), F(1, 500)
    value_error, gradient_error = F(0), F(0)
    for _ in range(horizon):
        gradient_error = q*gradient_error+coupling*value_error+gradient_noise
        value_error = q*value_error+value_noise
    s = sum(q**j for j in range(horizon))
    t = sum((j+1)*q**j for j in range(horizon-1))
    require(value_error == value_noise*s, "value error geometric sum")
    require(gradient_error == gradient_noise*s+coupling*value_noise*t, "gradient coupled geometric sum")
    return dict(horizon=horizon, q=q, coupling=coupling, value_error=value_error,
                gradient_error=gradient_error,
                infinite_horizon_bound=gradient_noise/(1-q)+coupling*value_noise/(1-q)**2)


def serializable(value):
    if isinstance(value, F):
        return {"exact": str(value), "decimal": float(value)}
    if isinstance(value, dict):
        return {k: serializable(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(v) for v in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start, checks = time.perf_counter(), []
    for fn in (nested_quadratic, nested_cubic, shared_multimodal_score, encoder_state_aliasing,
               simplex_quadratic_program, local_qp_finite_step_failure, selected_backup_order, nested_error_recurrence):
        try:
            checks.append(dict(name=fn.__name__, status="passed", witness=fn()))
        except Exception:
            checks.append(dict(name=fn.__name__, status="failed", traceback=traceback.format_exc()))
    ok = all(check["status"] == "passed" for check in checks)
    report = dict(status="passed" if ok else "failed", scope="exact rational finite enumeration and algebra",
                  scientific_trial=False, neural_training=False, random_draws=0,
                  python=platform.python_version(), script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  wall_seconds=time.perf_counter()-start, checks=checks)
    rendered = json.dumps(serializable(report), indent=2, allow_nan=False)+"\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(json.dumps(dict(status=report["status"], checks=len(checks), output=str(args.output),
                          wall_seconds=report["wall_seconds"]), indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
