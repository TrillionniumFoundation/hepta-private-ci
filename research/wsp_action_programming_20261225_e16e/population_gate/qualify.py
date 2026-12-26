import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import time
import numpy as np
from gate import PopulationGate
from intervals import MomentBounds, difference, empirical_bernstein_lower, fraction_interval, functional_bounds, require, square_root_upper, square_words


ROOT = Path(__file__).resolve().parent


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def save(path, value):
    with path.open("xb") as stream:
        stream.write(wire(value))


def checked(path, pin):
    raw = path.read_bytes()
    require(identity(raw) == {key: pin[key] for key in ("bytes", "sha256")}, "PINNED_INPUT")
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def exact_functional(pmf, threshold):
    return threshold + 20 * sum((mass * max(loss - threshold, 0) for loss, mass in pmf), Fraction())


def exact_moments(values):
    mean = sum(values, Fraction()) / len(values)
    variance = sum(((value - mean) ** 2 for value in values), Fraction()) / (len(values) - 1)
    return mean, variance


def exact_scalar(value):
    numerator_bits, denominator_bits = abs(value.numerator).bit_length(), value.denominator.bit_length()
    require(max(numerator_bits, denominator_bits) <= 2 ** 20, "RATIONAL_IDENTITY_SIZE")
    numerator = abs(value.numerator).to_bytes(max(1, (numerator_bits + 7) // 8), "big")
    denominator = value.denominator.to_bytes(max(1, (denominator_bits + 7) // 8), "big")
    raw = b"hepta.rational.binary.v1\0" + bytes([value.numerator < 0]) + len(numerator).to_bytes(8, "big") + numerator + len(denominator).to_bytes(8, "big") + denominator
    return dict(display=float(value), exact_rational_sha256=hashlib.sha256(raw).hexdigest(), exact_rational_encoding="hepta.rational.binary.v1", numerator_bits=numerator_bits, denominator_bits=denominator_bits)


def synthetic_checks():
    magnitudes = np.asarray([0, 1, 2 ** 32 - 1, 2 ** 32, 2 ** 32 + 1, 2 ** 39 - 1, 2 ** 39, 2 ** 40], dtype=np.uint64)
    low, high = square_words(magnitudes)
    for value, lower, upper in zip(magnitudes, low, high, strict=True):
        require((int(upper) << 64) + int(lower) == int(value) ** 2, "EXACT_SQUARE_WORDS")
    values = []
    complete, left, right = MomentBounds(7), MomentBounds(7), MomentBounds(7)
    for index in range(97):
        row = [Fraction((index * (column + 3)) % 211 - 105, (3, 7, 11, 19, 29, 37, 53)[column]) for column in range(7)]
        row[0] = Fraction(128 if index % 2 else -128)
        values.append(row)
        interval = np.asarray([fraction_interval(value) for value in row]).T
        complete.update(interval)
        (left if index < 48 else right).update(interval)
    left.merge(right)
    require(left.record() == complete.record(), "EXACT_SHARD_MERGE")
    mean_variance_checks = 0
    for column in range(7):
        exact_mean, exact_variance = exact_moments([row[column] for row in values])
        mean_lower, variance_upper = complete.scalar(column)
        require(mean_lower <= exact_mean and variance_upper >= exact_variance, "EXACT_MOMENT_ENCLOSURE")
        bound = empirical_bernstein_lower(mean_lower, variance_upper, Fraction(256), Fraction(131, 10), 97)
        residual = exact_mean - Fraction(7 * 256 * 131, 10 * 3 * 96) - bound
        require(residual >= 0 and residual ** 2 >= 2 * exact_variance * Fraction(131, 10) / 97, "BOUND_NO_GREATER_THAN_EXACT_FORMULA")
        mean_variance_checks += 1
    doubled = MomentBounds(1)
    doubled.update((np.asarray([128.0]), np.asarray([128.0])))
    for unused in range(20):
        doubled.merge(doubled)
    require(doubled.count == 2 ** 20 and doubled.scalar(0) == (Fraction(128), Fraction()), "MAXIMUM_COUNT_AND_CARRIES")
    roots = [Fraction(numerator, denominator) for numerator in (0, 1, 2, 19, 2 ** 100 + 1) for denominator in (1, 3, 97, 2 ** 119)]
    for value in roots:
        upper = square_root_upper(value)
        require(upper ** 2 >= value and (upper == 0 or (upper - Fraction(1, 2 ** 80)) ** 2 < value), "TIGHT_UPWARD_ROOT")
    tiny = Fraction(1, 2 ** 1100)
    fixtures = [((Fraction(-1), Fraction(1)),), ((Fraction(3), Fraction(1)),),
                ((Fraction(-1), Fraction(19, 20)), (Fraction(3), Fraction(1, 20))),
                ((Fraction(-1), tiny), (Fraction(3), 1 - tiny)),
                ((Fraction(1, 3), Fraction(2, 7)), (Fraction(19, 13), Fraction(5, 7))),
                ((Fraction(), Fraction()), (Fraction(1, 10), Fraction(1))),
                ((Fraction(1, 2 ** 1060), Fraction(1, 3)), (Fraction(-1, 2 ** 1060), Fraction(2, 3)))]
    thresholds = (Fraction(-1), Fraction(), Fraction(1, 3), Fraction(1, 3) - Fraction(1, 2 ** 80), Fraction(1, 3) + Fraction(1, 2 ** 80), Fraction(3))
    enclosures = 0
    for pmf in fixtures:
        lower, upper = functional_bounds(pmf, thresholds)
        for threshold, first, second in zip(thresholds, lower, upper, strict=True):
            exact = exact_functional(pmf, threshold)
            require(Fraction(float(first)) <= exact <= Fraction(float(second)), "FUNCTIONAL_EXACT_ENCLOSURE")
            enclosures += 1
    rejected = 0
    for function in (lambda: functional_bounds(((0, Fraction(1, 2)),), (0,)),
                     lambda: functional_bounds(((0, Fraction(-1)), (1, Fraction(2))), (0,)),
                     lambda: MomentBounds(0), lambda: square_words(np.asarray([2 ** 40 + 1], dtype=np.uint64)),
                     lambda: complete.update((np.full(7, np.nan), np.full(7, np.nan))),
                     lambda: doubled.update((np.zeros(1), np.zeros(1)))):
        try:
            function()
        except ValueError:
            rejected += 1
        else:
            raise ValueError("NEGATIVE_CASE_ACCEPTED")
    return dict(exact_square_cases=len(magnitudes), synthetic_observations=len(values), exact_mean_variance_bounds=mean_variance_checks,
                shard_merge_byte_equal=True, maximum_count=2 ** 20, exact_root_cases=len(roots), exact_functional_enclosures=enclosures,
                subnormal_inputs_included=True, rejected_invalid_cases=rejected)


def run(options, protocol, output):
    checkpoint, phases = time.process_time(), {}
    tests = synthetic_checks()
    phases["synthetic_numerical_qualification"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    design = options.design.resolve()
    checked(design / "PROTOCOL.json", protocol["design_protocol"])
    reference = checked(design / "run1/RESULT.public.json", protocol["design_result"])
    checked(design / "run1/SOURCE_GRIDS.public.json", protocol["design_grids"])
    saved = options.saved_evaluation.resolve()
    manifest = checked(saved / "ALL_PMFS.json", protocol["saved_manifest"])
    require(manifest["complete"] and len(manifest["records"]) == protocol["fixed_worlds"], "COMPLETE_PILOT")
    gate = PopulationGate(design)
    parsed, splits = [], []
    world_checks = 0
    for world_index, entry in enumerate(manifest["records"]):
        path = (saved / entry["file"]).resolve()
        require(path.is_relative_to(saved), "MEMBER_PATH")
        record = checked(path, entry)
        parsed_world = gate.parse(record)
        parsed.append(parsed_world)
        splits.append(record["split"])
        for cohort in ("pooled", record["split"]):
            interval = gate.world_bounds(cohort, parsed_world)
            gate.moments[cohort].update(interval)
            if world_index in protocol["selected_exact_world_indices"]:
                grid = gate.grid[cohort]
                block = len(grid) + 2
                selected_positions = sorted({0, 1, len(grid) // 2, len(grid) - 1})
                for group_index, (law, label, parent) in enumerate(gate.groups):
                    for position in selected_positions:
                        exact = exact_functional(parsed_world[law, parent]["pmf"], grid[position]) - exact_functional(parsed_world[law, label]["pmf"], gate.etas[cohort, law, label])
                        index = group_index * block + position
                        require(Fraction(float(interval[0][index])) <= exact <= Fraction(float(interval[1][index])), "ACTUAL_WORLD_ENCLOSURE")
                        world_checks += 1
    phases["streamed_saved_PMF_intervals_and_moments"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    exact_checks = []
    for row in reference["plans"]:
        if row["effect_fraction"] != 1.0:
            continue
        cohort, law, label, parent = (row[name] for name in ("cohort", "law", "label", "parent"))
        group_index = gate.groups.index((law, label, parent))
        position = row["risk_bottleneck_index"]
        threshold = gate.grid[cohort][position]
        values = [exact_functional(world[law, parent]["pmf"], threshold) - exact_functional(world[law, label]["pmf"], gate.etas[cohort, law, label]) for index, world in enumerate(parsed) if cohort == "pooled" or splits[index] == cohort]
        exact_mean, exact_variance = exact_moments(values)
        index = group_index * (len(gate.grid[cohort]) + 2) + position
        mean_lower, variance_upper = gate.moments[cohort].scalar(index)
        require(mean_lower <= exact_mean and variance_upper >= exact_variance, "FULL_COHORT_ENCLOSURE")
        exact_checks.append(dict(group_index=row["group_index"], cohort=cohort, count=len(values), exact_mean=exact_scalar(exact_mean), exact_variance=exact_scalar(exact_variance),
                                 mean_lower=str(mean_lower), variance_upper=str(variance_upper), mean_gap_display=float(exact_mean - mean_lower), variance_gap_display=float(variance_upper - exact_variance)))
    phases["full_cohort_exact_moment_checks"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    report = gate.report("exposed-pilot-qualification")
    save(output / "EXPOSED_PILOT_BOUND_DIAGNOSTIC.public.json", report)
    save(output / "MOMENT_INTERVALS.public.json", {cohort: gate.moments[cohort].record() for cohort in gate.cohorts})
    phases["all_coordinate_rational_bounds"] = time.process_time() - checkpoint
    return dict(completed=True, finite_checks=tests, exact_actual_world_functional_checks=world_checks, exact_full_cohort_checks=exact_checks,
                interval_coordinate_count=12120, observations=report["counts"], phase_CPU_seconds=phases,
                exposed_pilot_groups_with_all_lower_bounds_positive=sum(entry["finite_sample_inequalities_pass"] for entry in report["summaries"]),
                diagnostic_bounds=identity((output / "EXPOSED_PILOT_BOUND_DIAGNOSTIC.public.json").read_bytes()), integer_moments=identity((output / "MOMENT_INTERVALS.public.json").read_bytes()),
                current_population_qualification=False, future_sampling_executed=False, new_worlds=0, new_Actor_calls=0, new_policy_PMFS=0,
                new_entropy=0, new_training_steps=0, production_adoption=False, primary_family_96_unchanged=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--saved-evaluation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    output = options.output.resolve()
    require(output.is_relative_to(ROOT), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    sources = {name: (ROOT / name).read_bytes() for name in ("intervals.py", "gate.py", "qualify.py", "PROTOCOL.json", "DESIGN.zh.md")}
    save(output / "SOURCE_FREEZE.json", dict(source_pins={name: identity(raw) for name, raw in sources.items()}, before_PMF_access=True, design_protocol=protocol["design_protocol"], design_result=protocol["design_result"], design_grids=protocol["design_grids"], saved_manifest=protocol["saved_manifest"]))
    with (output / "SOURCE_SNAPSHOT.json.gz").open("xb") as stream:
        stream.write(gzip.compress(wire({name: raw.decode() for name, raw in sources.items()}), mtime=0))
    def exceeded(signum, frame):
        raise RuntimeError("RESOURCE_LIMIT")
    signal.signal(signal.SIGALRM, exceeded)
    signal.signal(signal.SIGXCPU, exceeded)
    signal.alarm(protocol["wall_limit_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_limit_seconds"], protocol["CPU_limit_seconds"] + 2))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    result = dict(completed=False)
    try:
        result = run(options, protocol, output)
        require(all((ROOT / name).read_bytes() == raw for name, raw in sources.items()), "SOURCE_CHANGED")
    except Exception as error:
        result.update(completed=False, error_type=type(error).__name__, error_code=str(error))
    finally:
        signal.alarm(0)
        result.update(CPU_seconds=time.process_time() - cpu_started, wall_seconds=time.monotonic() - started, source_freeze=identity((output / "SOURCE_FREEZE.json").read_bytes()), command_exit=0 if result["completed"] else 1)
        save(output / "RESULT.public.json", result)
        with (ROOT / "ATTEMPTS.public.jsonl").open("ab") as stream:
            stream.write(wire(dict(run=output.name, completed=result["completed"], CPU_seconds=result["CPU_seconds"], wall_seconds=result["wall_seconds"], error=result.get("error_code"), source_freeze=result["source_freeze"])))
    print(json.dumps({key: result.get(key) for key in ("completed", "error_code", "CPU_seconds", "wall_seconds", "exposed_pilot_groups_with_all_lower_bounds_positive")}, sort_keys=True))
    return result["command_exit"]


if __name__ == "__main__":
    raise SystemExit(main())
