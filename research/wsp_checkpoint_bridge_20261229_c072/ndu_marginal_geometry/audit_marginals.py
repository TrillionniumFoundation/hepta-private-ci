"""Exact postprocessing of eight already published final NDU evaluations."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_decimal": format(float(value), ".17g")}


def enclosure(low, high):
    require(low <= high, "ordered exact interval")
    return {"lower": record(low), "upper": record(high)}


def root_interval(value):
    require(value >= 0, "nonnegative square root")
    numerator = math.isqrt((value.numerator << 256) // value.denominator)
    low = Fraction(numerator, 1 << 128)
    high = low if low * low == value else Fraction(numerator + 1, 1 << 128)
    require(low * low <= value <= high * high, "exact integer square-root enclosure")
    return low, high


def multiplier_interval(difference, beta, scale):
    values = [1 - beta * difference / endpoint for endpoint in scale]
    return min(values), max(values)


def summarize(value):
    common = value["common_ndu_objective"]
    require(value["heldout_kind"] == "development_heldout"
            and value["used_for_step_selection"] is False and value["phase"] == "final",
            "fixed already exposed final development evaluation")
    require(common["atoms"] == 128 and common["beta"] == .1
            and common["fixed_task_probability_image"] == common["fixed_task_probability_speech"] == .5,
            "fixed common NDU profile")
    source_y = value["content"]["continuation"]
    require(len(source_y) == 128 and all(type(x) is float and math.isfinite(x) for x in source_y),
            "128 finite binary64 continuations")
    for kind, offset in (("image", 0), ("speech", 64)):
        losses = value["content"][kind]["per_example_mse"]
        require(len(losses) == 64, "fixed per-modality losses")
        for i, loss in enumerate(losses):
            expected = -.25 - loss if kind == "image" else -.25 - .5 * loss
            require(source_y[offset + i] == expected, "original loss-to-continuation mapping")
    y = [Fraction.from_float(x) for x in source_y]
    require(all(Fraction(-9, 4) <= x <= Fraction(-1, 4) for x in y), "source terminal support")
    beta = Fraction(1, 10)
    mean = sum(y) / 128
    variance = sum((x - mean) ** 2 for x in y) / 128
    scale = root_interval(1 + variance)
    all_weights = [multiplier_interval(x - mean, beta, scale) for x in y]
    require(all(low > 0 for low, _ in all_weights), "positive marginal coefficients in these records")
    penalty = (beta * (scale[0] - 1), beta * (scale[1] - 1))
    result = {
        "label": value["label"], "generation": value["generation"],
        "exact_data_mean": record(mean), "exact_data_variance": record(variance),
        "sqrt_one_plus_variance": enclosure(*scale),
        "F_risk_penalty": enclosure(*penalty),
        "same_Y_root_mean_minus_risk_bound": enclosure(penalty[0] / Fraction(41, 40),
                                                       penalty[1] / Fraction(203, 200)),
        "all_atoms_min_multiplier": enclosure(min(x[0] for x in all_weights), min(x[1] for x in all_weights)),
        "all_atoms_max_multiplier": enclosure(max(x[0] for x in all_weights), max(x[1] for x in all_weights)),
        "source_F64_mean_minus_exact_mean": record(Fraction.from_float(common["mean"]) - mean),
        "source_F64_variance_minus_exact_variance": record(Fraction.from_float(common["variance"]) - variance),
        "source_F64_beta_minus_exact_one_tenth": record(Fraction.from_float(common["beta"]) - beta),
        "modalities": {},
    }
    for kind, offset in (("image", 0), ("speech", 64)):
        values = y[offset:offset + 64]
        modal_mean = sum(values) / 64
        shared = multiplier_interval(modal_mean - mean, beta, scale)
        radius = max(abs(x - modal_mean) for x in values)
        residual = (beta * radius / scale[1], beta * radius / scale[0])
        result["modalities"][kind] = {
            "mean": record(modal_mean), "shared_multiplier": enclosure(*shared),
            "sum_of_F_marginals_in_modality": enclosure(shared[0] / 2, shared[1] / 2),
            "maximum_within_modality_multiplier_residual": enclosure(*residual),
            "parameter_gradient_cancellation_factor_measured": False,
        }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol_path = root / "PROTOCOL.json"
    require(digest(protocol_path)["sha256"] == args.protocol_sha256, "fixed protocol")
    protocol = json.loads(protocol_path.read_text())
    output = root / "qualification"
    require(not output.exists(), "new fixed result directory")
    output.mkdir()
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024,) * 2)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 10:
        os.nice(10 - os.getpriority(os.PRIO_PROCESS, 0))
    signal.alarm(30)
    started, cpu = time.monotonic(), time.process_time()
    before = {name: digest(root / name) for name in protocol["input_files"]}
    require(before == protocol["input_files"], "all frozen public inputs")
    records = [summarize(json.loads((root / name).read_text())) for name in protocol["evaluations"]]
    require(len(records) == 8 and len({r["label"] for r in records}) == 8, "complete fixed matrix")
    after = {name: digest(root / name) for name in protocol["input_files"]}
    require(before == after and digest(protocol_path)["sha256"] == args.protocol_sha256, "unchanged inputs")
    result = {"schema": "hepta.ndu.marginal-geometry-result.v1", "status": "COMPLETED_EXACT_METADATA_AUDIT",
              "protocol_sha256": args.protocol_sha256, "records": records,
              "identities_before": before, "identities_after": after,
              "exact_nominal_beta": record(Fraction(1, 10)), "square_root_fractional_bits": 128,
              "new_model_calls": 0, "new_backwards": 0, "new_root_solves": 0,
              "new_candidates": 0, "new_input_data": 0, "parameter_directions_computed": False,
              "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu,
              "maximum_RSS_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    with (output / "RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    signal.alarm(0)
    print(json.dumps({"status": result["status"], "records": len(records), "result": digest(output / "RESULT.json")}))


if __name__ == "__main__":
    main()
