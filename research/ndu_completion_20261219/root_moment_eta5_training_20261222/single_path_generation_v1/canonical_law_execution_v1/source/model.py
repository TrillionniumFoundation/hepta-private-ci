"""Differentiable 320-leaf generator and fixed-coordinate 288-MAC controller.

This is a finite digit mechanism experiment. Training enumerates all leaves;
the charged MACs describe one generated inference path, not training cost.
Targets enter only terminal scoring, never the public feature or policy graph.
"""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

BASE, TEXT, IMAGE, ACTOR, BUDGET, FEE = 5792, 3200, 4928, 288, 18000, 5e-6
ROUTES = ("STOP", "T", "TI", "I", "IT")
WIDTHS = (10, 100, 100, 10, 100)
GENERATOR_SHAPES = {
    "encoder.0.weight": (32, 128), "encoder.0.bias": (32,),
    "encoder.2.weight": (16, 32), "encoder.2.bias": (16,),
    "text_head.weight": (10, 16), "text_head.bias": (10,),
    "image_head.weight": (64, 16), "image_head.bias": (64,),
    "text_refiner.0.weight": (32, 90), "text_refiner.0.bias": (32,),
    "text_refiner.2.weight": (10, 32), "text_refiner.2.bias": (10,),
    "image_refiner.0.weight": (32, 90), "image_refiner.0.bias": (32,),
    "image_refiner.2.weight": (64, 32), "image_refiner.2.bias": (64,),
}


def key(name):
    return name.replace(".", "__")


def tensor(array, shape):
    value = np.asarray(array)
    if value.shape != shape or value.dtype.kind != "f" or not np.isfinite(value).all():
        raise ValueError("Invalid parameter or fixed coordinate array")
    return torch.from_numpy(np.array(value, dtype=np.float64, copy=True))


def _root_moment_eta5(mass, rewards, costs):
    """Continuous-law net-reward moment; both probability and reward stay in the graph."""
    return (mass * torch.exp(-5.0 * (rewards - FEE * costs))).sum(-1)


class JointLowCost(nn.Module):
    def __init__(self, generator, actor):
        super().__init__()
        if not set(GENERATOR_SHAPES).issubset(generator):
            raise ValueError("Incomplete retained generator")
        self.theta = nn.ParameterDict({key(n): nn.Parameter(tensor(generator[n], s))
                                       for n, s in GENERATOR_SHAPES.items()})
        self.alpha = nn.Parameter(tensor(actor["standard_weight"], (96, 3)))
        self.beta = nn.Parameter(tensor(actor["standard_bias"], (3,)))
        self.register_buffer("mean", tensor(actor["mean"], (96,)))
        self.register_buffer("scale", tensor(actor["scale"], (96,)))
        if bool((self.scale < 1e-3).any()):
            raise ValueError("The retained training coordinate floor changed")
        costs = [BASE + ACTOR, BASE + TEXT + 2 * ACTOR,
                 BASE + TEXT + IMAGE + 2 * ACTOR, BASE + IMAGE + 2 * ACTOR,
                 BASE + TEXT + IMAGE + 2 * ACTOR]
        self.register_buffer("costs", torch.tensor(np.repeat(costs, WIDTHS), dtype=torch.float64))

    def set_arm(self, arm):
        if arm not in ("actor_only", "generator_only", "joint", "static_T"):
            raise ValueError("Unknown fixed training arm")
        for name, parameter in self.theta.items():
            parameter.requires_grad_(arm != "actor_only" and
                                     (arm != "static_T" or not name.startswith("image_refiner__")))
        self.alpha.requires_grad_(arm in ("actor_only", "joint"))
        self.beta.requires_grad_(arm in ("actor_only", "joint"))

    def linear(self, name, value):
        return F.linear(value, self.theta[key(name + ".weight")],
                        self.theta[key(name + ".bias")])

    def mlp(self, name, value):
        return self.linear(name + ".2", self.linear(name + ".0", value).tanh())

    @staticmethod
    def context(h, token, image):
        shape = (*token.shape, 16)
        return torch.cat((h[:, None, :].expand(shape),
                          F.one_hot(token, 10).to(h.dtype), image), -1)

    @staticmethod
    def features(context, probabilities, token, used, spent):
        flags = context.new_tensor([*used, (BUDGET - spent) / BUDGET])
        selected = probabilities.gather(-1, token[..., None])
        ordered = probabilities.sort(dim=-1).values
        confidence = torch.stack((ordered[..., -1], ordered[..., -1] - ordered[..., -2]), -1)
        return torch.cat((context, flags.expand(*token.shape, 3), selected, confidence), -1)

    def draft(self, inputs):
        if inputs.dtype != torch.float64 or inputs.ndim != 2 or inputs.shape[1] != 128:
            raise ValueError("Expected float64 observed inputs [N,128]")
        h = self.mlp("encoder", inputs).tanh()
        tl, il = self.linear("text_head", h), self.linear("image_head", h)
        n = len(inputs)
        token0 = torch.arange(10, device=inputs.device).expand(n, 10)
        p0 = tl.softmax(-1)
        image0 = il.sigmoid()[:, None, :].expand(n, 10, 64)
        return h, tl, il, token0, p0, image0

    def tree(self, inputs):
        h, tl, il, token0, p0, image0 = self.draft(inputs)
        n = len(inputs)
        ctx0 = self.context(h, token0, image0)
        pt = (tl[:, None, :] + self.mlp("text_refiner", ctx0)).softmax(-1)
        image_i = (il[:, None, :] + self.mlp("image_refiner", ctx0)).sigmoid()
        ctx_i = self.context(h, token0, image_i)
        pit = (tl[:, None, :] + self.mlp("text_refiner", ctx_i)).softmax(-1)
        token1 = torch.arange(10, device=inputs.device).expand(n, 10, 10)
        ctx_t = torch.cat((h[:, None, None, :].expand(n, 10, 10, 16),
            F.one_hot(token1, 10).to(h.dtype), image0[:, :, None, :].expand(n, 10, 10, 64)), -1)
        image_ti = (il[:, None, None, :] + self.mlp("image_refiner", ctx_t)).sigmoid()
        x0 = self.features(ctx0, p0[:, None, :].expand(n, 10, 10), token0, (0, 0), BASE)
        xt = self.features(ctx_t, pt[:, :, None, :].expand(n, 10, 10, 10),
                           token1, (1, 0), BASE + ACTOR + TEXT)
        xi = self.features(ctx_i, p0[:, None, :].expand(n, 10, 10),
                           token0, (0, 1), BASE + ACTOR + IMAGE)
        return dict(p0=p0, pt=pt, pit=pit, x0=x0, xt=xt, xi=xi,
                    image0=image0, image_i=image_i, image_ti=image_ti, token0=token0, token1=token1)

    def action_probabilities(self, tree, greedy=False):
        outputs = []
        for name, legal in (("x0", [1, 1, 1]), ("xt", [1, 0, 1]), ("xi", [1, 1, 0])):
            scores = ((tree[name] - self.mean) / self.scale) @ self.alpha + self.beta
            mask = torch.tensor(legal, dtype=torch.bool, device=scores.device)
            probabilities = scores.masked_fill(~mask, -torch.inf).softmax(-1)
            outputs.append(F.one_hot(probabilities.argmax(-1), 3).to(scores.dtype)
                           if greedy else probabilities)
        return outputs

    @staticmethod
    def terminal_mass(tree, actions):
        p0, pt, pi = actions
        n, root = len(p0), tree["p0"]
        text = (root * p0[..., 1])[..., None] * tree["pt"]
        image = root * p0[..., 2]
        return torch.cat((root * p0[..., 0], (text * pt[..., 0]).reshape(n, 100),
            (text * pt[..., 2]).reshape(n, 100), image * pi[..., 0],
            (image[..., None] * pi[..., 1, None] * tree["pit"]).reshape(n, 100)), -1)

    @staticmethod
    def reward(image, token, target, label):
        clean = target.reshape((len(target),) + (1,) * (image.ndim - 2) + (64,))
        weight = 1.0 + 3.0 * clean
        error = ((image - clean).square() * weight).sum(-1) / weight.sum(-1)
        correct = token == label.reshape((len(target),) + (1,) * (token.ndim - 1))
        return correct.to(image.dtype) * (1.0 - error)

    def flat_rewards(self, tree, target, label):
        g = self.reward
        image0, image_i = tree["image0"], tree["image_i"]
        token0, token1 = tree["token0"], tree["token1"]
        parts = (g(image0, token0, target, label),
                 g(image0[:, :, None, :], token1, target, label),
                 g(tree["image_ti"], token1, target, label),
                 g(image_i, token0, target, label),
                 g(image_i[:, :, None, :], token1, target, label))
        return torch.cat([part.reshape(len(target), -1) for part in parts], -1)

    def objective(self, inputs, target, label, static=False, greedy=False,
                  *, objective_mode="mean_utility"):
        if objective_mode not in ("mean_utility", "root_moment_eta5"):
            raise ValueError("Unknown training objective mode")
        if objective_mode == "root_moment_eta5" and (static or greedy):
            raise ValueError("root_moment_eta5 requires the stochastic 320-leaf dynamic tree")
        if static:
            h, tl, _, token0, p0, image0 = self.draft(inputs)
            pt = (tl[:, None, :] + self.mlp("text_refiner", self.context(h, token0, image0))).softmax(-1)
            token1 = torch.arange(10, device=inputs.device).expand(len(inputs), 10, 10)
            rewards = self.reward(image0[:, :, None, :], token1, target, label)
            quality = (p0[..., None] * pt * rewards).sum((-1, -2))
            cost = quality.new_full(quality.shape, BASE + TEXT)
            return dict(utility=quality - FEE * cost, quality=quality, macs=cost)
        tree = self.tree(inputs)
        mass = self.terminal_mass(tree, self.action_probabilities(tree, greedy=greedy))
        rewards = self.flat_rewards(tree, target, label)
        quality = (mass * rewards).sum(-1)
        cost = (mass * self.costs).sum(-1)
        outcome = dict(utility=quality - FEE * cost, quality=quality, macs=cost,
                       mass=mass, route_mass=torch.stack([part.sum(-1) for part in mass.split(WIDTHS, -1)], -1))
        if objective_mode == "root_moment_eta5":
            outcome["root_moment_eta5"] = _root_moment_eta5(mass, rewards, self.costs)
        return outcome

    def exported(self):
        generator = {name: self.theta[key(name)].detach().cpu().numpy().copy() for name in GENERATOR_SHAPES}
        mean, scale = [v.detach().cpu().numpy().copy() for v in (self.mean, self.scale)]
        alpha, beta = [v.detach().cpu().numpy().copy() for v in (self.alpha, self.beta)]
        weight = alpha / scale[:, None]
        actor = dict(standard_weight=alpha, standard_bias=beta, mean=mean, scale=scale,
                     weight=weight, bias=beta - mean @ weight)
        return generator, actor
