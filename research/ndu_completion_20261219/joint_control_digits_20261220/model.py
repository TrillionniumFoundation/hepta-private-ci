"""Exact finite-path training for content-dependent text/image generation.

An 8x8 handwritten-digit mechanism experiment, not a foundation model. Text is
sampled before control; STOP preserves that token and the current image. Only
the selected refiner is executed by sampled_rollout. outcomes enumerates for
training and does not claim that enumeration is a cheap inference algorithm.
"""

import torch
from torch import nn
from torch.nn import functional as F

BASE_MACS = 128 * 32 + 32 * 16 + 16 * 10 + 16 * 64
ACTOR_MACS = 93 * 16 + 16 * 3
TEXT_MACS = 90 * 32 + 32 * 10
IMAGE_MACS = 90 * 32 + 32 * 64
BUDGET = 18000
FEE_PER_10000_MACS = 0.05
ROUTES = ("", "T", "TI", "I", "IT")


def pixel_error(image, target):
    """Foreground-weighted squared pixel error in [0,1]."""
    weight = 1.0 + 3.0 * target
    return ((image - target).square() * weight).sum(-1) / weight.sum(-1)


class JointDigitsModel(nn.Module):
    def __init__(self, budget=BUDGET):
        super().__init__()
        if budget < BASE_MACS + ACTOR_MACS:
            raise ValueError("Budget must cover the draft and first decision")
        self.budget = budget
        self.encoder = nn.Sequential(nn.Linear(128, 32), nn.Tanh(),
                                     nn.Linear(32, 16), nn.Tanh())
        self.text_head = nn.Linear(16, 10)
        self.image_head = nn.Linear(16, 64)
        self.text_refiner = nn.Sequential(nn.Linear(90, 32), nn.Tanh(),
                                          nn.Linear(32, 10))
        self.image_refiner = nn.Sequential(nn.Linear(90, 32), nn.Tanh(),
                                           nn.Linear(32, 64))
        self.actor = nn.Sequential(nn.Linear(93, 16), nn.Tanh(), nn.Linear(16, 3))

    def parameter_groups(self):
        return {
            "encoder": list(self.encoder.parameters()),
            "generator": [p for module in (self.text_head, self.image_head,
                                            self.text_refiner, self.image_refiner)
                          for p in module.parameters()],
            "actor": list(self.actor.parameters()),
        }

    def _context(self, h, token, image_logits):
        return torch.cat((h, F.one_hot(token, 10).to(h.dtype),
                          image_logits.sigmoid()), dim=-1)

    def _legal(self, used, spent):
        after_decision = spent + ACTOR_MACS
        return [True,
                not used[0] and after_decision + TEXT_MACS +
                (0 if used[1] else ACTOR_MACS) <= self.budget,
                not used[1] and after_decision + IMAGE_MACS +
                (0 if used[0] else ACTOR_MACS) <= self.budget]

    def _action_probabilities(self, context, used, spent, policy):
        legal = self._legal(used, spent)
        if policy == "uniform":
            probabilities = context.new_tensor(legal) / sum(legal)
            return probabilities.expand(*context.shape[:-1], 3), legal
        if policy != "learned":
            raise ValueError("Unknown control policy")
        flags = context.new_tensor([*used, (self.budget - spent) / self.budget])
        actor_input = torch.cat((context, flags.expand(*context.shape[:-1], 3)), -1)
        scores = self.actor(actor_input)
        mask = torch.tensor(legal, device=scores.device, dtype=torch.bool)
        return scores.masked_fill(~mask, -torch.inf).softmax(-1), legal

    def outcomes(self, x, policy="learned"):
        """Terminal laws, both controlled and for each fixed schedule.

        mass sums to one across routes. base_mass sums to one within each route.
        Refiners do not read budget; fixed schedules remove actor calls without
        altering their generated payload law. At full budget there are 320 leaves.
        """
        h = self.encoder(x)
        text_logits, image_logits = self.text_head(h), self.image_head(h)
        batch = x.shape[0]
        tokens = torch.arange(10, device=x.device).expand(batch, 10)
        probabilities = text_logits.softmax(-1)
        result = []

        def terminal(tl, il, token, mass, base_mass, uniform, spent, route):
            static = BASE_MACS + (TEXT_MACS if "T" in route else 0)
            static += IMAGE_MACS if "I" in route else 0
            result.append(dict(mass=mass, base_mass=base_mass,
                               uniform_weight=uniform, image=il.sigmoid(),
                               token=token, text_logits=tl, macs=spent,
                               static_macs=static, route=route))

        def node(here_h, tl, il, token, mass, base_mass, uniform, used, spent, route):
            if all(used):
                terminal(tl, il, token, mass, base_mass, uniform, spent, route)
                return
            context = self._context(here_h, token, il)
            action, legal = self._action_probabilities(context, used, spent, policy)
            charged = spent + ACTOR_MACS
            next_uniform = uniform / sum(legal)
            terminal(tl, il, token, mass * action[..., 0], base_mass,
                     next_uniform, charged, route)
            if legal[1]:
                refined = tl + self.text_refiner(context)
                transition = refined.softmax(-1)
                width = token.shape[1]

                def expand(tensor):
                    return tensor.unsqueeze(2).expand(batch, width, 10,
                                                       tensor.shape[-1]).reshape(
                                                           batch, width * 10, -1)

                new_tokens = torch.arange(10, device=x.device).expand(
                    batch, width, 10).reshape(batch, width * 10)
                new_mass = (mass * action[..., 1]).unsqueeze(-1) * transition
                new_base = base_mass.unsqueeze(-1) * transition
                node(expand(here_h), expand(refined), expand(il), new_tokens,
                     new_mass.reshape(batch, -1), new_base.reshape(batch, -1),
                     next_uniform, (True, used[1]), charged + TEXT_MACS, route + "T")
            if legal[2]:
                refined_image = il + self.image_refiner(context)
                node(here_h, tl, refined_image, token, mass * action[..., 2],
                     base_mass, next_uniform, (used[0], True),
                     charged + IMAGE_MACS, route + "I")

        node(h[:, None, :].expand(-1, 10, -1),
             text_logits[:, None, :].expand(-1, 10, -1),
             image_logits[:, None, :].expand(-1, 10, -1), tokens,
             probabilities, probabilities, 1.0, (False, False), BASE_MACS, "")
        return result

    def losses(self, x, target, label, policy="learned"):
        utility = x.new_zeros(x.shape[0])
        supervised = x.new_zeros(x.shape[0])
        for outcome in self.outcomes(x, policy):
            mse = pixel_error(outcome["image"], target[:, None, :])
            correct = (outcome["token"] == label[:, None]).to(x.dtype)
            reward = correct * (1.0 - mse)
            net = reward - FEE_PER_10000_MACS * outcome["macs"] / 10000.0
            utility = utility + (outcome["mass"] * net).sum(-1)
            log_probs = outcome["text_logits"].log_softmax(-1)
            ce = -log_probs.gather(-1, label[:, None, None].expand(
                -1, log_probs.shape[1], 1)).squeeze(-1)
            weight = (outcome["base_mass"] * outcome["uniform_weight"]).detach()
            supervised = supervised + (weight * (ce + 5.0 * mse)).sum(-1)
        return dict(utility=utility.mean(), supervised=supervised.mean())

    @torch.no_grad()
    def sampled_rollout(self, x, generator, greedy=False, static_route=None):
        """One executed path; static schedules make no actor calls.

        Text remains stochastic. greedy changes only the actor and is separately
        labelled when used for HIA deployment comparison. STOP returns the
        existing candidate; there is no text resampling or decoder call at STOP.
        """
        if x.shape != (1, 128):
            raise ValueError("One input with 128 observed features is required")
        if static_route is not None and static_route not in ROUTES:
            raise ValueError("Unknown static route")
        h = self.encoder(x)
        tl, il = self.text_head(h), self.image_head(h)
        token = torch.multinomial(tl.softmax(-1), 1, generator=generator).squeeze(-1)
        used = (False, False)
        spent, route, trace = BASE_MACS, "", []
        static_steps = list(static_route) if static_route is not None else None
        while not all(used):
            context = self._context(h, token, il)
            if static_steps is None:
                probabilities, legal = self._action_probabilities(
                    context, used, spent, "learned")
                before = spent
                spent += ACTOR_MACS
                action = int(probabilities.argmax(-1).item()) if greedy else int(
                    torch.multinomial(probabilities, 1, generator=generator).item())
                trace.append(dict(token=int(token.item()), action=action,
                                  legal=legal, spent_before=before,
                                  probabilities=probabilities[0].tolist()))
            else:
                action = 0 if not static_steps else {"T": 1, "I": 2}[static_steps.pop(0)]
                cost = (0, TEXT_MACS, IMAGE_MACS)[action]
                if spent + cost > self.budget:
                    raise ValueError("Static schedule exceeds the hard budget")
                trace.append(dict(token=int(token.item()), action=action,
                                  spent_before=spent))
            if action == 0:
                break
            if action == 1:
                tl = tl + self.text_refiner(context)
                token = torch.multinomial(tl.softmax(-1), 1,
                                          generator=generator).squeeze(-1)
                used, spent, route = (True, used[1]), spent + TEXT_MACS, route + "T"
            else:
                il = il + self.image_refiner(context)
                used, spent, route = (used[0], True), spent + IMAGE_MACS, route + "I"
        if spent > self.budget:
            raise RuntimeError("Executed path exceeded its reserved budget")
        return dict(token=int(token.item()), image=il.sigmoid()[0], macs=spent,
                    route=route, trace=trace, forced_stop=all(used))
