"""Post hoc conditioning diagnosis; does not select or retune either learner."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from independent_review import IndependentField
from replay_system_identification import panel_observations, metrics

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bp-result", type=Path, required=True)
    parser.add_argument("--lm-result", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    protocol_path = HERE / "system_identification_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    bp = json.loads(args.bp_result.read_text())
    parameters = {"teacher": protocol["teacher_theta"],
                  "initial_student": protocol["student_initial_theta"],
                  "adam_final": bp["student_final_theta"]}
    if args.lm_result:
        lm = json.loads(args.lm_result.read_text())
        parameters["lm_final"] = lm["student_final_theta"]
    teacher = np.asarray(protocol["teacher_theta"])
    field = IndependentField(HERE.parent / "reference/liquidity_field_table_v1.json", protocol["graph"], 4.)
    panel = protocol["panels"]["train"]
    target, _ = panel_observations(field, panel, teacher, protocol)
    scales = np.asarray(protocol["channel_scales"] * field.graph.shape[0])
    records = []
    for name, values in parameters.items():
        theta = np.asarray(values)
        observed, derivatives = panel_observations(field, panel, theta, protocol)
        physical_jacobian = (derivatives[..., :3] / scales[:, None]).reshape(-1, 3) / np.sqrt(observed.size)
        eta_unit, amp_unit = (theta[1] - .3) / .9, theta[2] / .00049
        raw_scales = np.array([.5 * (1 - (theta[0] / .5)**2),
                               .9 * eta_unit * (1 - eta_unit),
                               .00049 * amp_unit * (1 - amp_unit)])
        rows = {}
        for label, coordinate_scales in (("optimizer_raw", raw_scales),
                                           ("full_domain_normalized", np.array([1., .9, .00098]))):
            jacobian = physical_jacobian * coordinate_scales
            _, singular, vt = np.linalg.svd(jacobian, full_matrices=False)
            rows[label] = {"singular_values": singular.tolist(),
                           "largest_over_smallest": float(singular[0] / singular[-1]),
                           "weakest_right_direction": vt[-1].tolist(),
                           "smallest_observed_singular_value_positive": bool(singular[-1] > 0)}
        records.append({"name": name, "theta": theta.tolist(),
                        "parameter_absolute_error": np.abs(theta - teacher).tolist(),
                        "parameter_error_relative_to_teacher": ((theta - teacher) / teacher).tolist(),
                        "weight_times_amplitude": float(theta[0] * theta[2]),
                        "product_relative_to_teacher": float(theta[0] * theta[2] / (teacher[0] * teacher[2])),
                        "trajectory_metrics": metrics(observed, target, protocol),
                        "jacobian_diagnostics": rows})
    product = teacher[0] * teacher[2]
    curve = []
    for weight in (.25, .3, .36, .42, .48):
        theta = np.array([weight, teacher[1], product / weight])
        observed, _ = panel_observations(field, panel, theta, protocol)
        curve.append({"theta": theta.tolist(), "constant_weight_times_amplitude": float(product),
                      "metrics": metrics(observed, target, protocol)})
    report = {"schema": "hcsn-identification-conditioning-diagnosis-v1",
              "prespecified_training_gate_changed": False,
              "post_hoc_after_bp_result": True,
              "source_sha256": {"protocol": sha(protocol_path), "bp_result": sha(args.bp_result),
                                 "lm_result": sha(args.lm_result) if args.lm_result else None,
                                 "analysis_script": sha(__file__)},
              "records": records, "constant_product_diagnostic_curve": curve,
              "scope": "Local finite-dimensional Jacobian conditioning on the existing supervised training panel and a declared post hoc parameter curve. Positive numerical singular values are not a uniform rank proof; a weak direction is not exact/global nonidentifiability. These diagnostics were not used to select checkpoints, alter the data or tune LM."}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
