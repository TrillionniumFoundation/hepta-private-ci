"""Complete RR vectors with the correct root-local/mean categorical partials."""

import math

import numpy as np
import torch

from admission import require, sha, write


LABELS = ("raw", "subtree_baseline", "whole_tree_gaussian_cv")


def differentiate(forms, model, leaves, direct_coefficients, directory, operations, case_id):
    require(len(direct_coefficients) == len(leaves), "Missing root-local text coefficient")
    named = [(name, p) for name, p in model.named_parameters() if p.requires_grad]
    require(len(named) == 55 and sum(p.numel() for _, p in named) == 589968,
            "Original complete generator parameter population differs")
    require(all(p.grad is None for p in model.parameters()), "An earlier computation accumulated gradients")
    parameters = tuple(p for _, p in named)
    heads = tuple(head for leaf in leaves for head in leaf["head_logits"])
    values, receipts, head_derivatives = {}, {}, {}
    for index, label in enumerate(LABELS):
        operations.record("autograd", "attempt", (case_id, label))
        result = torch.autograd.grad(forms[label], (*parameters, *heads), allow_unused=True,
                                     retain_graph=index + 1 < len(LABELS))
        operations.record("autograd", "returned", (case_id, label))
        require(all(t is not None and t.dtype == torch.float64 and t.device.type == "cpu"
                    and bool(torch.isfinite(t).all()) for t in result),
                "A complete registered generator/head derivative is absent or nonfinite")
        values[label] = {name: value for (name, _), value in zip(named, result[:len(named)], strict=True)}
        head_derivatives[label] = result[len(named):]
        payload = {f"p{i:02d}": value.detach().numpy() for i, value in enumerate(result[:len(named)])}
        payload.update({f"text_head_{i:03d}": value.detach().numpy() for i, value in enumerate(result[len(named):])})
        archive = directory / ("GRADIENT_" + label + ".npz")
        with archive.open("xb") as handle:
            np.savez_compressed(handle, **payload)
        norms = [{"parameter": name, "shape": list(g.shape), "scalars": g.numel(),
                  "squared_norm": float(g.square().sum()), "exactly_zero": bool((g == 0).all())}
                 for name, g in values[label].items()]
        receipts[label] = {"full_vector_archive_sha256": sha(archive), "blocks": norms,
                           "squared_norm": math.fsum(row["squared_norm"] for row in norms)}
    errors = {label: 0.0 for label in LABELS}
    centered_cv = 0.0
    for leaf_index, leaf in enumerate(leaves):
        for head_index, (probability, token) in enumerate(zip(leaf["head_probabilities"], leaf["observation"]["text"], strict=True)):
            basis = -probability.detach().clone()
            basis[int(token)] += 1
            position = 2 * leaf_index + head_index
            for label in LABELS:
                coefficient = direct_coefficients[leaf_index][label]
                expected = coefficient * basis
                actual = head_derivatives[label][position][0]
                errors[label] = max(errors[label], float((actual - expected).abs().max()))
            centered_cv = max(centered_cv, float((head_derivatives["subtree_baseline"][position]
                                                  - head_derivatives["whole_tree_gaussian_cv"][position]).abs().max()))
    require(max(errors.values()) < 1e-10 and centered_cv < 1e-10,
            "Whole-tree categorical score or Gaussian-only correction altered direct text partials")
    require(all(p.grad is None for p in model.parameters()), "autograd.grad accumulated model gradients")
    result = {"parameter_order": [name for name, _ in named], "scalar_parameters": 589968,
              "estimators": receipts, "direct_text_logit_max_abs_errors": errors,
              "centered_cv_direct_text_max_abs_difference": centered_cv,
              "direct_text_partial_coordinates_per_estimator": sum(t.numel() for t in heads),
              "actual_autograd_calls": 3, "gradient_clipping_calls": 0, "optimizer_updates": 0}
    write(directory / "GRADIENTS.json", result)
    return values, result
