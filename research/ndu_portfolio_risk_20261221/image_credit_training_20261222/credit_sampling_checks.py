"""Numeric proposal boundaries and actual selected-path/RNG preservation checks."""
from fractions import Fraction
import numpy as np
import torch
import selected_coupled
from conditional_credit import credit_losses, draw_batch
from credit_reference import instance
from coupled_uniforms import GRID_SIZE
from path_math import PathFailure, require, score
from proposal_masses import midpoint_masses
from selected_coupled import coupled_batch
from selected_risk import leaf_indices

TRAINING_PAIR = ('iid_grid', 'midpoint_q_integrand')


def training_contract(scheme, profile):
    if (scheme, profile) != TRAINING_PAIR:
        raise ValueError('This preregistered training profile is exactly iid_grid + midpoint_q_integrand')


def boundaries():
    rows = []
    probabilities = ((.5, .5), (.25, .5, .25), (0., .5, .5, 0.),
                     (2.0**-54, 1.0), (.125, .875))
    for values in probabilities:
        for size in (2, 4, 8, GRID_SIZE):
            p = torch.tensor([values], dtype=torch.float64, requires_grad=True)
            result = midpoint_masses(p, size)
            cdf = p.detach().cumsum(-1); cdf = cdf/cdf[:, -1:]
            if size <= 8:
                expected = [0]*len(values)
                for cell in range(size):
                    u = Fraction(2*cell+1, 2*size)
                    selected = sum(u >= Fraction.from_float(f) for f in cdf[0].tolist())
                    expected[selected] += 1
            else:
                endpoints = [0]
                for f in cdf[0].tolist():
                    v = size*Fraction.from_float(f)-Fraction(1, 2)
                    endpoints.append(min(size, max(0, (v.numerator+v.denominator-1)//v.denominator)))
                expected = [b-a for a, b in zip(endpoints, endpoints[1:])]
            require(result['counts'][0].tolist() == expected and not result['mass'].requires_grad,
                    'Numeric proposal mass mismatch')
            rows.append(dict(probability=values, grid=size, counts=expected,
                             positive_p_zero_q=result['positive_p_zero_q'][0].tolist()))
    failures = (([float('nan'), 1.], 4, torch.float64), ([-.1, 1.1], 4, torch.float64),
                ([0., 0.], 4, torch.float64), ([1., 2.0**-54], 4, torch.float64),
                ([float('inf'), 0.], 4, torch.float64), ([.5, .5], 3, torch.float64),
                ([.5, .5], 1 << 53, torch.float64), ([.5, .5], 4, torch.float32))
    rejected = []
    for index, (values, size, dtype) in enumerate(failures):
        try:
            midpoint_masses(torch.tensor([values], dtype=dtype), size)
        except (PathFailure, ValueError) as error:
            rejected.append(dict(case=index, error=type(error).__name__, message=str(error)))
        else:
            raise AssertionError('Invalid numeric case was accepted')
    training_contract(*TRAINING_PAIR)
    contract_rejections = []
    for pair in (('iid_grid', 'ideal_p'), ('lhs_grid', 'midpoint_q_integrand'),
                 ('multinomial', 'midpoint_q_integrand'), ('multinomial', 'ideal_p')):
        try:
            training_contract(*pair)
        except ValueError:
            contract_rejections.append(pair)
        else:
            raise AssertionError('Unregistered training pair accepted')
    require(len(rows) == 20 and len(rejected) == 8 and len(contract_rejections) == 4, 'Boundary plan')
    return dict(grid_cases=rows, rejected=rejected, training_pair=TRAINING_PAIR,
                training_pair_rejections=contract_rejections)


def same_tree(first, second):
    if isinstance(first, torch.Tensor):
        return isinstance(second, torch.Tensor) and first.dtype == second.dtype and torch.equal(first, second)
    if isinstance(first, dict):
        return isinstance(second, dict) and first.keys() == second.keys() and all(same_tree(first[k], second[k]) for k in first)
    if isinstance(first, (list, tuple)):
        return type(first) is type(second) and len(first) == len(second) and all(same_tree(a, b) for a, b in zip(first, second))
    return type(first) is type(second) and first == second


def save_path_tensors(path, rows):
    arrays = {}
    def visit(value, name):
        if isinstance(value, torch.Tensor):
            arrays[name] = value.detach().numpy()
        elif isinstance(value, dict):
            for key, item in value.items():
                visit(item, name+'/'+str(key))
        elif isinstance(value, (list, tuple)):
            for index, item in enumerate(value):
                visit(item, name+'/'+str(index))
    visit(rows, 'saved')
    with path.open('xb') as stream:
        np.savez_compressed(stream, **arrays)


def run_sampling(data, generator, actor, snapshots, output, state):
    outputs = []
    positions = torch.tensor((357, 8), dtype=torch.int64)
    x, target, label = (data[k][positions] for k in ('x', 'target', 'label'))
    for checkpoint_index, (checkpoint, snapshot) in enumerate(snapshots.items()):
        for scheme_index, scheme in enumerate(('iid_grid', 'lhs_grid')):
            first, first_critic = instance(generator, actor, snapshot)
            second, _ = instance(generator, actor, snapshot)
            seed = 962000+10*checkpoint_index+scheme_index
            rng = torch.Generator().manual_seed(seed)
            old_rng = torch.Generator().manual_seed(seed)
            state.update(sampling_checkpoint=checkpoint, sampling_scheme=scheme, sampling_seed=seed)
            batch = draw_batch(first, x, 4, rng, scheme)
            old_paths, original_rollout = [], selected_coupled.rollout
            def capture(*args, **kwargs):
                path = original_rollout(*args, **kwargs)
                old_paths.append(path)
                return path
            try:
                selected_coupled.rollout = capture
                old = coupled_batch(second, x, target, label, 4, old_rng, scheme)
            finally:
                selected_coupled.rollout = original_rollout
            archive = output/f'sampling_{checkpoint}_{scheme}.npz'
            save_path_tensors(archive, dict(candidate=batch['paths'], reference=old_paths,
                cells=batch['table']['cells'], reference_cells=old['sampling_cells'],
                rng_before=batch['generator_before'], rng_after=rng.get_state(), reference_rng_after=old_rng.get_state()))
            require(selected_coupled.rollout is original_rollout and same_tree(batch['paths'], old_paths),
                    'Original rollout field/row mapping differs')
            observed = dict(leaf=torch.stack([leaf_indices(p) for p in batch['paths']], -1),
                            route=torch.stack([p['route'] for p in batch['paths']], -1),
                            reward=torch.stack([score(p, target, label)['value'] for p in batch['paths']], -1),
                            log_probability=torch.stack([p['pi_logp'] for p in batch['paths']], -1),
                            inference_macs=torch.stack([p['inference_macs'] for p in batch['paths']], -1))
            require(all(torch.equal(value, old[name]) for name, value in observed.items())
                    and torch.equal(rng.get_state(), old_rng.get_state())
                    and torch.equal(batch['table']['cells'], old['sampling_cells'])
                    and batch['sampled_forward_macs'] == old['forward_macs'], 'Original selected replay differs')
            preserved = [{k: p[k].detach().clone() for k in ('token', 'image', 'inference_macs', 'pi_logp')}
                         for p in batch['paths']]
            global_rng, actual_rng = torch.get_rng_state().clone(), rng.get_state().clone()
            out = credit_losses(first, batch, target, label, first_critic(x), 'midpoint_q_integrand', 5)
            require(torch.equal(torch.get_rng_state(), global_rng) and torch.equal(rng.get_state(), actual_rng)
                    and all(torch.equal(p[k], row[k]) for p, row in zip(batch['paths'], preserved) for k in row),
                    'Counterfactual changed sampled path or RNG')
            outputs.append(dict(checkpoint=checkpoint, scheme=scheme, seed=seed, selected_paths=16,
                                tensors=archive.name, rollout_fields_and_rows_equal=True,
                                old_forward_macs=old['forward_macs'],
                                candidate_sampled_macs=out['sampled_forward_macs'],
                                candidate_credit_macs=out['credit_forward_macs'],
                                calls=out['calls'], critic_forward_macs=2*4128,
                                target_use='Original targets scored after draw_batch returned; no label argument to sampler'))
    require(len(outputs) == 4 and sum(x['selected_paths'] for x in outputs) == 64, 'Sampling replay plan')
    return outputs
