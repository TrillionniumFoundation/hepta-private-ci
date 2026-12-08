"""A fixed-budget, explicitly biased coefficient for a harmonic root gradient.

The target is H=1/E[X], X=1/(1+registered_joint_kernel) in [1/2,1].
Independent D estimates grad E[X]. Twelve independently restarted normalizer
particles give G_K=-A_K D. In ideal arithmetic its relative coefficient bias
is at most 15/16384; this is not an exact normalized recursive NDU operator.
No generator, optimizer, action selection or additional random draw occurs here.
"""

import math
from pathlib import Path
import traceback

import torch

from harmonic_q_gradient_v1 import check_independent_packets, require
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import (
    sha, write_json,
)


PROFILE = "hepta.harmonic-real-generator.fixed12-gradient-coefficient.v1"
K = 12


def multiply_fixed12(gradient_result, normalizer_result, output):
    """Retain an ascent-gradient packet after complete independent-law admission."""
    admission = check_independent_packets(gradient_result, normalizer_result)
    condition = gradient_result["receipt"]["condition"]
    require(condition["X_bounds"] == [.5, 1.]
            and condition["V_definition"] == "1+kernel(actual_canonical_output,target)",
            "The positive-domain certificate is specific to the frozen payoff")
    values = normalizer_result["X"]
    require(len(values) == K and normalizer_result["receipt"]["actual_generator_particles"] == K,
            "Exactly twelve independently restarted normalizer particles are required")
    require(all(type(x) is float and math.isfinite(x) and .5 <= x <= 1. for x in values),
            "Invalid reciprocal samples; do not clip or resample")
    root = Path(output).resolve()
    for immutable in (Path(__file__).resolve().parent,
                      Path(gradient_result["result_path"]).resolve().parent,
                      Path(normalizer_result["result_path"]).resolve().parent):
        require(not root.is_relative_to(immutable), "Output cannot alter source or admitted input trees")
    root.mkdir(parents=True, exist_ok=False)
    inputs = {"D_result_sha256": gradient_result["result_sha256"],
              "normalizer_result_sha256": normalizer_result["result_sha256"],
              "condition_sha256": gradient_result["receipt"]["condition_sha256"]}
    write_json(root / "PLAN.json", {"profile": PROFILE, "inputs": inputs, "K": K,
               "b": 1., "random_truncation_used": False, "normalizer_detached": True})
    try:
        product = 1.
        terms = [{"n": 0, "X": None, "product": 1., "weight": 1, "term": 1.}]
        for n, x in enumerate(values, 1):
            product *= 1. - x
            terms.append({"n": n, "X": x, "product": product,
                          "weight": n + 1, "term": (n + 1) * product})
        coefficient = math.fsum(row["term"] for row in terms)
        require(math.isfinite(coefficient) and 1. <= coefficient <= 4.,
                "Finite positive normalizer certificate failed")
        with torch.no_grad():
            gradients = {name: None if value is None else -coefficient * value
                         for name, value in gradient_result["D"].items()}
        require(all(value is None or (value.dtype == torch.float64 and value.device.type == "cpu"
                                      and not value.requires_grad and bool(torch.isfinite(value).all()))
                    for value in gradients.values()), "Nonfinite or changed gradient representation")
        require({name for name, value in gradients.items() if value is None}
                == {name for name, value in gradient_result["D"].items() if value is None},
                "Unused gradients must remain None")
        with (root / "RAW_G_K.pt").open("xb") as stream:
            torch.save(gradients, stream)
        require(check_independent_packets(gradient_result, normalizer_result) == admission,
                "A retained input changed during multiplication")
        receipt = {"profile": PROFILE, "status": "complete", "inputs": inputs,
            "module_sha256": sha(__file__), "admission": admission, "K": K,
            "normalizer_terms": terms, "A_K": coefficient,
            "gradient_definition": "ascent G_K=-A_K*D; A_K is not differentiated",
            "target_population_objective": "H(theta)=1/E_theta[X]",
            "ideal_coefficient_relative_bias_bound": "15/16384",
            "finite_polynomial_primitive_relative_value_gap_bound": "1/16384",
            "primitive": "sum(n=0..13) (1-q)^n, with fixed b=1",
            "primitive_preserves_constants_as_certainty_equivalent": False,
            "full_recursive_NDU_operator_implemented": False,
            "unbiased_for_population_H_gradient": False,
            "ideal_D_conditions_required_for_bias_certificate": True,
            "binary64_roundoff_bound_proved": False,
            "input_D_bias_or_variance_qualified_by_multiplier": False,
            "fixed_sample_count_proves_hard_wall_deadline": False,
            "no_extra_random_draws": True, "no_generator_calls": True,
            "optimizer_updates": 0, "normalizer_stop_gradient": True,
            "RAW_G_K_sha256": sha(root / "RAW_G_K.pt"),
            "gradient_payload_sha256": tensor_digest(gradients),
            "parameter_count": len(gradients),
            "None_parameters": sorted(name for name, value in gradients.items() if value is None)}
        write_json(root / "RESULT.json", receipt)
        return {"gradient": gradients, "receipt": receipt,
                "result_path": str(root / "RESULT.json"), "result_sha256": sha(root / "RESULT.json")}
    except BaseException as exc:
        write_json(root / "FAILED.json", {"profile": PROFILE, "inputs": inputs,
            "exception": type(exc).__name__, "message": str(exc),
            "traceback": traceback.format_exc(), "optimizer_updates": 0,
            "partial_gradient_admissible": False, "automatic_retry": False})
        raise
