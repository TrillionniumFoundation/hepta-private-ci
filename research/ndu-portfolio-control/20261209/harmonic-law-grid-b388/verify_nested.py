"""Exhaustive finite-law checks for the prefix-tree confidence reader."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import sys

from nested_value import counts, f, log_upper, qualify, sqrt_up


def identity(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def specification():
    return dict(schema="hepta.harmonic-prefix-tree.v1", role="QUALIFICATION", branching=[2, 2],
                income=["1/8", "1/4"], beta=["1", "1"], terminal_inverse_bounds=["1/4", "1"],
                alpha="1/10", last_step_includes_complete_emission=True,
                total_bounded_kernel_is_an_assumption=True,
                bindings={name: identity(["finite-component", name]) for name in
                          ("model", "encoder", "input", "target", "preference", "kernel", "policy")})


def make_tree(world, spec):
    root_hash = identity("fixed-encoder-state")
    root = dict(bindings=spec["bindings"], depth=0, state_sha256=root_hash,
                status="complete_prefix", children=[])
    for i in range(2):
        prefix_bit = world[i]
        state = identity(["prefix", prefix_bit])
        child = dict(bindings=spec["bindings"], depth=1, state_sha256=state,
                     parent_state_sha256=root_hash, innovation_address=f"prefix-{i}",
                     status="complete_prefix", children=[])
        for j in range(2):
            leaf_bit = world[2 + 2 * i + j]
            value = F(1 + 2 * prefix_bit + leaf_bit, 4)
            leaf = dict(bindings=spec["bindings"], depth=2, state_sha256=identity([prefix_bit, leaf_bit]),
                        parent_state_sha256=state, innovation_address=f"prefix-{i}/leaf-{j}",
                        status="delivered", inverse_interval=[str(value)] * 2,
                        complete_media_sha256={name: identity([name, prefix_bit, leaf_bit]) for name in
                                               ("text", "audio", "image", "video")})
            child["children"].append(leaf)
        root["children"].append(child)
    return root


def planning(branching, alpha=F(1, 20)):
    income = [F(1, 16)] * 3
    bounds = [(F(0), F(0))] * 4
    bounds[-1] = F(1, 2), F(1)
    for depth in (2, 1, 0):
        bounds[depth] = tuple(f(z, income[depth], F(1)) for z in bounds[depth + 1])
    lip = [1 / (1 + income[t] * bounds[t + 1][0]) ** 2 for t in range(3)]
    work = counts(branching)
    total, scale, bias = F(0), F(1), F(0)
    for depth in range(1, 4):
        scale *= lip[depth - 1]
        total += scale ** 2 * (bounds[depth][1] - bounds[depth][0]) ** 2 / work["widths"][depth]
    for depth in (2, 1, 0):
        low, high = bounds[depth + 1]
        bias = lip[depth] * bias + income[depth] / (1 + income[depth] * low) ** 3 * (high - low) ** 2 / (4 * branching[depth])
    radius = sqrt_up(log_upper(4 / alpha) * total / 2)
    return dict(branching=branching, **work, inverse_concentration_radius_upper=str(radius),
                inverse_concentration_radius_float=float(radius), nested_bias_upper=str(bias),
                nested_bias_float=float(bias), unclipped_interval_width_upper_float=float(2 * radius + bias),
                complete_independent_path_core_comparator=3 * work["complete_outputs"],
                actual_neural_execution=False)


def run(output):
    spec = specification()
    true_child = (f(F(3, 8), F(1, 4), F(1)), f(F(7, 8), F(1, 4), F(1)))
    true_root = f(sum(true_child) / 2, F(1, 8), F(1))
    expected = F(0)
    covered, cases = 0, []
    for world in product(range(2), repeat=6):
        certificate = qualify(make_tree(world, spec), spec)
        point_lo, point_hi = map(F, certificate["nested_estimator_numerical_interval"])
        assert point_lo == point_hi
        lower, upper = map(F, certificate["root_inverse_interval"])
        covered += int(lower <= true_root <= upper)
        expected += point_lo / 64
        cases.append(dict(world=list(world), inverse=str(point_lo), interval=[str(lower), str(upper)]))
    bias = F(certificate["nested_downward_bias_upper"])
    assert 0 < true_root - expected <= bias
    assert F(covered, 64) >= 1 - F(spec["alpha"])
    bad = make_tree((0,) * 6, spec)
    bad["children"][1]["innovation_address"] = bad["children"][0]["innovation_address"]
    try:
        qualify(bad, spec)
    except ValueError as error:
        duplicate_error = str(error)
    else:
        raise AssertionError("Repeated innovation address was accepted")
    missing = make_tree((0,) * 6, spec)
    missing["children"][0]["children"].pop()
    try:
        qualify(missing, spec)
    except ValueError as error:
        incomplete_error = str(error)
    else:
        raise AssertionError("A missing conditional child was accepted")
    result = dict(passed=True, enumerated_independent_innovation_worlds=64,
                  specification=spec,
                  source_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                 for name in ("verify_nested.py", "nested_value.py")},
                  exact_true_inverse=str(true_root), exact_expected_nested_estimator=str(expected),
                  exact_downward_bias=str(true_root - expected), bound=str(bias),
                  exact_coverage=str(F(covered, 64)), declared_coverage_lower=str(1 - F(spec["alpha"])),
                  duplicate_address_rejected=duplicate_error, incomplete_tree_rejected=incomplete_error,
                  neural_paths=0, optimizer_updates=0, worlds=cases)
    budget = dict(scope="Planning bounds only, assuming a total bounded fixed-input kernel and all three incomes=1/16",
                  payoff_range=[1, 2], alpha="1/20",
                  examples=[planning(b) for b in ([8, 4, 4], [32, 4, 4], [128, 4, 4], [128, 8, 8], [512, 8, 8])],
                  gains_or_training_success_claimed=False)
    output = Path(output)
    output.mkdir(exist_ok=False)
    for name, value in (("PREFIX_COMPONENT_RESULT.json", result), ("PREFIX_SAMPLE_BUDGET.json", budget)):
        with (output / name).open("x") as handle:
            json.dump(value, handle, sort_keys=True, indent=2)
            handle.write("\n")
    print(json.dumps(dict(passed=True, worlds=64, exact_coverage=str(F(covered, 64)),
                         exact_downward_bias=str(true_root - expected))))


if __name__ == "__main__":
    run(sys.argv[1])
