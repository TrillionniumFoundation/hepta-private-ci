"""Fixed saved-state and legal-history fixtures; no optimizer or complete-tree call."""
import gzip
import json

import numpy as np
import torch

from conditional_credit import draw_batch
from model import JointLowCost
from path_math import Work, require
from selected_paths import draft, rollout
from selected_risk import leaf_indices
from selected_state import buffer_contract, named_parameters
from torch_objective import ConditionalCritic

STATE_SPECS = {
    'initial_8207': ('initial_8207.npz', None, 8207, 0),
    'final_8207': ('step600_8207.npz', 'step600_8207_global_rng.npz', 8207, 600),
    'initial_7103': ('initial_7103.npz', None, 7103, 0),
    'matched_8207': ('matched_8207.npz', 'matched_8207_global_rng.npz', 8207, 420),
}
LAYOUTS = {
    'no_t': ((0, 3, 4, 0), (3, 0, 4, 3)),
    'one_t': ((1, 0, 0, 0), (0, 0, 0, 0)),
    'four_t_same_initial': ((1, 2, 1, 2), (2, 1, 2, 1)),
    'four_t_distinct_initial': ((1, 2, 1, 2), (2, 1, 2, 1)),
    'mixed_rows': ((1, 0, 2, 3), (0, 2, 0, 1)),
    'correct_ti': ((2, 2, 2, 2), (2, 2, 2, 2)),
    'wrong_ti': ((2, 2, 2, 2), (2, 2, 2, 2)),
    'union_hole': ((0, 0, 0, 0), (1, 2, 0, 1)),
}
SAVED_CASES = (('initial_7103', 7103, 1), ('matched_8207', 8207, 421))


def arrays(path):
    with np.load(path, allow_pickle=False) as source:
        return {name: source[name].copy() for name in source.files}


def assets(root):
    saved = arrays(root/'data.npz')
    require({'id', 'x', 'target', 'label'} <= set(saved), 'Frozen training input fields')
    data = {name: torch.from_numpy(saved[name]).to(dtype=torch.int64 if name in ('id', 'label') else torch.float64)
            for name in ('id', 'x', 'target', 'label')}
    require(all(len(value) == 512 for value in data.values()), 'Frozen training input scope')
    return data, arrays(root/'generator.npz'), arrays(root/'actor.npz')


def restored(root, state, generator, actor):
    name, global_name, seed, step = STATE_SPECS[state]
    saved = arrays(root/name)
    metadata = json.loads(saved['metadata'].tobytes())
    torch.manual_seed(seed)
    model = JointLowCost(generator, actor)
    model.set_arm('joint')
    critic = ConditionalCritic().to(dtype=torch.float64)
    named = named_parameters(model, critic)
    require(len(named) == 22 and metadata['buffers'] == buffer_contract(model), 'Parameter/buffer identity')
    expected = {'metadata', 'sampling', 'batches'} | {'parameter::'+n for n in named}
    if step:
        expected |= {field+'::'+n for n in named for field in ('step', 'exp_avg', 'exp_avg_sq')}
        require(metadata['schema'] == 'hepta.ndu.selected-checkpoint.v1'
                and metadata['step'] == step and metadata['seed'] == seed, 'Saved checkpoint cursor')
        for n, parameter in named.items():
            for field in ('step', 'exp_avg', 'exp_avg_sq'):
                value = saved[field+'::'+n]
                require(value.shape == (() if field == 'step' else tuple(parameter.shape))
                        and value.dtype == (np.float32 if field == 'step' else np.float64)
                        and np.isfinite(value).all(), 'Saved Adam array layout')
            require(float(saved['step::'+n]) == step, 'Saved Adam clock')
    else:
        expected.add('global_torch_rng')
        require(metadata['adam_state'] == 'empty_before_first_update', 'Initial state contract')
    require(set(saved) == expected and saved['batches'].shape == (600, 32)
            and saved['batches'].dtype == np.int64 and (saved['batches'] >= 0).all()
            and (saved['batches'] < 512).all(), 'Saved state inventory/batch schedule')
    with torch.no_grad():
        for n, parameter in named.items():
            value = saved['parameter::'+n]
            require(value.shape == tuple(parameter.shape) and value.dtype == np.float64
                    and np.isfinite(value).all(), 'Saved parameter array')
            parameter.copy_(torch.from_numpy(value))
    global_state = saved['global_torch_rng'] if global_name is None else arrays(root/global_name)['state']
    require(global_state.dtype == saved['sampling'].dtype == np.uint8
            and global_state.ndim == saved['sampling'].ndim == 1, 'Saved RNG layout')
    torch.set_rng_state(torch.from_numpy(global_state))
    sampling = torch.Generator().set_state(torch.from_numpy(saved['sampling']))
    def forbidden(*args, **kwargs):
        raise AssertionError('Shared-image qualification entered a complete tree')
    model.tree = model.action_probabilities = forbidden
    return model, critic, sampling, saved['batches']


def forced_batch(model, inputs, labels, layout):
    require(len(inputs) == len(labels) == 2, 'Forced two-row fixture')
    work = Work(model)
    shared = draft(model, inputs, work)
    routes = torch.tensor(LAYOUTS[layout], dtype=torch.int64)
    menu = torch.tensor(((0, -1), (1, 0), (1, 2), (2, 0), (2, 1)), dtype=torch.int64)
    paths = []
    for lane in range(4):
        code = routes[:, lane]
        initial = torch.zeros(2, dtype=torch.int64) if layout == 'four_t_same_initial' else (torch.arange(2)+lane) % 10
        text = labels if layout == 'correct_ti' else (labels+1) % 10 if layout == 'wrong_ti' else (labels+lane) % 10
        text = torch.where((code == 1) | (code == 2) | (code == 4), text, -1)
        paths.append(rollout(model, shared, work, forced=dict(initial=initial, actions=menu[code], text=text), mode='forced'))
    require(torch.equal(torch.stack([p['route'] for p in paths], -1), routes), 'Forced route realization')
    return dict(shared=shared, work=work, paths=paths, scheme='forced_compatibility',
                sampled_forward_macs=work.macs, sampled_call_count=len(work.calls), consumed=False)


def saved_record(root, seed, step):
    with gzip.open(root/('draws_'+str(seed)+'.jsonl.gz'), 'rt') as stream:
        for position, line in enumerate(stream, 1):
            record = json.loads(line)
            require(record['step'] == position, 'Retained draw sequence')
            if position == step:
                return record
    raise ValueError('Missing fixed saved draw')


def replay_batch(model, inputs, sampling, record):
    require(sampling.get_state().numpy().tobytes().hex() == record['rng_before_hex'], 'Saved pre-draw RNG')
    batch = draw_batch(model, inputs, 4, sampling, 'iid_grid')
    require(batch['table']['cells'].tolist() == record['cells']
            and sampling.get_state().numpy().tobytes().hex() == record['rng_after_hex'], 'Saved grid/RNG replay')
    for key in ('route', 'token', 'inference_macs'):
        require(torch.stack([p[key] for p in batch['paths']], -1).tolist() == record[key], 'Saved path '+key)
    require(torch.stack([leaf_indices(p) for p in batch['paths']], -1).tolist() == record['leaf'], 'Saved terminal leaf')
    return batch
