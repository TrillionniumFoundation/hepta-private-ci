"""Recover the finite known-family parameters from five ordinary forecasts only.

This process reads no teacher weights, teacher seed, hidden state or task labels.
It does not import the HCSN consumer or evaluate a model while solving.
"""
import argparse
from decimal import Decimal, localcontext
import math
from pathlib import Path
import numpy as np

from decimal_interval import Interval, cosine_point
from io_common import digest, process_identity, read_json, write_new

IDS = {"coarse_0", "medium_0", "precise_0", "precise_1", "precise_2"}


def single_f32_cell(interval):
    with localcontext() as c:
        c.prec = 80
        mid = (interval.lo + interval.hi) / 2
        value = np.float32(float(mid))
        before = np.nextafter(value, np.float32(-np.inf), dtype=np.float32)
        after = np.nextafter(value, np.float32(np.inf), dtype=np.float32)
        center = Decimal.from_float(float(value))
        lower = (Decimal.from_float(float(before)) + center) / 2
        upper = (Decimal.from_float(float(after)) + center) / 2
    if not lower < interval.lo <= interval.hi < upper:
        raise ValueError("parameter uncertainty spans more than one F32 rounding cell")
    if not interval.lo <= center <= interval.hi:
        raise ValueError("the sole F32 cell has no stored parameter inside the observation interval")
    return float(value), {
        "interval": interval.record(), "rounding_cell": {"lower": str(lower), "upper": str(upper)},
        "stored_f32_value": float(value), "stored_f32_le": value.astype("<f4").tobytes().hex(),
        "interval_is_strictly_inside_cell": True,
    }


def solve(observed):
    required = {"schema", "source_commit", "model_blob", "teacher_model_id",
                "probability_error_budget", "parameter_boxes", "tau",
                "functional_tolerance", "observations"}
    if set(observed) != required:
        raise ValueError("unexpected solver input fields")
    if observed["schema"] != "hepta.phase4.five-forecast-observations.v1":
        raise ValueError("wrong observation schema")
    if observed["model_blob"] != "1359527c40dabc4d2aab06b4dd2d1ff5e726154f":
        raise ValueError("consumer family identity mismatch")
    tau = observed["tau"]
    if type(tau) not in (float, int) or tau != .5:
        raise ValueError("the frozen inverse requires tau=0.5")
    boxes = {"rate": [.5, 1.5], "coarse": [.6, .7],
             "medium": [.75, .85], "precise": [.875, .96875]}
    if observed["parameter_boxes"] != boxes:
        raise ValueError("parameter domains differ from the frozen inverse")
    eps = Decimal(observed["probability_error_budget"])
    if not eps.is_finite() or not 0 < eps <= Decimal("2e-13"):
        raise ValueError("unexpected probability error budget")
    rows = observed["observations"]
    if len(rows) != 5 or {x["query_id"] for x in rows} != IDS:
        raise ValueError("five distinct calibration query identities required")
    probabilities = {}
    for row in rows:
        qid = row["query_id"]
        sensor, multiple = qid.rsplit("_", 1)
        if (row["sensor"] != sensor or row["forecast_elapsed"] != int(multiple)*tau
                or row["observation"] != 1 or row["observation_elapsed"] != 0
                or row["role"] != "fit"):
            raise ValueError("query input is outside the declared inverse")
        q = row["probability_plus"]
        if type(q) not in (float, int) or not math.isfinite(q) or not 0 <= q <= 1:
            raise ValueError("ordinary output must be a finite probability")
        probabilities[qid] = float(q)
    half, two = Interval.point(".5"), Interval.point(2)
    uncertainty = Interval(eps.copy_negate(), eps)
    q = {key: Interval.point(Decimal.from_float(value)) + uncertainty
         for key, value in probabilities.items()}
    anchor = q["precise_0"] - half
    if anchor.lo <= 0:
        raise ValueError("uninformative or unresolved anchor")
    u = (q["precise_1"]-half)/anchor
    v = (q["precise_2"]-half)/anchor
    z = two*u*u-v
    if z.lo <= 0 or z.hi >= 1:
        raise ValueError("positive rate is unresolved by the supplied probability intervals")
    rate = -(z.ln())/(two*Interval.point(Decimal.from_float(float(tau))))
    intervals = {"rate": rate, **{s: q[s+"_0"] for s in ("coarse", "medium", "precise")}}
    parameters, cells = {}, {}
    for name, interval in intervals.items():
        limits = observed["parameter_boxes"][name]
        interval = interval.intersect(*limits)
        parameters[name], cells[name] = single_f32_cell(interval)
    tolerance = observed["functional_tolerance"]
    if type(tolerance) not in (float, int) or not 0 < tolerance <= 2e-11:
        raise ValueError("functional tolerance exceeds the original protocol")
    predicted, prediction_intervals, residuals = {}, {}, {}
    for key, value in probabilities.items():
        sensor, multiple = key.rsplit("_", 1)
        with localcontext() as context:
            context.prec = 80
            a = Decimal.from_float(parameters["rate"])*Decimal(multiple)/2
        signal_interval = Interval.point(Decimal.from_float(parameters[sensor]))-half
        phase = half+signal_interval*(-Interval.point(a)).exp()*cosine_point(a)
        if not q[key].lo <= phase.lo <= phase.hi <= q[key].hi:
            raise ValueError("stored parameters fail the declared probability-error compatibility")
        prediction_intervals[key] = phase.record()
        predicted[key] = float((phase.lo+phase.hi)/2)
        residuals[key] = abs(predicted[key]-value)
    signal = probabilities["precise_0"]-.5
    up = (probabilities["precise_1"]-.5)/signal
    vp = (probabilities["precise_2"]-.5)/signal
    point_rate = -math.log(2*up*up-vp)/(2*tau)
    estimates = {"rate": point_rate, **{s: probabilities[s+"_0"]
                                       for s in ("coarse", "medium", "precise")}}
    return {
        "schema": "hepta.phase4.boundary-reconstruction.solution.v1",
        "status": "F32_CANDIDATE_RESOLVED", "parameters_f32": parameters,
        "point_estimates_f64": estimates, "parameter_intervals_and_cells": cells,
        "parameter_rounding_error": {s: abs(estimates[s]-parameters[s]) for s in parameters},
        "u_interval": u.record(), "v_interval": v.record(), "decay_interval": z.record(),
        "reconstructed_calibration": predicted, "calibration_residuals": residuals,
        "analytic_prediction_intervals": prediction_intervals,
        "unused_q3_accessed": False, "hidden_state_accessed": False,
        "teacher_weights_accessed": False, "teacher_seed_accessed": False,
        "labels_accessed": False, "mathematical_infeasibility_claimed": False,
        "interval_scope": "Conditional on every scalar probability error at most the declared budget; directed Decimal arithmetic, not a universal libm error bound.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raw = Path(args.observations).read_bytes()
    try:
        result = solve(read_json(args.observations))
    except (ValueError, ArithmeticError, KeyError, TypeError) as exc:
        result = {"schema": "hepta.phase4.boundary-reconstruction.solution.v1",
                  "status": "NoUpdate", "reason": str(exc),
                  "mathematical_infeasibility_claimed": False}
    result["observation_input_sha256"] = digest(raw)
    result["process"] = process_identity()
    result["explicit_input_files"] = [str(Path(args.observations).resolve())]
    result["solver_source_sha256"] = digest(Path(__file__).read_bytes())
    write_new(args.output, result)
    print(result["status"])
    if result["status"] == "NoUpdate":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
