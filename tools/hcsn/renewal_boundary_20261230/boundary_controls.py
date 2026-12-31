"""Static-boundary chain controls; no scientific computation runs on import.

For x=log(Vreset)-log(B), every readout O has O_B=-O_x/B,
O_Vreset=O_x/Vreset and B*O_B+Vreset*O_Vreset=0 in real arithmetic.
Only a fixed boundary within one window is tested. No R11 implicit root,
learned moving boundary, event-history feedback, or training is asserted.
"""

import math

import torch

from . import operator, reference


PARAMETER_ORDER = ("B", "Vreset", "mu", "sigma", "r", "T")
OUTPUTS = ("expected_count", "event_rate", "first_spike_probability")
REF_OUTPUTS = ("M", "j", "F1")
REF_GRADS = ("gradient", "j_gradient", "F1_gradient")
CASES = (
    ("boundary_zero_drift", (64., 128., 0., .75, .25, 2.)),
    ("boundary_negative_drift", (32., 64., -.5, .75, .25, 2.)),
    ("boundary_positive_drift", (64., 96., .5, .75, .25, 2.)),
)
REJECTIONS = (
    ("boundary_B_zero", (0., 128., 0., .75, .25, 2.)),
    ("boundary_Vreset_zero", (64., 0., 0., .75, .25, 2.)),
    ("boundary_ratio_below_domain", (64., 64., 0., .75, .25, 2.)),
    ("boundary_ratio_above_domain", (1., 16., 0., .75, .25, 2.)),
)
EXPECTED_COUNT_DELTAS = {
    "boundary_renewal_calls": 7, "boundary_renewal_completed": 3,
    "torch_renewal_calls": 5, "torch_renewal_completed": 3,
    "torch_log_ndtr_calls": 3, "torch_log_ndtr_completed": 3,
    "autograd_calls": 9, "autograd_completed": 9,
    "reference_renewal_calls": 3, "reference_renewal_completed": 3,
    "reference_first_passage_calls": 195,
    "reference_first_passage_completed": 195,
}
EXPECTED_CHECKS = 99


def _scaled(left, right):
    if not math.isfinite(left) or not math.isfinite(right):
        return math.inf
    return abs(left-right) / max(1., abs(left), abs(right))


def _case(name, values, row, check, protocol):
    parameters = torch.tensor(values, dtype=torch.float64, requires_grad=True)
    result = operator.boundary_renewal(parameters)
    graph = all(result[key].requires_grad and result[key].grad_fn is not None
                for key in OUTPUTS)
    check("boundary_original_tensor_graph", graph, name)
    if not graph:
        raise ArithmeticError("boundary wrapper detached an output graph")
    observed = {key: float(result[key].detach()) for key in OUTPUTS}
    row["values"] = observed
    finite = all(math.isfinite(x) for x in observed.values())
    check("boundary_finite_forward", finite, name)
    if not finite:
        raise ArithmeticError("nonfinite boundary readout")
    gradients = {
        key: torch.autograd.grad(result[key], parameters,
                                 retain_graph=index < len(OUTPUTS)-1)[0].tolist()
        for index, key in enumerate(OUTPUTS)
    }
    row["BP_gradients"] = gradients
    finite = all(math.isfinite(x) for vector in gradients.values() for x in vector)
    check("boundary_finite_BP", finite, name)
    if not finite:
        raise ArithmeticError("nonfinite boundary gradient")
    B, reset, mu, sigma, refractory, time = values
    distance = math.log(reset)-math.log(B)
    ref = reference.renewal(distance, mu, sigma, refractory, time)
    row.update(wrapper_log_distance=float(result["log_margin"].detach()),
               reference_log_distance=distance, reference_active_terms=ref["active_terms"],
               reference_term_count=ref["term_count"], readouts={})
    for key, ref_key, grad_key in zip(OUTPUTS, REF_OUTPUTS, REF_GRADS):
        source = ref[grad_key]
        expected = [-source["x"]/B, source["x"]/reset,
                    source["mu"], source["sigma"], source["r"], source["T"]]
        value_error = _scaled(observed[key], ref[ref_key])
        gradient_errors = [_scaled(a, b) for a, b in zip(gradients[key], expected)]
        left, right = B*gradients[key][0], reset*gradients[key][1]
        residual = left+right
        scale_error = (abs(residual)/max(1., abs(left), abs(right))
                       if math.isfinite(residual) else math.inf)
        row["readouts"][key] = {
            "reference_value": ref[ref_key], "reference_x_derivative": source["x"],
            "reference_gradients6": expected, "value_scaled_error": value_error,
            "gradient_scaled_errors6": gradient_errors,
            "common_scale_direction": [B, reset, 0., 0., 0., 0.],
            "common_scale_products": [left, right],
            "common_scale_residual": residual, "common_scale_scaled_error": scale_error,
        }
        label = name+":"+key
        check("boundary_independent_forward",
              value_error <= protocol["value_scaled_tolerance"], label)
        for coordinate, error in zip(PARAMETER_ORDER, gradient_errors):
            check("boundary_independent_gradient_coordinate",
                  error <= protocol["derivative_scaled_tolerance"], label+":"+coordinate)
        check("boundary_common_scale_null_direction",
              scale_error <= protocol["derivative_scaled_tolerance"], label)


def run(check, counts, P):
    """Return all records; use the caller's actual-entry instrumentation.

    Required extra instrument binding: operator.boundary_renewal under label
    boundary_renewal. Existing renewal/reference/autograd/log_ndtr bindings
    remain active. Two invalid ratios reach renewal's original x-domain gate,
    hence five underlying renewal attempts but only three completions.
    P supplies boundary_case_names and boundary_rejection_names plus the
    existing value_scaled_tolerance and derivative_scaled_tolerance.
    Expected all-success check count is 99; exceptions remain failed records.
    """
    if any(key not in counts for key in EXPECTED_COUNT_DELTAS):
        raise ValueError("boundary controls require active actual-entry instrumentation")
    before = {key: counts[key] for key in EXPECTED_COUNT_DELTAS}
    check("predeclared_boundary_case_names", [name for name, _ in CASES]
          == P["boundary_case_names"])
    check("predeclared_boundary_rejection_names", [name for name, _ in REJECTIONS]
          == P["boundary_rejection_names"])
    records, refused = [], []
    for name, values in CASES:
        row = {"name": name, "parameters6": values}
        records.append(row)
        try:
            _case(name, values, row, check, P)
        except Exception as error:
            row["exception"] = {"type": type(error).__name__, "message": str(error)}
            check("boundary_case_exception", False, {"case": name, **row["exception"]})
    for name, values in REJECTIONS:
        row = {"name": name, "parameters6": values, "rejected": False}
        try:
            operator.boundary_renewal(torch.tensor(values, dtype=torch.float64))
        except ValueError as error:
            row.update(rejected=True, exception_type=type(error).__name__, reason=str(error))
        except Exception as error:
            row.update(exception_type=type(error).__name__, reason=str(error))
        check("boundary_reject_invalid_input", row["rejected"], name)
        refused.append(row)
    deltas = {key: counts[key]-before[key] for key in EXPECTED_COUNT_DELTAS}
    for key, expected in EXPECTED_COUNT_DELTAS.items():
        check("boundary_actual_entry_count", deltas[key] == expected, key)
    return {"schema": "hepta.hcsn.renewal-static-boundary-controls.v1",
            "parameter_order": PARAMETER_ORDER, "records": records, "rejections": refused,
            "entry_count_deltas": deltas, "expected_entry_count_deltas": EXPECTED_COUNT_DELTAS,
            "expected_success_check_count": EXPECTED_CHECKS,
            "scope": "fixed-window boundary chain only; no R11 root differentiation, "
                     "moving-boundary dynamics, outward FP enclosure or training"}
