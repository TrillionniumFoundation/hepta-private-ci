"""Mean of independent complete RR-root surrogates, with root-local scores."""

from fractions import Fraction as F

import torch

from admission import require
from rr.positive_rr import factor_bindings, retained_tree_value, whole_tree_score_surrogate


LABELS = ("raw", "subtree_baseline", "whole_tree_gaussian_cv")
MEDIA = ("image", "audio", "video")
BANDWIDTHS = (0.1, 0.3, 1.0)


def constant(value):
    return torch.tensor(float(value), dtype=torch.float64)


def proxy_values(leaves, targets, weights):
    require(len(targets) == len(weights) and weights and sum(weights, F()) == 1
            and all(w > 0 for w in weights), "The complete original target law is required")
    target_media = [{name: torch.as_tensor(t[name], dtype=torch.float64) / (32767.0 if name == "audio" else 255.0)
                     for name in MEDIA} for t in targets]
    fixed_values, transported_values = {}, {}
    for leaf in leaves:
        transformed = [{}, {}]
        for name in MEDIA:
            mean, raw = leaf["means"][name], leaf["latents"][name]
            require(mean.shape == raw.shape and mean.dtype == raw.dtype == torch.float64
                    and mean.requires_grad and not raw.requires_grad and bool(torch.isfinite(raw).all()),
                    "Use the complete realized raw Gaussian and its live conditional mean")
            linked = raw + (mean - mean.detach())
            require(torch.equal(linked.detach(), raw), "Transport changed the realized Gaussian")
            transform = torch.tanh if name == "audio" else torch.sigmoid
            transformed[0][name], transformed[1][name] = transform(raw)[0], transform(linked)[0]
        values = []
        for media in transformed:
            terms = []
            for target, physical, weight in zip(targets, target_media, weights, strict=True):
                distance = sum((media[name] - physical[name]).square().mean() for name in MEDIA)
                mismatch = int((leaf["observation"]["text"] != target["text"]).sum())
                kernel = torch.stack([torch.exp(-(distance + mismatch) / (2 * width * width))
                                      for width in BANDWIDTHS]).mean()
                terms.append(float(weight) / (1 + kernel))
            values.append(torch.stack(terms).sum())
        require(torch.equal(values[0].detach(), values[1].detach()), "Proxy transport changed a realized leaf")
        fixed_values[leaf["address"]], transported_values[leaf["address"]] = values
    return fixed_values, transported_values


def one_root(p, item, targets, weights):
    shape, leaves = item["shape"], item["leaves"]
    native_values = {leaf["address"]: constant(sum(map(F, leaf["node"]["inverse_interval"])) / 2) for leaf in leaves}
    primal = retained_tree_value(shape, p, native_values, constant)
    expected = factor_bindings(shape, p)
    factors = list(item["edge_scores"])
    for leaf in leaves:
        suffix = ".".join(map(str, leaf["address"]))
        factors.extend({"edge_id": family + ":" + suffix, "family": family,
                        "subtree": leaf["address"], "log_factor": leaf[field]}
                       for family, field in (("text", "text_score"), ("raw_media", "media_score")))
    upper, _, _, lower, _ = p.constants()
    baselines = {address: retained_tree_value(shape, p, native_values, constant,
                    (address, constant((lower[len(address)] + upper[len(address)]) / 2)))
                 for address in sorted({address for _, address in expected.values()})}
    proxy_fixed_leaves, proxy_linked_leaves = proxy_values(leaves, targets, weights)
    fixed = retained_tree_value(shape, p, proxy_fixed_leaves, constant)
    transported = retained_tree_value(shape, p, proxy_linked_leaves, constant)
    require(torch.equal(fixed.detach(), transported.detach()) and bool(torch.isfinite(transported)),
            "The whole nonlinear RR proxy changed its realized primal")
    zero = primal.new_zeros(())
    forms = {}
    for label in LABELS:
        rows = []
        for factor in factors:
            require(factor["log_factor"].ndim == 0 and bool(torch.isfinite(factor["log_factor"])),
                    "Missing or nonfinite actual stochastic factor")
            baseline = zero if label == "raw" or (label == "whole_tree_gaussian_cv" and factor["family"] == "raw_media") else baselines[factor["subtree"]]
            rows.append({**factor, "outside_subtree_baseline": baseline})
        result = whole_tree_score_surrogate(primal, rows, expected)
        if label == "whole_tree_gaussian_cv":
            for factor in factors:
                if factor["family"] == "raw_media":
                    score = factor["log_factor"]
                    result = result - fixed.detach() * (score - score.detach())
            correction = transported - fixed
            result = result + correction - correction.detach()
        forms[label] = result
    primal_hex = float(primal).hex()
    require(all(value.ndim == 0 and bool(torch.isfinite(value))
                and float(value.detach()).hex() == primal_hex for value in forms.values()),
            "A surrogate correction changed the reported actual root value")
    receipt = {"root_inverse_hex": primal_hex, "proxy_inverse_hex": float(fixed).hex(),
               "unique_core_H_factors": len(item["edge_scores"]), "terminal_media_factors": len(leaves),
               "terminal_sampled_text_factors": len(leaves), "all_unique_factors": len(factors),
               "auxiliary_coin_scores": 0, "base_Gaussian_scores": 0,
               "factor_coefficients_before_case_mean": [{"edge_id": row["edge_id"], "family": row["family"],
                   "subtree": list(row["subtree"]), "raw": float(primal),
                   "centered": float(primal - baselines[row["subtree"]]),
                   "cv": float(primal - fixed) if row["family"] == "raw_media" else float(primal - baselines[row["subtree"]])}
                   for row in factors]}
    return forms, primal, baselines, receipt


def build(p, items, targets, weights):
    require(items, "No complete RR roots")
    results = [one_root(p, item, targets, weights) for item in items]
    forms = {label: torch.stack([result[0][label] for result in results]).mean() for label in LABELS}
    direct_text_coefficients = []
    for item, result in zip(items, results, strict=True):
        _, primal, baselines, _ = result
        for leaf in item["leaves"]:
            direct_text_coefficients.append({
                "raw": primal.detach() / len(items),
                "subtree_baseline": (primal - baselines[leaf["address"]]).detach() / len(items),
                "whole_tree_gaussian_cv": (primal - baselines[leaf["address"]]).detach() / len(items)})
    receipt = {"case_mean_inverse_hex": float(forms["raw"].detach()).hex(),
               "root_count": len(items), "root_receipts": [r[3] for r in results],
               "score_coefficient_scope": "Each complete root has its own F and baseline; average root surrogates only afterwards",
               "text_was_actually_sampled_before_RR_product": True,
               "target": "J_L(theta)=E[positive_capped_RR_root]", "population_gradient_equality_claimed": False}
    return forms, direct_text_coefficients, receipt
