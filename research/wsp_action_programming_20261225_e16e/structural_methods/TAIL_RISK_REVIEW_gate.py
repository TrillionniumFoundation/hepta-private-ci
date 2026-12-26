import argparse
import ast
from fractions import Fraction
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import types
from unittest.mock import patch

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def root_upper(value):
    scaled = value.numerator << 160
    root = math.isqrt(scaled // value.denominator)
    root += root * root * value.denominator < scaled
    return Fraction(root, 1 << 80)


def functional(pmf, threshold):
    return threshold + 20 * sum((mass * max(loss - threshold, 0) for loss, mass in pmf), Fraction())


def core_checks(core):
    tiny = Fraction(1, 1 << 1120)
    thresholds = (Fraction(-1), -tiny, Fraction(), tiny, Fraction(1, 3) - Fraction(1, 1 << 120), Fraction(1, 3), Fraction(1, 3) + Fraction(1, 1 << 120), Fraction(1), Fraction(41, 20), Fraction(3))
    fixtures = [((Fraction(-1), Fraction(1)),), ((Fraction(3), Fraction(1)),),
                ((Fraction(1, 3), Fraction(1)),), ((Fraction(-1), tiny), (Fraction(3), 1 - tiny)),
                ((-Fraction(1, 1 << 1050), Fraction(2, 3)), (Fraction(1, 1 << 1050), Fraction(1, 3))),
                ((Fraction(-1, 3), Fraction(6, 23)), (Fraction(19, 17), Fraction(7, 23)), (Fraction(3), Fraction(10, 23))),
                ((Fraction(), Fraction()), (Fraction(3, 7), Fraction(1))),
                ((Fraction(-1), Fraction(19, 20)), (Fraction(3), Fraction(1, 20)))]
    interval_results = []
    enclosure_checks = pair_checks = 0
    for pmf in fixtures:
        bounds = core.functional_bounds(pmf, thresholds)
        for position, threshold in enumerate(thresholds):
            exact = functional(pmf, threshold)
            assert Fraction(float(bounds[0][position])) <= exact <= Fraction(float(bounds[1][position]))
            enclosure_checks += 1
        interval_results.append(bounds)
    for first in range(len(fixtures)):
        second = (first + 3) % len(fixtures)
        bounds = core.difference(interval_results[first], interval_results[second])
        for position, threshold in enumerate(thresholds):
            exact = functional(fixtures[first], threshold) - functional(fixtures[second], threshold)
            assert Fraction(float(bounds[0][position])) <= exact <= Fraction(float(bounds[1][position]))
            pair_checks += 1
    magnitudes = sorted({0, 1, (1 << 32) - 1, 1 << 32, (1 << 32) + 1, (1 << 39) - 1, 1 << 39, 1 << 40} | {((index * 104729 + 4294967291) * 65537) % (1 << 40) for index in range(129)})
    lows, highs = core.square_words(numpy.asarray(magnitudes, dtype=numpy.uint64))
    assert all((int(high) << 64) + int(low) == magnitude ** 2 for magnitude, low, high in zip(magnitudes, lows, highs, strict=True))
    scale = 1 << 32
    base_values = (Fraction(128), Fraction(-128), Fraction((1 << 39) - 1, scale), -Fraction((1 << 39) - 1, scale), Fraction(1, 3), -Fraction(1, 3), Fraction(1, 1 << 90), -Fraction(1, 1 << 90), (Fraction(1 << 39) - Fraction(1, 3)) / scale, -(Fraction(1 << 39) - Fraction(1, 3)) / scale, Fraction(), Fraction(1, 7), -Fraction(1, 11), Fraction(3, 5), -Fraction(17, 19), Fraction(2, 23))
    complete, first_shard, second_shard = (core.MomentBounds(6) for unused in range(3))
    values = []
    lower_words, upper_words, square_words = [0] * 6, [0] * 6, [0] * 6
    for row_index in range(16):
        row = [base_values[(row_index + column * 3) % len(base_values)] for column in range(6)]
        values.append(row)
        bounds = numpy.asarray([core.fraction_interval(value) for value in row]).T
        complete.update(bounds)
        (first_shard if row_index < 5 else second_shard).update(bounds)
        for column in range(6):
            low = math.floor(Fraction(float(bounds[0][column])) * scale)
            high = math.ceil(Fraction(float(bounds[1][column])) * scale)
            lower_words[column] += low
            upper_words[column] += high
            square_words[column] += max(low ** 2, high ** 2)
    first_shard.merge(second_shard)
    assert first_shard.record() == complete.record()
    multiplier = 1
    for unused in range(16):
        complete.merge(complete)
        multiplier *= 2
    assert complete.count == 1 << 20
    record = complete.record()
    for column in range(6):
        assert record["lower_sum"][column] == multiplier * lower_words[column]
        assert record["upper_sum"][column] == multiplier * upper_words[column]
        assert (record["square_high"][column] << 64) + record["square_low"][column] == multiplier * square_words[column]
        exact_sum = multiplier * sum((row[column] for row in values), Fraction())
        exact_squares = multiplier * sum((row[column] ** 2 for row in values), Fraction())
        exact_mean = exact_sum / complete.count
        exact_variance = (complete.count * exact_squares - exact_sum ** 2) / (complete.count * (complete.count - 1))
        mean_lower, variance_upper = complete.scalar(column)
        assert mean_lower <= exact_mean and variance_upper >= exact_variance
        bound = core.empirical_bernstein_lower(mean_lower, variance_upper, Fraction(256), Fraction(131, 10), complete.count)
        remainder = exact_mean - Fraction(7 * 256 * 131, 30 * (complete.count - 1)) - bound
        assert remainder >= 0 and remainder ** 2 >= 2 * exact_variance * Fraction(131, 10) / complete.count
    before = complete.record()
    rejected = 0
    for operation in (lambda: complete.update((numpy.zeros(6), numpy.zeros(6))), lambda: complete.merge(first_shard)):
        try:
            operation()
        except ValueError:
            rejected += 1
        assert complete.record() == before
    assert rejected == 2
    roots = [Fraction(), Fraction(1, 49), Fraction(7, 3), Fraction(1, 1 << 1000), Fraction((1 << 120) + 7, 137)]
    for value in roots:
        actual = core.square_root_upper(value)
        assert actual == root_upper(value) and actual ** 2 >= value
        assert actual == 0 or (actual - Fraction(1, 1 << 80)) ** 2 < value
    return {"exact_functional_enclosures": enclosure_checks, "exact_difference_enclosures": pair_checks,
            "square_limb_cases": len(magnitudes), "synthetic_base_rows": 16, "dimensions": 6,
            "arithmetic_repeat_count": complete.count, "shard_merge_exact": True,
            "all_limbs_and_signed_sums_equal_python_integers": True, "max_count_failures_leave_state_unchanged": rejected,
            "exact_root_cases": len(roots), "statistical_independence_not_claimed_for_arithmetic_repeats": True}


def run(options):
    result_raw = (options.source / "run2/RESULT.public.json").read_bytes()
    assert identity(result_raw)["sha256"] == "775b03ea47c2a4c3d564e0238884e46b810b8ca7d50cd1352f92cd034e292554"
    result = json.loads(result_raw)
    freeze_raw = (options.source / "run2/SOURCE_FREEZE.json").read_bytes()
    assert identity(freeze_raw) == result["source_freeze"]
    freeze = json.loads(freeze_raw)
    snapshot = json.loads(gzip.decompress((options.source / "run2/SOURCE_SNAPSHOT.json.gz").read_bytes()))
    assert all(identity(snapshot[name].encode()) == pin for name, pin in freeze["source_pins"].items())
    previous = json.loads(gzip.decompress((options.source / "run1/SOURCE_SNAPSHOT.json.gz").read_bytes()))
    changed = [name for name in snapshot if snapshot[name] != previous[name]]
    assert changed == ["qualify.py"] and "set_int_max_str_digits" not in snapshot["qualify.py"]
    old_definitions = {getattr(node, "name", str(index)): ast.dump(node, include_attributes=False) for index, node in enumerate(ast.parse(previous["qualify.py"]).body)}
    new_definitions = {getattr(node, "name", str(index)): ast.dump(node, include_attributes=False) for index, node in enumerate(ast.parse(snapshot["qualify.py"]).body)}
    assert [name for name in old_definitions if old_definitions[name] != new_definitions[name]] == ["exact_scalar"]
    core = types.ModuleType("independent_population_intervals")
    exec(compile(snapshot["intervals.py"], "pinned_run2_intervals.py", "exec"), core.__dict__)
    gate_module = types.ModuleType("independent_population_gate")
    with patch.dict(sys.modules, {"intervals": core}):
        exec(compile(snapshot["gate.py"], "pinned_run2_gate.py", "exec"), gate_module.__dict__)
    tests = core_checks(core)
    design_files = {"PROTOCOL.json": "design_protocol", "run1/RESULT.public.json": "design_result", "run1/SOURCE_GRIDS.public.json": "design_grids"}
    design_raw = {name: (options.design / name).read_bytes() for name in design_files}
    assert all(identity(payload) == freeze[design_files[name]] for name, payload in design_raw.items())
    design = json.loads(design_raw["PROTOCOL.json"])
    reference = json.loads(design_raw["run1/RESULT.public.json"])
    grids = json.loads(design_raw["run1/SOURCE_GRIDS.public.json"])
    moments_raw = (options.source / "run2/MOMENT_INTERVALS.public.json").read_bytes()
    diagnostic_raw = (options.source / "run2/EXPOSED_PILOT_BOUND_DIAGNOSTIC.public.json").read_bytes()
    assert identity(moments_raw) == result["integer_moments"] and identity(diagnostic_raw) == result["diagnostic_bounds"]
    moments, diagnostic = json.loads(moments_raw), json.loads(diagnostic_raw)
    upper_losses = {cohort: Fraction(reference["bounds"][cohort]["loss_upper"]) for cohort in ("iid", "ood")}
    upper_losses["pooled"] = max(upper_losses.values())
    etas = {(row["cohort"], row["law"], row["label"]): Fraction(row["eta"]) for row in reference["thresholds"]}
    logarithm, penalty = Fraction(design["log_upper"]), Fraction(design["grid_penalty"])
    reconstructed = []
    coordinate_checks = 0
    for cohort in ("pooled", "iid", "ood"):
        data = moments[cohort]
        count, scale = data["count"], data["scale"]
        assert count == (512 if cohort == "pooled" else 256) and scale == 1 << 32
        grid = list(map(Fraction, grids[cohort]["thresholds"]))
        block = len(grid) + 2
        assert all(len(data[key]) == 8 * block for key in ("lower_sum", "upper_sum", "square_low", "square_high"))
        for group_index, (law, label, parent) in enumerate(itertools_product_groups()):
            bounds = []
            eta = etas[cohort, law, label]
            widths = [20 * (max(upper_losses[cohort] - threshold, 0) + max(upper_losses[cohort] - eta, 0)) for threshold in grid] + [2 * (upper_losses[cohort] + 1), Fraction(12)]
            for offset, width in enumerate(widths):
                index = group_index * block + offset
                lower, upper = data["lower_sum"][index], data["upper_sum"][index]
                low, high = data["square_low"][index], data["square_high"][index]
                assert -count * (1 << 39) <= lower <= upper <= count * (1 << 39)
                assert 0 <= low < 1 << 64 and 0 <= high < 1 << 64
                squares = high * (1 << 64) + low
                assert squares <= count * (1 << 78)
                minimum_square = 0 if lower <= 0 <= upper else min(abs(lower), abs(upper)) ** 2
                variance_upper = Fraction(count * squares - minimum_square, count * (count - 1) * scale * scale)
                assert variance_upper >= 0
                mean_lower = Fraction(lower, count * scale)
                bound = mean_lower - root_upper(2 * variance_upper * logarithm / count) - 7 * width * logarithm / (3 * (count - 1))
                bounds.append(bound)
                coordinate_checks += 1
            minimum_index = min(range(len(grid)), key=bounds.__getitem__)
            values = {"mean": bounds[-2], "calls": bounds[-1], "risk": bounds[minimum_index] - penalty}
            values["J"] = values["mean"] + values["risk"] / 4 + values["calls"] / 100
            saved = next(row for row in diagnostic["summaries"] if (row["cohort"], row["law"], row["label"], row["parent"]) == (cohort, law, label, parent))
            assert all(value == Fraction(saved["lower_bounds"][name]["exact"]) for name, value in values.items())
            assert Fraction(saved["risk_bottleneck_eta"]) == grid[minimum_index]
            passed = all(values[name] >= 0 for name in ("mean", "risk", "calls")) and values["J"] > 0
            assert passed == saved["finite_sample_inequalities_pass"]
            reconstructed.append(passed)
    assert coordinate_checks == 12120 and not any(reconstructed)
    assert diagnostic["evidence_scope"] == "exposed-pilot-qualification" and diagnostic["current_population_qualification"] is False
    gate = gate_module.PopulationGate(options.design)
    for cohort, data in moments.items():
        moment = gate.moments[cohort]
        moment.count = data["count"]
        for field in ("lower_sum", "upper_sum", "square_low", "square_high"):
            setattr(moment, field, numpy.asarray(data[field], dtype=numpy.int64 if field.endswith("sum") else numpy.uint64))
    prospective = gate.report("prospective-fixed-sample-conditional-bound")
    flag = prospective["current_population_qualification"]
    assert isinstance(flag, str) and bool(flag) and not any(row["finite_sample_inequalities_pass"] for row in prospective["summaries"])
    modified_grids = {cohort: dict(record, thresholds=["3"] * len(record["thresholds"])) for cohort, record in grids.items()}
    replacements = {"memory-design/" + name: payload for name, payload in design_raw.items()}
    replacements["memory-design/run1/SOURCE_GRIDS.public.json"] = json.dumps(modified_grids).encode()
    with patch.object(Path, "read_bytes", lambda path: replacements[path.as_posix()]):
        modified = gate_module.PopulationGate("memory-design")
    assert all(set(grid) == {Fraction(3)} for grid in modified.grid.values())
    return {"completed": True, "result": identity(result_raw), "source_pins": freeze["source_pins"],
            "review_source": identity(Path(__file__).read_bytes()), "core_checks": tests,
            "integer_moments": identity(moments_raw), "diagnostic": identity(diagnostic_raw),
            "exact_coordinate_bounds_reconstructed": coordinate_checks, "exact_group_summaries_matched": 24,
            "passing_exposed_groups": sum(reconstructed), "statistical_counts": diagnostic["counts"],
            "overflow_limits": {"absolute_Q32_word": "2^39", "absolute_signed_sum": "2^59", "square_sum": "2^98"},
            "run1_run2_changed_file": changed, "changed_definition": "exact_scalar", "global_integer_limit_unchanged": True,
            "API_findings": {"constructor_accepts_unpinned_same_size_grid": True,
                             "prospective_flag_type": type(flag).__name__, "prospective_flag_truthy": bool(flag),
                             "prospective_flag_value": flag, "scope_probe_is_not_new_prospective_evidence": True},
            "qualification_actual_PMF_checks_not_reexecuted": {"world_functionals": 512, "full_cohort_moments": 24},
            "new_scientific_worlds": 0, "actual_PMFS_read_or_recomputed": 0, "Actor_calls": 0,
            "current_population_qualification": False, "original_pipeline_executed": False,
            "source_mutations": 0}


def itertools_product_groups():
    return ((law, label, parent) for law in ("learned", "independent")
            for label in ("teacher_occupancy_direct__budget_bias", "teacher_occupancy_adam__budget_bias")
            for parent in ("e6", "zero159"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--design", type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    started_cpu = time.process_time()
    try:
        result = run(options)
    except Exception as error:
        trace = error.__traceback__
        while trace.tb_next is not None:
            trace = trace.tb_next
        result = {"completed": False, "error_type": type(error).__name__, "error": str(error), "error_line": trace.tb_lineno}
    result["CPU_seconds"] = time.process_time() - started_cpu
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
