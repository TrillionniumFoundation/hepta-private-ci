"""Whole native-output tree objective and a nonseparable Gaussian proxy."""

from fractions import Fraction as F

import torch

from admission import require
from plan import expected_factors
from theory.tree_objective import GaussianProxy, Node, ScoreTerm, build_surrogate, root_inverse, validate_tree


MEDIA = ("image", "audio", "video")
BANDWIDTHS = (0.1, 0.3, 1.0)


def make_tree(protocol, values, address=()):
    depth = len(address)
    if depth == len(protocol["branching"]):
        return Node(address, inverse=values[address])
    children = tuple(make_tree(protocol, values, (*address, i)) for i in range(protocol["branching"][depth]))
    return Node(address, children, income=float(F(protocol["preference"]["income"][depth])),
                beta=float(F(protocol["preference"]["beta"][depth])))


def envelopes(protocol):
    result = [None] * (len(protocol["branching"]) + 1)
    result[-1] = (F(1, 2), F(1))
    for depth in reversed(range(len(protocol["branching"]))):
        income, beta = F(protocol["preference"]["income"][depth]), F(protocol["preference"]["beta"][depth])
        result[depth] = tuple(v / (income * v + beta) for v in result[depth + 1])
    return result


def proxy_roots(protocol, leaves, targets, weights):
    require(weights and sum(weights, F()) == 1 and all(w > 0 for w in weights), "Complete fixed target law required")
    target_media = [{name: torch.as_tensor(t[name], dtype=torch.float64) / (32767.0 if name == "audio" else 255.0)
                     for name in MEDIA} for t in targets]
    fixed_values, transported_values = {}, {}
    for leaf in leaves:
        transformed = [{}, {}]
        for name in MEDIA:
            mean, raw = leaf["means"][name], leaf["latents"][name]
            require(mean.shape == raw.shape and mean.dtype == raw.dtype == torch.float64
                    and mean.requires_grad and not raw.requires_grad and bool(torch.isfinite(raw).all()),
                    "Use the same complete raw Gaussian and live conditional mean")
            linked = raw + (mean - mean.detach())
            require(torch.equal(linked.detach(), raw), "Gaussian transport changed the realized value")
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
        require(torch.equal(values[0].detach(), values[1].detach()), "Fixed and transported proxy leaves differ")
        fixed_values[leaf["address"]], transported_values[leaf["address"]] = values
    fixed = root_inverse(make_tree(protocol, fixed_values))
    transported = root_inverse(make_tree(protocol, transported_values))
    require(torch.equal(fixed.detach(), transported.detach()) and bool(torch.isfinite(transported)),
            "The same whole-tree nonlinear proxy must have identical primal values")
    return GaussianProxy(transported, fixed)


def build(protocol, leaves, edge_scores, targets, weights):
    values = {leaf["address"]: torch.tensor(float(sum(map(F, leaf["node"]["inverse_interval"])) / 2),
                                            dtype=torch.float64) for leaf in leaves}
    tree = make_tree(protocol, values)
    validate_tree(tree)
    primal = root_inverse(tree)
    expected = expected_factors(protocol)
    factors = list(edge_scores)
    for leaf in leaves:
        suffix = "/".join(map(str, leaf["address"]))
        factors.extend(({"edge_id": "media/" + suffix, "family": "raw_media", "address": leaf["address"],
                         "log_factor": leaf["media_score"]},
                        {"edge_id": "text/" + suffix, "family": "text", "address": leaf["address"],
                         "log_factor": leaf["text_score"]}))
    require(len(factors) == len(expected) == 424, "One unique factor per core edge and complete terminal law is required")
    ranges = envelopes(protocol)
    baselines = {address: root_inverse(tree, (address, primal.new_tensor(float(sum(ranges[len(address)]) / 2))))
                 for _, address in expected.values()}
    zero = primal.new_zeros(())
    raw, centered, cv = [], [], []
    for row in factors:
        edge, family, address, score = (row[k] for k in ("edge_id", "family", "address", "log_factor"))
        require(score.ndim == 0 and bool(torch.isfinite(score)), "Missing/nonfinite conditional log factor")
        raw.append(ScoreTerm(edge, family, address, score, zero))
        centered.append(ScoreTerm(edge, family, address, score, baselines[address]))
        # A proxy close to the complete root already removes its large constant.
        # Subtracting another root-size baseline from raw media would undo this.
        cv.append(ScoreTerm(edge, family, address, score, zero if family == "raw_media" else baselines[address]))
    proxy = proxy_roots(protocol, leaves, targets, weights)
    forms = {"raw": build_surrogate(tree, raw, expected),
             "subtree_baseline": build_surrogate(tree, centered, expected),
             "whole_tree_gaussian_cv": build_surrogate(tree, cv, expected, proxy)}
    primal_hex = float(primal).hex()
    require(all(value.ndim == 0 and bool(torch.isfinite(value))
                and float(value.detach()).hex() == primal_hex for value in forms.values()),
            "A gradient correction changed the actual reported tree objective")
    receipt = {"root_inverse_hex": primal_hex, "root_utility": float(1 / primal),
        "proxy_root_inverse_hex": float(proxy.fixed_raw).hex(),
        "gaussian_residual_coefficient": float(primal - proxy.fixed_raw),
        "unique_core_event_factors": 168, "unique_media_factors": 128, "unique_text_factors": 128,
        "actor_factors": 0, "base_gaussian_scores": 0,
        "whole_tree_score_factor_count": len(factors), "no_prefix_factor_copied_per_leaf": True,
        "subtree_replacement_envelopes": [[str(a), str(b)] for a, b in ranges],
        "factor_coefficients": [{"edge_id": row["edge_id"], "family": row["family"],
             "subtree": list(row["address"]), "raw": float(primal),
             "subtree_baseline": float(baselines[row["address"]]),
             "centered": float(primal - baselines[row["address"]]),
             "cv": float(primal - proxy.fixed_raw) if row["family"] == "raw_media"
                    else float(primal - baselines[row["address"]])} for row in factors],
        "terminal_text_was_actually_sampled_not_integrated_before_nonlinear_recursion": True,
        "first_order_ideal_hybrid_law_identity_only": True,
        "finite_tree_objective_is_population_NDU": False}
    return forms, receipt, tree, baselines
