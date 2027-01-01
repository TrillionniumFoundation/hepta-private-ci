"""Independent fixed-policy nonlinear roots for the bounded Rust NDU solver."""
import argparse
import hashlib
import itertools
import json
import math
import platform
from pathlib import Path
import subprocess
import time
import traceback

import numpy as np
import scipy
from scipy.optimize import brentq, root


PROFILES = [
    [.5, .4, .15, .3, 2., .1], [.25, .8, .1, .3, 2., .1],
    [1., .35, .1, .4, 2., .2], [2., .15, .05, .25, 2., .1],
    [.5, .5, 0., 0., 2., .2], [.5, .8, .1, .5, 2., .1],
]
POLICIES = list(itertools.product(range(2), repeat=4))


def json_safe(item):
    if isinstance(item, float) and not math.isfinite(item):
        return repr(item)
    if isinstance(item, dict):
        return {key: json_safe(part) for key, part in item.items()}
    if isinstance(item, (tuple, list)):
        return [json_safe(part) for part in item]
    return item


def write_json(path, value):
    path.write_text(json.dumps(json_safe(value), indent=2, allow_nan=False)+'\n')


def append_root_record(output, record):
    with (output/'POLICY_ROOTS.partial.jsonl').open('a') as handle:
        handle.write(json.dumps(json_safe(record), allow_nan=False)+'\n')


def fixed_models():
    rng = np.random.default_rng(2981)
    models = []
    for profile_id, parameters in enumerate(PROFILES):
        for case in range(3):
            counts = rng.integers(1, 100, size=(4, 2, 4))
            rewards = -parameters[5]*(.05+.9*rng.random((4, 2)))
            for state, action in itertools.product(range(4), range(2)):
                mode = (state+action+case) % 5
                if mode == 0:
                    counts[state, action] = 0
                    counts[state, action, (state+case+action) % 4] = 1
                elif mode == 1:
                    counts[state, action] = [1, 999999999, 0, 0]
                elif mode == 2:
                    counts[state, action, ::2] = 0
            if case == 0:
                rewards[0, 0] = 0.
            models.append(dict(id=len(models), profile_id=profile_id, case=case,
                               parameters=parameters, counts=counts.tolist(), rewards=rewards.tolist()))
    return models


def fixed_policy_equation(values, parameters, probability, reward):
    dt, rho, lam, beta, _, _ = parameters
    mean = probability @ values
    centered = values[None, :]-mean[:, None]
    variance = np.sum(probability*centered**2, axis=1)
    scale = np.sqrt(1+variance/dt)
    equation = (1+dt*rho)*values+dt*lam*np.log(np.cosh(values))-mean+beta*dt*(scale-1)-dt*reward
    jacobian = -probability+beta*probability*centered/scale[:, None]
    jacobian += np.diag(1+dt*rho+dt*lam*np.tanh(values))
    return equation, jacobian


def policy_roots(model, output):
    parameters = model['parameters']
    counts = np.asarray(model['counts'], dtype=float)
    laws = counts/counts.sum(axis=2, keepdims=True)
    reward = np.asarray(model['rewards'])
    records, policy_values, passed = [], [], True
    for policy_id, policy in enumerate(POLICIES):
        p = laws[np.arange(4), policy]
        r = reward[np.arange(4), policy]
        solutions = []
        for initial_value in [0., -parameters[4]/2]:
            equation = lambda value: fixed_policy_equation(value, parameters, p, r)
            result = root(equation, np.full(4, initial_value), jac=True, method='hybr',
                          options=dict(xtol=1e-10, maxfev=400))
            residual = equation(result.x)[0]
            finite = bool(np.isfinite(result.x).all() and np.isfinite(residual).all())
            residual_max = float(np.max(np.abs(residual)))
            admissible = finite and bool(np.min(result.x) >= -parameters[4]-2e-11 and np.max(result.x) <= 2e-11)
            this_passed = bool(result.success and admissible and residual_max <= 2e-11)
            passed = passed and this_passed
            records.append(dict(model_id=model['id'], policy_id=policy_id, policy=policy,
                                initial_value=initial_value, success=bool(result.success), status=int(result.status),
                                message=str(result.message), nfev=int(result.nfev), values=result.x.tolist(),
                                equation_residual=residual.tolist(), residual_max=residual_max,
                                admissible=admissible, passed=this_passed))
            append_root_record(output, dict(kind='coupled_root', **records[-1]))
            solutions.append(result.x)
        difference = float(np.max(np.abs(solutions[0]-solutions[1])))
        passed = passed and math.isfinite(difference) and difference <= 2e-9
        records[-2]['initialization_difference'] = difference
        records[-1]['initialization_difference'] = difference
        append_root_record(output, dict(kind='initialization_comparison', model_id=model['id'],
                                       policy_id=policy_id, difference=difference))
        policy_values.append(solutions[0])
    return dict(passed=bool(passed), records=records, values=np.asarray(policy_values))


def action_backups(model, values):
    dt, rho, lam, beta, bound, _ = model['parameters']
    counts = np.asarray(model['counts'], dtype=float)
    p = counts/counts.sum(axis=2, keepdims=True)
    mean = p @ values
    variance = np.sum(p*(values[None, None, :]-mean[:, :, None])**2, axis=2)
    rhs = mean-beta*dt*(np.sqrt(1+variance/dt)-1)+dt*np.asarray(model['rewards'])
    result = np.empty((4, 2))
    for state, action in itertools.product(range(4), range(2)):
        equation = lambda value: (1+dt*rho)*value+dt*lam*np.log(np.cosh(value))-rhs[state, action]
        result[state, action] = brentq(equation, -bound, 0., xtol=np.nextafter(0., 1.), rtol=4*np.finfo(float).eps)
    return result


def qualify(probe, output):
    start = time.perf_counter()
    models = fixed_models()
    assert len(models) == 18
    write_json(output/'INPUTS.json', models)
    rows = []
    for model in models:
        row = [str(model['id'])]+[repr(value) for value in model['parameters']]
        for state, action in itertools.product(range(4), range(2)):
            row += [repr(model['rewards'][state][action])]+[str(n) for n in model['counts'][state][action]]
        assert len(row) == 47
        rows.append(' '.join(row))
    try:
        process = subprocess.run([str(probe)], input='\n'.join(rows)+'\n', capture_output=True,
                                 text=True, check=False, timeout=20)
    except subprocess.TimeoutExpired as error:
        for name, value in [('RUST_OUTPUT.tsv', error.stdout), ('RUST_STDERR.txt', error.stderr)]:
            raw = value if isinstance(value, bytes) else (value or '').encode()
            (output/name).write_bytes(raw)
        report = dict(passed=False, stage='probe_timeout', timeout_seconds=20,
                      elapsed_seconds=time.perf_counter()-start)
        write_json(output/'QUALIFICATION.json', report)
        return report
    (output/'RUST_OUTPUT.tsv').write_text(process.stdout)
    (output/'RUST_STDERR.txt').write_text(process.stderr)
    if process.returncode != 0:
        report = dict(passed=False, stage='probe_execution', exit_code=process.returncode)
        write_json(output/'QUALIFICATION.json', report)
        return report
    lines = [line.split('\t') for line in process.stdout.splitlines()]
    assert len(lines) == len(models) and all(len(line) == 20 and int(line[0]) == i for i, line in enumerate(lines))
    comparisons, roots, passed = [], [], True
    for model, line in zip(models, lines):
        numeric = np.asarray([float(value) for value in line[2:15]])
        history = np.asarray([float(value) for value in line[19].split(',')])
        values, bellman = numeric[5:9], numeric[9:13]
        policy = tuple(int(value) for value in line[15:19])
        assert policy in POLICIES
        references = policy_roots(model, output)
        roots.extend(references['records'])
        independent_optimum = references['values'].max(axis=0)
        selected_policy_values = references['values'][POLICIES.index(policy)]
        backups = action_backups(model, values)
        independent_bellman = backups.max(axis=1)
        residual = float(np.max(np.abs(bellman-values)))
        dt, rho, lam = model['parameters'][:3]
        c = 1/(1+dt*(rho-lam))
        errors = dict(value=float(np.max(np.abs(values-independent_optimum))),
                      policy_regret=float(np.max(independent_optimum-selected_policy_values)),
                      bellman=float(np.max(np.abs(bellman-independent_bellman))),
                      selected_action_gap=float(np.max(independent_bellman-backups[np.arange(4), policy])),
                      recorded_residual=abs(residual-float(history[-1])),
                      conditional_value_expression=abs(float(numeric[3])-residual/(1-c)),
                      conditional_policy_expression=abs(float(numeric[4])-2*c*residual/(1-c)))
        slacks = dict(value=float(numeric[3])-errors['value'], policy=float(numeric[4])-errors['policy_regret'])
        finite = bool(np.isfinite(numeric).all() and np.isfinite(history).all())
        checks = dict(reference_roots=references['passed'], finite=finite,
                      expected_status=line[1] == 'ObservedToleranceMet',
                      residual_tolerance=residual <= 1e-11,
                      history_length=len(history) == int(numeric[1]),
                      comparisons=all(value <= (2e-9 if key in ('value', 'policy_regret') else 2e-11)
                                      for key, value in errors.items()),
                      conditional_bounds_with_comparison_tolerance=min(slacks.values()) >= -2e-9)
        this_passed = all(checks.values())
        passed = passed and this_passed
        comparisons.append(dict(model_id=model['id'], passed=this_passed, checks=checks, errors=errors,
                                conditional_bound_slacks=slacks, rust_policy=policy, rust_values=values.tolist(),
                                rust_bellman_values=bellman.tolist(), independent_optimum=independent_optimum.tolist(),
                                selected_policy_values=selected_policy_values.tolist(), action_backups=backups.tolist(),
                                completed_operations=int(numeric[0]), sweeps=len(history),
                                final_root_error_estimate=float(numeric[2]), residual=residual))
        write_json(output/'COMPARISONS.partial.json', comparisons)
    assert len(roots) == 576
    write_json(output/'POLICY_ROOTS.json', roots)
    digest = hashlib.sha256()
    with probe.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            digest.update(block)
    report = dict(passed=bool(passed), models=18, policies_per_model=16, independent_root_solves=len(roots),
                  reference_failures=sum(not row['passed'] for row in roots), comparisons=comparisons,
                  maxima={key: max(row['errors'][key] for row in comparisons) for key in comparisons[0]['errors']},
                  executable_sha256=digest.hexdigest(), python=platform.python_version(), numpy=np.__version__,
                  scipy=scipy.__version__, elapsed_seconds=time.perf_counter()-start, training_steps=0,
                  all_roundoff_error_bound=None)
    write_json(output/'QUALIFICATION.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        result = qualify(args.probe.resolve(), args.output)
    except Exception as error:
        result = dict(passed=False, stage='qualification_exception',
                      error_type=type(error).__name__, error_message=str(error))
        (args.output/'EXCEPTION.txt').write_text(traceback.format_exc())
        write_json(args.output/'QUALIFICATION.json', result)
    print(json.dumps({key: value for key, value in result.items() if key != 'comparisons'}))
    raise SystemExit(0 if result['passed'] else 1)
