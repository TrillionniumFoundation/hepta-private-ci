"""Simultaneous HCSN feature generation under a declared service budget.

All rates read a common prestate. Service clocks are not MAC, latency or energy.
No categorical draw, natural-media decoder or continuous diffusion is included.
"""
from dataclasses import dataclass
import math
import torch
from torch import nn
from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients

MODALITIES = ("text", "audio", "image", "video")


@dataclass
class JointRollout:
    predictions: torch.Tensor
    states: torch.Tensor
    allocations: torch.Tensor
    remaining_service: torch.Tensor
    local_times: torch.Tensor
    spent_service: torch.Tensor
    forced_allocation: bool


class JointClockPortfolio(nn.Module):
    """Four joint feature generators. Idle service cannot exceed a later cap."""
    def __init__(self, dimension, width=8, horizon=4, service_budget=1.0, seed=281601):
        super().__init__()
        for name, value, upper in (("dimension", dimension, 4096),
                                   ("width", width, 256), ("horizon", horizon, 64)):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= upper:
                raise ValueError(f"{name} must be an integer in [1,{upper}]")
        if (isinstance(service_budget, bool) or not isinstance(service_budget, (int, float))
                or not math.isfinite(service_budget) or not 0 < service_budget <= 8):
            raise ValueError("service_budget must be finite and in (0,8]")
        if service_budget/horizon < torch.finfo(torch.float64).tiny:
            raise ValueError("per-interval service is outside the normal F64 range")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("an integer initialization seed is required")
        self.dimension, self.width, self.horizon = dimension, width, horizon
        self.service_budget = float(service_budget)
        state_dimension = 9*width+6
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed)
            self.encoders = nn.ModuleList(nn.Linear(dimension, width) for _ in MODALITIES)
            self.mode_embedding = nn.Parameter(torch.zeros(4, width))
            self.initializer = nn.Linear(width+4, 8*width)
            self.rates = nn.ModuleList(nn.Linear(state_dimension, 2*width) for _ in MODALITIES)
            self.actor = nn.Linear(state_dimension, 5)
            self.readouts = nn.ModuleList(nn.Linear(2*width, dimension) for _ in MODALITIES)

    def encode(self, observed_features, observed_mask):
        if (observed_features.ndim != 3 or observed_features.shape[1:] != (4, self.dimension)
                or len(observed_features) < 1 or observed_features.dtype not in (torch.float32, torch.float64)):
            raise ValueError("observed_features must be nonempty F32/F64 [batch,4,dimension]")
        if (observed_mask.shape != observed_features.shape[:2] or observed_mask.dtype != torch.bool
                or observed_mask.device != observed_features.device or not bool(observed_mask.any(-1).all())):
            raise ValueError("boolean mask with at least one observed modality per row required")
        if (observed_features.dtype != self.mode_embedding.dtype
                or observed_features.device != self.mode_embedding.device):
            raise ValueError("input dtype and device must match model parameters")
        if self.service_budget/self.horizon < torch.finfo(observed_features.dtype).tiny:
            raise ArithmeticError("per-interval service is outside the input dtype range")
        total = observed_features.new_zeros((len(observed_features), self.width))
        for mode in range(4):
            indices = observed_mask[:, mode].nonzero(as_tuple=False).flatten()
            if not len(indices):
                continue
            values = observed_features[indices, mode]
            if not bool(torch.isfinite(values).all()):
                raise ValueError("observed values must be finite")
            encoded = torch.tanh(self.encoders[mode](values)+self.mode_embedding[mode])
            total = total.index_add(0, indices, encoded)
        context = total / observed_mask.sum(-1, keepdim=True).to(total.dtype)
        initializer_input = torch.cat((context, observed_mask.to(total.dtype)), -1)
        state = torch.sigmoid(self.initializer(initializer_input)).reshape(-1, 4, 2, self.width)
        if not bool(torch.isfinite(state).all()):
            raise ArithmeticError("nonfinite initialized state")
        return context, state

    def state_features(self, context, state, observed_mask, step, remaining):
        return torch.cat((context, state.flatten(1), observed_mask.to(state.dtype),
                          torch.full_like(context[:, :1], step/self.horizon),
                          remaining[:, None]/self.service_budget), -1)

    def advance(self, context, state, observed_mask, step, remaining, allocation=None):
        if isinstance(step, bool) or not isinstance(step, int) or not 0 <= step < self.horizon:
            raise ValueError("step is outside the fixed horizon")
        features = self.state_features(context, state, observed_mask, step, remaining)
        shares = self.actor(features).softmax(-1) if allocation is None else allocation
        if (shares.shape != (len(state), 5) or shares.dtype != state.dtype or shares.device != state.device
                or not bool(torch.isfinite(shares).all()) or bool((shares < 0).any())
                or bool((shares > 1).any())):
            raise ValueError("finite nonnegative five-coordinate service shares required")
        tolerance = 64*torch.finfo(shares.dtype).eps
        if not bool(torch.isclose(shares.sum(-1), torch.ones_like(shares[:, 0]),
                                  atol=tolerance, rtol=0).all()):
            raise ValueError("service shares must sum to one including idle")
        cap = self.service_budget/self.horizon
        updates, local_times = [], []
        # All rates read this tensor, never an earlier modality's updated state.
        for mode in range(4):
            drive, time = self.rates[mode](features).chunk(2, -1)
            service = cap*shares[:, mode:mode+1]
            if bool(((shares[:, mode:mode+1] > 0) & (service < torch.finfo(state.dtype).tiny)).any()):
                raise ArithmeticError("positive allocated service is outside the normal dtype range")
            q = affine_coefficients(drive, time, .05*service, .8*service)
            if bool(((service > 0) & (q['dt'] < torch.finfo(state.dtype).tiny)).any()):
                raise ArithmeticError("positive local clock is outside the normal dtype range")
            boundary, ready = state[:, mode].unbind(1)
            updates.append(torch.stack((q['db']*boundary+q['g']*ready+q['rb'],
                                        q['da']*ready+q['ra']), 1))
            local_times.append(q['dt'])
        updated = torch.stack(updates, 1)
        if not bool(torch.isfinite(updated).all()):
            raise ArithmeticError("nonfinite renewal update")
        return updated, shares, torch.stack(local_times, 1)

    def decode(self, state):
        return torch.stack([readout(state[:, mode].flatten(1))
                            for mode, readout in enumerate(self.readouts)], 1)

    def forward(self, observed_features, observed_mask, *, forced_allocations=None):
        context, state = self.encode(observed_features, observed_mask)
        batch = len(state)
        if forced_allocations is not None and forced_allocations.shape != (batch, self.horizon, 5):
            raise ValueError("one declared allocation per row and interval is required")
        remaining = state.new_full((batch,), self.service_budget)
        idle_sum = state.new_zeros(batch)
        states, allocations, ledgers, clocks = [state], [], [remaining], []
        cap = self.service_budget/self.horizon
        for step in range(self.horizon):
            allocation = None if forced_allocations is None else forced_allocations[:, step]
            state, shares, local_times = self.advance(
                context, state, observed_mask, step, remaining, allocation)
            idle_sum = idle_sum+shares[:, 4]
            # Positive formula avoids cancellation at full service expenditure.
            remaining = cap*((self.horizon-step-1)+idle_sum)
            states.append(state)
            allocations.append(shares)
            ledgers.append(remaining)
            clocks.append(local_times)
        allocations = torch.stack(allocations, 1)
        prediction = self.decode(state)
        if not bool(torch.isfinite(prediction).all()):
            raise ArithmeticError("nonfinite feature readout")
        spent = cap*allocations[:, :, :4].sum((1, 2))
        return JointRollout(prediction, torch.stack(states, 1), allocations,
                            torch.stack(ledgers, 1), torch.stack(clocks, 1), spent,
                            forced_allocations is not None)


def joint_feature_cost(rollout, targets, target_mask, *, service_price):
    """External labels score joint outputs; labels never enter forward()."""
    if (targets.shape != rollout.predictions.shape or targets.dtype != rollout.predictions.dtype
            or targets.device != rollout.predictions.device):
        raise ValueError("matching target and prediction tensors required")
    if (target_mask.shape != targets.shape[:2] or target_mask.dtype != torch.bool
            or target_mask.device != targets.device or not bool(target_mask.any(-1).all())):
        raise ValueError("at least one externally selected target per row required")
    if (isinstance(service_price, bool) or not isinstance(service_price, (int, float))
            or not math.isfinite(service_price) or service_price < 0):
        raise ValueError("a fixed nonnegative service price is required")
    if not bool(torch.isfinite(targets[target_mask]).all()):
        raise ValueError("selected targets must be finite")
    selected = target_mask[:, :, None]
    residual = torch.where(selected, rollout.predictions, 0)-torch.where(selected, targets, 0)
    error = residual.square().mean(-1).sum(-1)/target_mask.sum(-1).to(targets.dtype)
    costs = error+service_price*rollout.spent_service
    if not bool(torch.isfinite(costs).all()):
        raise ArithmeticError("nonfinite joint output cost")
    return costs


def finite_input_root_cost(costs, eta):
    """Exact objective for this explicitly uniform finite input set.

    Random minibatches give a sample root objective and generally biased root
    gradient. This deterministic smooth profile has no discrete law score.
    """
    if (costs.ndim != 1 or not len(costs) or costs.dtype not in (torch.float32, torch.float64)
            or not bool(torch.isfinite(costs).all()) or bool((costs < 0).any())):
        raise ValueError("finite nonnegative scalar costs required")
    if isinstance(eta, bool) or not isinstance(eta, (int, float)) or not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be a fixed finite nonnegative value")
    if eta == 0:
        result = costs.mean()
        if not bool(torch.isfinite(result)):
            raise ArithmeticError("expected cost reduction is not representable")
        return result
    if eta < torch.finfo(costs.dtype).tiny:
        raise ArithmeticError("subnormal eta is outside the numerical profile")
    scaled = eta*costs
    if not bool(torch.isfinite(scaled).all()):
        raise ArithmeticError("risk-scaled costs exceed the numerical profile")
    if bool(((costs > 0) & (scaled < torch.finfo(costs.dtype).tiny)).any()):
        raise ArithmeticError("subnormal risk-scaled cost is outside the numerical profile")
    if float(scaled.detach().max()) < .5:
        increment = torch.expm1(scaled).mean()
        if bool((scaled > 0).any()) and float(increment.detach()) < torch.finfo(costs.dtype).tiny:
            raise ArithmeticError("risk increment is outside the numerical profile")
        result = torch.log1p(increment)/eta
    else:
        result = (torch.logsumexp(scaled, 0)-math.log(len(costs)))/eta
    if not bool(torch.isfinite(result)):
        raise ArithmeticError("root cost is not representable")
    return result
