"""Synthetic sampling-graph qualification against the unchanged E2 oracle."""
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import torch

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import (
    InitialStatePortfolio, PATHS,
)
from .model import (SampleBatch, SampledInitialStatePortfolio, costs_from_labels,
                    gradient_surrogate, partition_gradient_surrogate, train_step)


def generator(seed):
    return torch.Generator().manual_seed(seed)


def flat_gradient(loss, model):
    parameters = list(model.parameters())
    values = torch.autograd.grad(loss, parameters, allow_unused=True)
    missing = [name for (name, _), value in zip(model.named_parameters(), values) if value is None]
    if missing:
        raise AssertionError("qualification batch did not connect parameters: "+str(missing))
    return torch.cat([(torch.zeros_like(p) if v is None else v).detach().flatten()
                      for p, v in zip(parameters, values)])


def close(actual, expected, tolerance=2e-12):
    error = float((actual-expected).abs().max())
    if error > tolerance or not math.isfinite(error):
        raise AssertionError(f"numerical mismatch: {error}")
    return error


def main():
    started = time.perf_counter()
    torch.set_num_threads(1)
    features = .3*torch.randn((4, 4, 5), dtype=torch.float64, generator=generator(721901))
    observed = torch.arange(4, dtype=torch.int64)
    exact = InitialStatePortfolio(5, 3, 2801).double()
    sampled = SampledInitialStatePortfolio(5, 3, 2801, horizon=2).double()
    for name, tensor in exact.state_dict().items():
        if not torch.equal(tensor, sampled.state_dict()[name]):
            raise AssertionError("parameter identities differ: "+name)
    with torch.no_grad():
        predictions, log_probabilities = exact.enumerate(features, observed)
        forced = sampled.sample(features.repeat_interleave(21, 0), observed.repeat_interleave(21),
                                generator=None, forced_paths=PATHS*4)
        reference_costs = exact.costs(features, observed, .02)[0].flatten()
        forced_errors = {
            'observed_modalities': observed.tolist(), 'paths_per_context': len(PATHS),
            'prediction_max_error': close(forced.predictions, predictions.reshape(84, 4, 5)),
            'log_law_max_error': close(forced.log_probabilities, log_probabilities.flatten()),
            'cost_max_error': close(costs_from_labels(forced, features.repeat_interleave(21, 0),
                                                      observed.repeat_interleave(21), .02), reference_costs),
            'probability_mass_error': float((forced.log_probabilities.exp().reshape(4, 21).sum(-1)-1).abs().max()),
        }
    try:
        gradient_surrogate(forced, reference_costs, 1.)
    except ValueError:
        pass
    else:
        raise AssertionError("forced paths admitted as on-policy samples")
    overflow_sample = SampleBatch(torch.empty(0), torch.tensor([-2.], dtype=torch.float64),
                                 torch.zeros(1, dtype=torch.int64), ((),), True, 0., 1.)
    try:
        gradient_surrogate(overflow_sample, torch.tensor([1e308], dtype=torch.float64), 0.)
    except ArithmeticError:
        pass
    else:
        raise AssertionError("nonfinite risk-neutral surrogate admitted")

    # Observed path frequencies weight the independent E2 21-leaf graph.
    # Its full gradient is compared to actual sampled execution, not to a
    # second invocation of the sampler's gradient-surrogate implementation.
    gradient_checks = []
    for eta, mode in ((0., 'root_ratio'), (1., 'root_ratio'), (1e-8, 'root_ratio'), (1., 'partition')):
        draw = sampled.sample(features.repeat_interleave(97, 0), observed.repeat_interleave(97), generator=generator(721902))
        costs = costs_from_labels(draw, features.repeat_interleave(97, 0), observed.repeat_interleave(97), .02)
        frequencies = torch.tensor([[draw.paths[i*97:(i+1)*97].count(path)/(4*97)
                                     for path in PATHS] for i in range(4)], dtype=torch.float64)
        if mode == 'partition':
            surrogate, estimate = partition_gradient_surrogate(draw, costs, eta, fixed_shift=.25)
        else:
            surrogate, estimate = gradient_surrogate(draw, costs, eta)
        actual = flat_gradient(surrogate, sampled)
        c, log_q, _ = exact.costs(features, observed, .02)
        if eta == 0:
            expected_surrogate = (frequencies*c + (frequencies*c).detach()*log_q).sum()
            expected_value = (frequencies*c).sum().detach()
        else:
            weights = (eta*c).exp()
            normalizer = (frequencies*weights).sum()
            divisor = normalizer if mode == 'root_ratio' else math.exp(eta*.25)
            path_coefficients = frequencies*weights/divisor
            score_coefficients = frequencies*torch.expm1(eta*c)/(eta*divisor)
            expected_surrogate = (path_coefficients.detach()*c + score_coefficients.detach()*log_q).sum()
            expected_value = torch.log1p((frequencies*torch.expm1(eta*c)).sum())/eta
        gradient_checks.append({'eta': eta, 'mode': mode,
            'observed_modalities': observed.tolist(), 'sampled_paths': len(draw.paths),
            'connected_parameter_tensors': len(list(sampled.parameters())),
            'parameter_gradient_max_error': close(actual, flat_gradient(expected_surrogate, exact)),
            'empirical_root_cost_max_error': close(estimate, expected_value.detach(), 2e-9)})

    long_model = SampledInitialStatePortfolio(5, 3, 2801, horizon=32).double()
    paths = (tuple(i % 4 for i in range(32)), (3, 0, 2, 1, 3, 0, 2))
    with torch.no_grad():
        long_forced = long_model.sample(features[:2], observed[:2],
                                        generator=None, forced_paths=paths)
        independent, independent_log_laws = [], []
        for row, path in enumerate(paths):
            context, state = long_model.encode(features[row:row+1], observed[row:row+1])
            log_law = torch.zeros((), dtype=state.dtype)
            for step, mode in enumerate(path):
                log_law = log_law + long_model.log_policy(context, state, step)[0, mode+1]
                previous = state
                state = long_model.refine(context, state, mode, step)
                if not all(torch.equal(previous[:, m], state[:, m]) for m in range(4) if m != mode):
                    raise AssertionError("unselected modality changed")
            if len(path) < long_model.horizon:
                log_law = log_law + long_model.log_policy(context, state, len(path))[0, 0]
            independent.append(long_model.decode(state)[0])
            independent_log_laws.append(log_law)
        long_error = close(long_forced.predictions, torch.stack(independent))
        long_law_error = close(long_forced.log_probabilities, torch.stack(independent_log_laws))
        original = features.repeat_interleave(32, 0)
        input_modes = observed.repeat_interleave(32)
        changed = original.clone()
        hidden_mask = 1-torch.nn.functional.one_hot(input_modes, 4)
        changed += 100*hidden_mask[:, :, None]
        a = long_model.sample(original, input_modes, generator=generator(721903))
        b = long_model.sample(changed, input_modes, generator=generator(721903))
        if (a.paths != b.paths or not torch.equal(a.predictions, b.predictions)
                or not torch.equal(a.log_probabilities, b.log_probabilities)):
            raise AssertionError("hidden labels influenced causal generation")
        if long_forced.paths != paths or long_forced.steps.tolist() != [32, 7]:
            raise AssertionError("stopped path or horizon accounting mismatch")
        if long_forced.state_minimum < -1e-12 or long_forced.state_maximum > 1+1e-12:
            raise AssertionError("hidden-state box violation")
    try:
        long_model.costs(features, observed, .02)
    except ValueError:
        pass
    else:
        raise AssertionError("two-step enumeration used for a longer horizon")

    trainer = SampledInitialStatePortfolio(5, 3, 2801, horizon=4).double()
    bank = .3*torch.randn((4, 4, 5), dtype=torch.float64, generator=generator(721904))
    indices = torch.randint(4, (128,), generator=generator(721905))
    previous = torch.cat([p.detach().flatten().clone() for p in trainer.parameters()])
    update = train_step(trainer, bank[indices], indices, torch.optim.SGD(trainer.parameters(), lr=.001),
                        eta=1., step_price=.02, generator=generator(721906), objective_mode='partition')
    following = torch.cat([p.detach().flatten() for p in trainer.parameters()])
    update['parameter_displacement_norm'] = float((following-previous).norm())
    if not torch.isfinite(following).all() or update['parameter_displacement_norm'] <= 0:
        raise AssertionError("actual training update failed")
    if update['gradient_tensors'] != update['parameter_tensors'] or update['gradient_missing_names']:
        raise AssertionError("qualification update did not connect every model parameter")

    folder = Path(__file__).resolve().parent
    repo = folder.parents[2]
    sources = [folder/'model.py', folder/'qualify.py',
               folder.parent/'initial_state_hcsn_20261228/model.py',
               repo/'tools/hcsn/direct_stem_20261227/upstream/model.py',
               repo/'tools/hcsn/direct_stem_20261227/upstream/config.py']
    result = {'schema': 'hepta.hcsn-sampled-training-qualification.v1',
              'scope': 'Public synthetic feature-domain functional qualification; no natural model quality claim',
              'runtime': {'python': platform.python_version(), 'torch': torch.__version__, 'device': 'cpu'},
              'source_sha256': {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
              'exhaustive_horizon2_equivalence': forced_errors, 'full_parameter_gradient_checks': gradient_checks,
              'long_horizon': {'horizon': 32, 'forced_steps': long_forced.steps.tolist(),
                               'sequential_comparison_max_error': long_error,
                               'sequential_log_law_max_error': long_law_error,
                               'state_minimum': long_forced.state_minimum, 'state_maximum': long_forced.state_maximum,
                               'hidden_label_invariance_requests': 128,
                               'hidden_label_invariance_observed_modalities': observed.tolist(),
                               'hidden_label_log_law_invariant': True, 'unselected_states_preserved': True},
              'numerical_guards': {'risk_neutral_overflow_rejected': True},
              'actual_four_step_training_update': update,
              'limitations': ['Normalized root gradients have finite-batch bias',
                              'Partition gradients require fixed objective, risk, input law and shift',
                              'IID sampling and differentiation assumptions are caller obligations',
                              'No natural decoder, encoder-graph training or hard-reset event gradient',
                              'No full F64 error guarantee or performance superiority claim'],
              'elapsed_seconds': time.perf_counter()-started}
    (folder/'QUALIFICATION.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'status': 'passed', 'elapsed_seconds': result['elapsed_seconds'],
                      'full_parameter_gradient_checks': gradient_checks, 'training_update': update}))


if __name__ == '__main__':
    main()
