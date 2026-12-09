"""Independent finite algebra and smooth calculus checks, no neural model."""

from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path

import numpy as np
import torch

from cv import BANDWIDTHS, MEDIA, pair_kernel, require, smooth_terms


def literal_enumeration():
    left = {m: torch.tensor([0.15, 0.42], dtype=torch.float64) for m in MEDIA}
    right = {m: torch.tensor([0.33, 0.21], dtype=torch.float64) for m in MEDIA}
    a = (torch.tensor([0.3, 0.7 + 2**-44], dtype=torch.float64, requires_grad=True),
         torch.tensor([0.1, 0.6, 0.3], dtype=torch.float64, requires_grad=True))
    b = (torch.tensor([0.8, 0.2], dtype=torch.float64, requires_grad=True),
         torch.tensor([0.2, 0.3, 0.5 - 2**-45], dtype=torch.float64, requires_grad=True))
    got = pair_kernel(left, right, a, b)
    distance = sum((left[m] - right[m]).square().mean() for m in MEDIA)
    terms = []
    for i, j, k, ell in itertools.product(range(2), range(3), range(2), range(3)):
        kval = torch.stack([torch.exp(-(distance + int(i != k) + int(j != ell)) / (2 * h * h))
                            for h in BANDWIDTHS]).mean()
        terms.append(a[0][i] * a[1][j] * b[0][k] * b[1][ell] * kval)
    expected = torch.stack(terms).sum()
    g1 = torch.autograd.grad(got, (*a, *b), retain_graph=True)
    g2 = torch.autograd.grad(expected, (*a, *b))
    error = max(abs(float(got - expected)), *(float((x - y).abs().max()) for x, y in zip(g1, g2, strict=True)))
    require(error < 1e-12, "Literal two-endpoint full-mass polynomial disagrees with enumeration")
    return {"maximum_value_or_partial_error": error, "enumerated_terms": len(terms),
            "both_endpoint_derivatives": True, "nonunit_literal_masses_tested": True}


def proxy_finite_difference():
    theta = torch.linspace(-0.35, 0.45, 40, dtype=torch.float64, requires_grad=True)
    targets = [{"image": np.array([40, 210]), "audio": np.array([-6000, 9000]),
                "video": np.array([80, 130]), "text": np.array([j, 1 - j])} for j in range(2)]

    def value(t):
        media, heads = [], []
        for i in range(4):
            media.append({m: (torch.tanh if m == "audio" else torch.sigmoid)(t[10*i+2*j:10*i+2*j+2])
                          for j, m in enumerate(MEDIA)})
            heads.append((t[10*i+6:10*i+8].softmax(0), t[10*i+8:10*i+10].softmax(0)))
        return smooth_terms(media, heads, targets, (F(2, 5), F(3, 5)))["objective"]

    gradient, = torch.autograd.grad(value(theta), theta)
    numerical = []
    for i in range(len(theta)):
        d = torch.zeros_like(theta)
        d[i] = 1e-5
        numerical.append(float((value(theta.detach() + d) - value(theta.detach() - d)) / 2e-5))
    error = float((gradient - gradient.new_tensor(numerical)).abs().max())
    require(error < 2e-7, "Smooth full-proxy derivative disagrees with central differences")
    return {"coordinates": len(theta), "central_difference_step": 1e-5, "maximum_error": error}


def gaussian_identity(order):
    """Integrate a nontrivial shared-parameter mixed core/Gaussian/text law."""
    theta = torch.tensor([0.23, -0.37, 0.19], dtype=torch.float64, requires_grad=True)
    nodes, gh = np.polynomial.hermite.hermgauss(order)
    nodes = torch.tensor(nodes, dtype=torch.float64)
    gh = torch.tensor(gh / math.sqrt(math.pi), dtype=torch.float64)
    event = torch.arange(2, dtype=torch.float64)
    probability = theta[2].sigmoid()
    masses = torch.stack((1-probability, probability))
    means = theta[0] * (0.8 + 0.2*event) + theta[1] * (0.1 - 0.15*event)
    mean = means[:, None].expand(2, order).reshape(-1)
    z = (means[:, None] + 0.35 * math.sqrt(2) * nodes).reshape(-1)
    weights = (masses[:, None] * gh).reshape(-1)
    hp = torch.stack((theta[1] + 0.4*event, -0.2*theta[0] - 0.1*event), 1).softmax(1)
    hq = torch.stack((0.2*theta[2] + torch.zeros_like(event), -theta[1] + 0.3*event), 1).softmax(1)
    p = hp[:, None, :].expand(2, order, 2).reshape(-1, 2)
    q = hq[:, None, :].expand(2, order, 2).reshape(-1, 2)

    def terms(media):
        pair_distance = (media[:, None] - media[None, :]).square()
        a, b = p @ p.T, q @ q.T
        tu = p.sum(1)[:, None] * p.sum(1)[None, :]
        tv = q.sum(1)[:, None] * q.sum(1)[None, :]
        pairs = torch.stack([
            torch.exp(-pair_distance / (2*h*h))
            * (a + math.exp(-1/(2*h*h)) * (tu-a))
            * (b + math.exp(-1/(2*h*h)) * (tv-b)) for h in BANDWIDTHS
        ]).mean(0)
        target = []
        for physical, label0, label1, mass in ((0.2, 0, 1, 0.4), (0.8, 1, 0, 0.6)):
            target.append(mass * torch.stack([
                torch.exp(-(media-physical).square()/(2*h*h))
                * (p[:, label0] + math.exp(-1/(2*h*h))*(p.sum(1)-p[:, label0]))
                * (q[:, label1] + math.exp(-1/(2*h*h))*(q.sum(1)-q[:, label1]))
                for h in BANDWIDTHS]).mean(0))
        return pairs, torch.stack(target).sum(0)

    transported_pairs, transported_target = terms(z.sigmoid())
    transported = weights @ transported_pairs @ weights - 2*(weights*transported_target).sum()
    frozen_pairs, frozen_target = terms(z.detach().sigmoid())
    frozen = weights @ frozen_pairs @ weights - 2*(weights*frozen_target).sum()
    influence = 2*(frozen_pairs @ weights) - 2*frozen_target
    gaussian_score = -0.5*((z.detach()-mean)/0.35).square()
    score_form = frozen + (weights.detach() * influence.detach() * gaussian_score).sum()
    gt, = torch.autograd.grad(transported, theta, retain_graph=True)
    gs, = torch.autograd.grad(score_form, theta)
    return {"order": order, "transport_gradient": gt.tolist(), "score_gradient": gs.tolist(),
            "maximum_error": float((gt-gs).abs().max())}


def exact_leave_one_out():
    n, p, target = 4, F(2, 5), F(3, 7)
    kval = lambda a, b: F(1) if a == b else F(1, 4)
    a = lambda v: (1-target)*kval(v, 0) + target*kval(v, 1)
    original = centered = baseline_score = F()
    for world in itertools.product((0, 1), repeat=n):
        prob = math.prod(p if e else 1-p for e in world)
        for i in range(n):
            others = [j for j in range(n) if j != i]
            score = 1/p if world[i] else -1/(1-p)
            c = F(2, n*(n-1))*sum(kval(world[i], world[j]) for j in others) - F(2,n)*a(world[i])
            pair_mean = F(2,(n-1)*(n-2))*sum(kval(world[j], world[k]) for j in others for k in others if j < k)
            b = F(2,n)*(pair_mean - sum(a(world[j]) for j in others)/(n-1))
            original += prob*c*score
            centered += prob*(c-b)*score
            baseline_score += prob*b*score
    truth = 3*(p-target)
    require(original == centered == truth and baseline_score == 0,
            "Four-particle independent baseline or both-endpoint coefficient is biased")
    return {"worlds": 16, "original_expected_gradient": str(original),
            "centered_expected_gradient": str(centered), "analytic_gradient": str(truth),
            "expected_baseline_score": str(baseline_score),
            "invalid_own_influence_as_baseline_gives_zero_instead": True}


def run(output):
    torch.set_num_threads(1)
    results = {"literal_enumeration": literal_enumeration(), "proxy_finite_difference": proxy_finite_difference(),
               "exact_leave_one_out": exact_leave_one_out(),
               "gaussian_identity": [gaussian_identity(n) for n in (64, 96)]}
    require(results["gaussian_identity"][-1]["maximum_error"] < 2e-8,
            "Smooth Gaussian LR/transport integration identity failed")
    results.update(status="passed", neural_calls=0, optimizer_updates=0,
                   gaussian_integration_is_finite_quadrature=True, whole_Hepta_law_unbiasedness_empirically_proved=False)
    with Path(output).open("x") as handle:
        json.dump(results, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    return results


if __name__ == "__main__":
    import sys
    print(json.dumps(run(sys.argv[1]), indent=2))
