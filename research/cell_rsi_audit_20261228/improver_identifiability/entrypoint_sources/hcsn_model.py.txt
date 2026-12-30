"""Causal finite-horizon sampling and root-CE gradient surrogates for E2.

This extends the frozen E2 feature model; it does not generate natural media.
Discrete stopped-path support is fixed throughout parameter differentiation.
"""
from dataclasses import dataclass
import math

import torch

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import (
    InitialStatePortfolio, feature_loss,
)
from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients


@dataclass
class SampleBatch:
    predictions: torch.Tensor
    log_probabilities: torch.Tensor
    steps: torch.Tensor
    paths: tuple
    on_policy: bool
    state_minimum: float
    state_maximum: float


class SampledInitialStatePortfolio(InitialStatePortfolio):
    """Same parameterization as E2, with a declared 1..128 action horizon.

    Time features are step/horizon. At horizon=2 all E2 stopped paths and
    their probabilities coincide. No continuation enumeration is performed.
    """
    def __init__(self, dimension, width=12, seed=2801, horizon=2):
        if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 128:
            raise ValueError("horizon must be an integer in [1,128]")
        super().__init__(dimension, width, seed)
        self.horizon = horizon

    def state_features(self, context, state, steps):
        return torch.cat((context, state.flatten(1),
                          torch.full_like(context[:, :1], steps/self.horizon)), dim=-1)

    def enumerate(self, features, observed):
        if self.horizon != 2:
            raise ValueError("the inherited exact enumerator is restricted to horizon=2")
        return super().enumerate(features, observed)

    def run(self, features, observed, path=None, *, policy='greedy', generator=None):
        if self.horizon != 2:
            raise ValueError("use sample() for the configured horizon; legacy run() has horizon=2")
        return super().run(features, observed, path, policy=policy, generator=generator)

    def log_policy(self, context, state, steps):
        if not 0 <= steps < self.horizon:
            raise ValueError("actor call outside the declared horizon")
        return self.actor(self.state_features(context, state, steps)).log_softmax(-1)

    def refine(self, context, state, mode, steps):
        if mode not in range(4) or not 0 <= steps < self.horizon:
            raise ValueError("refinement outside the declared action contract")
        drive, time = self.rates[mode](self.state_features(context, state, steps)).chunk(2, -1)
        coefficients = affine_coefficients(drive, time, .05, .8)
        boundary, ready = state[:, mode].unbind(1)
        updated = torch.stack((coefficients['db']*boundary + coefficients['g']*ready + coefficients['rb'],
                               coefficients['da']*ready + coefficients['ra']), dim=1)
        return torch.stack([updated if m == mode else state[:, m] for m in range(4)], dim=1)

    def sample(self, features, observed, *, generator, forced_paths=None):
        """One real stopped path per row, with its differentiable log law.

        Only the observed input modality enters encode(). Hidden features can
        later label the training loss. Forced paths are an evaluation facility
        and are explicitly rejected by the on-policy surrogate below.
        """
        if forced_paths is None and not isinstance(generator, torch.Generator):
            raise ValueError("an explicit torch Generator is required for on-policy sampling")
        context, state = self.encode(features, observed)
        batch = len(features)
        if forced_paths is not None:
            if len(forced_paths) != batch:
                raise ValueError("one forced path per input required")
            forced_paths = tuple(tuple(path) for path in forced_paths)
            if any(len(path) > self.horizon or any(isinstance(m, bool) or not isinstance(m, int)
                       or m not in range(4) for m in path) for path in forced_paths):
                raise ValueError("invalid forced path")
        active = torch.ones(batch, dtype=torch.bool, device=state.device)
        steps = torch.zeros(batch, dtype=torch.int64, device=state.device)
        log_probability = torch.zeros(batch, dtype=state.dtype, device=state.device)
        paths = [[] for _ in range(batch)]
        minimum, maximum = float(state.detach().min()), float(state.detach().max())
        for step in range(self.horizon):
            indices = active.nonzero(as_tuple=False).flatten()
            if not len(indices):
                break
            log_policy = self.log_policy(context[indices], state[indices], step)
            if forced_paths is None:
                choices = torch.multinomial(log_policy.exp(), 1, generator=generator).flatten()
            else:
                choices = torch.tensor([forced_paths[i][step]+1 if step < len(forced_paths[i]) else 0
                                        for i in indices.tolist()], dtype=torch.int64, device=state.device)
            chosen_log = log_policy.gather(1, choices[:, None]).flatten()
            log_probability = log_probability.index_add(0, indices, chosen_log)
            active = active.clone()
            active[indices[choices == 0]] = False
            for mode in range(4):
                selected = indices[choices == mode+1]
                if not len(selected):
                    continue
                replacement = self.refine(context[selected], state[selected], mode, step)
                state = state.index_copy(0, selected, replacement)
                steps = steps.index_add(0, selected, torch.ones_like(selected))
                for i in selected.tolist():
                    paths[i].append(mode)
            minimum = min(minimum, float(state.detach().min()))
            maximum = max(maximum, float(state.detach().max()))
        prediction = self.decode(state)
        return SampleBatch(prediction, log_probability, steps, tuple(map(tuple, paths)),
                           forced_paths is None, minimum, maximum)


def costs_from_labels(sample, targets, observed, step_price):
    if not math.isfinite(step_price) or step_price < 0:
        raise ValueError("finite nonnegative physical-step utility price required")
    error = feature_loss(sample.predictions, targets, observed)
    return error + step_price*sample.steps.to(dtype=error.dtype)


def gradient_surrogate(sample, costs, eta, *, cost_anchor=0.0):
    """Return (gradient-only surrogate, detached empirical root-cost value).

    Fresh IID on-policy rows at one frozen parameter snapshot are required by
    the statistical argument; this structural guard does not prove that fact.
    For eta>0 the normalized ratio is generally biased at finite batch size.
    A fixed constant score baseline reduces the small-eta cancellation.
    Eta=0 uses the separate expected-cost likelihood-ratio expression.
    """
    if not sample.on_policy:
        raise ValueError("forced paths are not on-policy training samples")
    if costs.ndim != 1 or costs.shape != sample.log_probabilities.shape or not len(costs):
        raise ValueError("one scalar cost and log probability per sampled input required")
    if (costs.dtype not in (torch.float32, torch.float64)
            or costs.dtype != sample.log_probabilities.dtype
            or costs.device != sample.log_probabilities.device):
        raise ValueError("matching F32/F64 cost and score tensors required")
    if (not isinstance(eta, (int, float)) or isinstance(eta, bool)
            or not isinstance(cost_anchor, (int, float)) or isinstance(cost_anchor, bool)
            or not math.isfinite(eta) or eta < 0 or not math.isfinite(cost_anchor)):
        raise ValueError("finite nonnegative risk and fixed finite cost anchor required")
    if not bool(torch.isfinite(costs).all()) or not bool(torch.isfinite(sample.log_probabilities).all()):
        raise ValueError("finite costs and log probabilities required")
    if eta == 0:
        surrogate = (costs + (costs.detach()-cost_anchor)*sample.log_probabilities).mean()
        estimate = costs.detach().mean()
        if not bool(torch.isfinite(surrogate)) or not bool(torch.isfinite(estimate)):
            raise ArithmeticError("surrogate or empirical expected cost is not finite")
        return surrogate, estimate
    if bool((costs.detach() < cost_anchor).any()):
        raise ValueError("positive-risk numerical profile requires cost >= fixed anchor")
    tiny = torch.finfo(costs.dtype).tiny
    if eta < tiny:
        raise ArithmeticError("subnormal risk parameter is outside this numerical profile")
    log_weights = eta*(costs-cost_anchor)
    if not bool(torch.isfinite(log_weights).all()):
        raise ArithmeticError("risk-scaled costs exceed the numerical profile")
    if bool(((costs.detach() > cost_anchor) & (log_weights.detach() < tiny)).any()):
        raise ArithmeticError("subnormal risk-scaled cost is outside this numerical profile")
    normalized = log_weights.detach().softmax(0)
    # E[score]=0, so subtracting a fixed 1/eta score term from the
    # partition-gradient numerator preserves its expectation. expm1 resolves
    # small positive risks without subtracting two almost-equal weights.
    score_coefficients = normalized * (-torch.expm1(-log_weights.detach())) / eta
    surrogate = (normalized*costs + score_coefficients*sample.log_probabilities).sum()
    if float(log_weights.detach().max()) < .5:
        increment = torch.expm1(log_weights.detach()).mean()
        if bool((log_weights.detach() > 0).any()) and float(increment) < tiny:
            raise ArithmeticError("weighted risk increment is outside this numerical profile")
        estimate = cost_anchor + torch.log1p(increment)/eta
    else:
        estimate = cost_anchor + (torch.logsumexp(log_weights.detach(), 0)-math.log(len(costs)))/eta
    if not bool(torch.isfinite(surrogate)) or not bool(torch.isfinite(estimate)):
        raise ArithmeticError("surrogate or empirical root cost is not finite")
    return surrogate, estimate


def partition_gradient_surrogate(sample, costs, eta, *, fixed_shift=0.0):
    """Gradient-only surrogate for exp(eta*(C-fixed_shift))/eta expectation.

    For fixed eta>0, input law, objective and shift, its exact minima and
    stationary points equal those of root cost. Its fresh-sample gradient is
    unbiased in real arithmetic under the stated differentiation conditions.
    The fixed shift may not be fitted to this batch or differentiated.
    """
    if (not isinstance(fixed_shift, (int, float)) or isinstance(fixed_shift, bool)
            or not math.isfinite(fixed_shift) or eta <= 0):
        raise ValueError("fixed finite shift and strictly positive risk required")
    normalized, estimate = gradient_surrogate(sample, costs, eta)
    log_scale = eta*(estimate-fixed_shift)
    limits = torch.finfo(costs.dtype)
    if not math.log(limits.tiny) <= float(log_scale) <= math.log(limits.max)-1:
        raise ArithmeticError("partition gradient scaling is outside this numerical profile")
    surrogate = log_scale.exp().detach()*normalized
    if not bool(torch.isfinite(surrogate)):
        raise ArithmeticError("partition gradient surrogate is not finite")
    return surrogate, estimate


def train_step(model, features, observed, optimizer, *, eta, step_price, generator,
               objective_mode='partition', fixed_shift=0.0):
    """One actual all-parameter update at one frozen sampling snapshot.

    The caller supplies fresh IID input rows under the declared input law and
    serializes updates. Optimizer transformations remain explicit. The root-
    ratio option has finite-batch bias; the partition option uses a fixed shift.
    """
    parameters = list(model.parameters())
    selected = [parameter for group in optimizer.param_groups for parameter in group['params']]
    if (not all(parameter.requires_grad for parameter in parameters)
            or len(selected) != len(parameters)
            or {id(parameter) for parameter in selected} != {id(parameter) for parameter in parameters}):
        raise ValueError("this training profile requires exactly all trainable model parameters")
    optimizer.zero_grad(set_to_none=True)
    sample = model.sample(features, observed, generator=generator)
    costs = costs_from_labels(sample, features, observed, step_price)
    if objective_mode == 'partition':
        surrogate, estimate = partition_gradient_surrogate(sample, costs, eta, fixed_shift=fixed_shift)
    elif objective_mode == 'root_ratio':
        surrogate, estimate = gradient_surrogate(sample, costs, eta)
    else:
        raise ValueError("objective_mode must be partition or root_ratio")
    surrogate.backward()
    gradients = [parameter.grad for parameter in parameters if parameter.grad is not None]
    if not gradients or any(not bool(torch.isfinite(gradient).all()) for gradient in gradients):
        raise ArithmeticError("nonfinite or missing total gradient")
    norm = math.sqrt(sum(float(gradient.detach().double().square().sum()) for gradient in gradients))
    if not math.isfinite(norm):
        raise ArithmeticError("gradient norm exceeds the numerical profile")
    optimizer.step()
    return {'objective_mode': objective_mode, 'fixed_shift': fixed_shift,
            'sample_count': len(features), 'mean_refinements': float(sample.steps.double().mean()),
            'sample_root_cost': float(estimate), 'gradient_norm': norm,
            'parameter_tensors': len(parameters), 'gradient_tensors': len(gradients),
            'gradient_missing_names': [name for name, parameter in model.named_parameters()
                                       if parameter.grad is None]}
