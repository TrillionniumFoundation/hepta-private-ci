"""Exact endpoint/cost identifiability counterexample for the Hepta audit.

This executable enumerates honest alternative computations. It emits no chain
receipt, payment, credential, or externally submitted claim. Operation counts
refer only to the explicit scalar arithmetic model below, never physical CPU,
energy, FLOPs, a general ML speedup, or a deployed-protocol exploit.
"""
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def ratio(value):
    return [value.numerator, value.denominator]


def digest(value):
    return hashlib.sha256(wire(value)).hexdigest()


def statistics(rows, ridge, prior):
    # Count each explicit rational +, -, *, / as one arithmetic operation.
    a, b, operations = ridge, ridge * prior, 1
    for x, y in rows:
        a += x * x
        b += x * y
        operations += 4
    return a, b, operations


def direct(rows, ridge, prior):
    a, b, operations = statistics(rows, ridge, prior)
    return b / a, operations + 1


def iterative(rows, ridge, prior, steps):
    # Exact full-batch gradient of SUM (x*w-y)^2 + ridge*(w-prior)^2.
    # Conservative updates use 1/(4*a); the final update uses 1/(2*a).
    # The first steps halve the nonzero error, and the final step reaches the
    # unique optimum exactly. Every gradient is nonzero: the counterexample
    # does not rely on recomputing a zero gradient or inserting idle work.
    # Curvature only: the iterative path need not compute the direct numerator.
    a, operations = ridge, 0
    for x, _ in rows:
        a += x * x
        operations += 2
    final_rate = 1 / (2 * a)
    slow_rate = final_rate / 2
    operations += 3
    w = prior
    nonzero_gradients = 0
    checkpoints = []
    for step in range(steps):
        gradient = 2 * ridge * (w - prior)
        operations += 3
        for x, y in rows:
            gradient += 2 * x * (x * w - y)
            operations += 5
        nonzero_gradients += gradient != 0
        rate = final_rate if step == steps - 1 else slow_rate
        w -= rate * gradient
        operations += 2
        checkpoints.append(w)
    return w, operations, nonzero_gradients, tuple(checkpoints)


def shortcut_history(rows, ridge, prior, steps):
    # The scalar gradient update is algebraically w_next=(w+w_star)/2.
    # Construct the exact same nontrivial intermediate weights without
    # evaluating the full-batch gradient at each step. This proves correct
    # checkpoints alone still do not identify the original algorithm used.
    optimum, operations = direct(rows, ridge, prior)
    w = prior
    checkpoints = []
    for _ in range(steps - 1):
        w = (w + optimum) / 2
        operations += 2
        checkpoints.append(w)
    checkpoints.append(optimum)
    return tuple(checkpoints), operations


def objective(rows, ridge, prior, w):
    return sum((x * w - y) ** 2 for x, y in rows) + ridge * (w - prior) ** 2


def terminal_view(rows, ridge, prior, w, queries):
    # No self-reported cost is treated as an authenticated observation.
    return dict(profile="endpoint-only-scalar-ridge-audit-v1",
                dataset_sha256=digest([[ratio(x), ratio(y)] for x, y in rows]),
                ridge=ratio(ridge), prior=ratio(prior), weight=ratio(w),
                objective=ratio(objective(rows, ridge, prior, w)),
                challenge_outputs=[ratio(x * w) for x in queries])


def run():
    cases = []
    queries = tuple(Q(x, 7) for x in range(-7, 8))
    for count in (1, 4, 16, 64):
        rows = tuple((Q(i % 5 - 2), Q((7 * i + 1) % 11 - 5)) for i in range(count))
        ridge, prior = Q(3, 2), Q(2, 3)
        optimum, direct_operations = direct(rows, ridge, prior)
        a, b, _ = statistics(rows, ridge, prior)
        assert a > 0 and a * optimum == b
        view = terminal_view(rows, ridge, prior, optimum, queries)
        for steps in (1, 8, 64, 256):
            endpoint, iterative_operations, nonzero, checkpoints = iterative(rows, ridge, prior, steps)
            shortcut_checkpoints, shortcut_operations = shortcut_history(rows, ridge, prior, steps)
            alternative = terminal_view(rows, ridge, prior, endpoint, queries)
            assert endpoint == optimum and wire(alternative) == wire(view)
            assert iterative_operations > direct_operations
            assert nonzero == steps
            assert checkpoints == shortcut_checkpoints
            assert iterative_operations > shortcut_operations
            cases.append(dict(rows=count, gradient_steps=steps,
                              nonzero_gradient_steps=nonzero,
                              direct_scalar_operations=direct_operations,
                              iterative_scalar_operations=iterative_operations,
                              shortcut_checkpoint_scalar_operations=shortcut_operations,
                              operation_count_ratio=ratio(Q(iterative_operations, direct_operations)),
                              endpoint_sha256=digest(view),
                              checkpoints_sha256=digest([ratio(w) for w in checkpoints]),
                              identical_weight_checkpoints=True,
                              identical_terminal_view=True, exact_gradient_residual=[0, 1]))
    result = dict(schema="terminal-cost-identifiability-counterexample-v1",
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  cases=cases, exact_cases=len(cases), rational_queries_per_case=len(queries),
                  whole_function_equivalence="Identical scalar weight implies equality for every rational input, not only the listed challenges.",
                  checkpoint_scope="All weight checkpoints are also exactly reproducible by the closed-form recurrence; no attested execution history is present.",
                  conclusion="Endpoint equality and verified objective optimality do not identify which computation history or physical cost occurred.",
                  actual_neural_model_training=False, physical_cost_bound_proved=False,
                  deployed_protocol_exploit_claimed=False, useful_work_authorized=False,
                  consensus_credit_authorized=False)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    run()
