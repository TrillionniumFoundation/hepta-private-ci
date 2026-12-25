"""Frozen baseline bytes, matched initial state, and complete closed checkpoints."""
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from model import JointLowCost
from selected_state import (buffer_contract, named_parameters, optimizer_contract,
                            restore_checkpoint, save_checkpoint)
from torch_objective import ConditionalCritic


def identity(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Expected a regular nonlink file: '+str(path))
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def digest(value):
    return hashlib.sha256(value.detach().cpu().numpy().tobytes()).hexdigest()


def verify(root):
    freeze = json.loads((root/'SOURCE_FREEZE.json').read_text())
    if freeze['schema'] != 'hepta.ndu.credit-training.freeze.v1':
        raise ValueError('Wrong training freeze')
    files = {**freeze['sources'], **freeze['inputs']}
    observed = {}
    for name, expected in files.items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Nonlocal frozen path')
        observed[name] = identity(root/name)
        if observed[name] != expected:
            raise ValueError('Changed training input: '+name)
    actual = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
    if actual != set(files)|{'SOURCE_FREEZE.json'} or any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('Training source closure differs')
    return dict(files=observed, freeze=identity(root/'SOURCE_FREEZE.json'), plan=freeze['plan'])


def baseline(root, seed, budget):
    folder = root/'baselines'/str(seed)
    manifest = json.loads((folder/'MANIFEST.json').read_text())
    for name in ('RESULT.json', 'INITIAL_STATE.npz', 'updates.jsonl', 'timings.jsonl'):
        if identity(folder/name) != manifest[name]:
            raise ValueError('Changed retained baseline member')
    result = json.loads((folder/'RESULT.json').read_text())
    rows = [json.loads(line) for line in (folder/'updates.jsonl').read_text().splitlines()]
    if (result['seed'] != seed or result['arm'] != 'iid_zero' or not result['completed']
            or result['updates'] != 600 or len(rows) != 600 or result['selected_paths'] != 76800):
        raise ValueError('Baseline scope differs')
    for step, row in enumerate(rows, 1):
        if (row['step'] != step or row['seed'] != seed or row['arm'] != 'iid_zero'
                or row['full_tree_calls'] or len(row['adam_clocks']) != 22
                or any(value != step for value in row['adam_clocks'].values())):
            raise ValueError('Baseline update/Adam sequence differs')
    cost = sum(row['generator_actor_forward_macs']+row['critic_forward_macs'] for row in rows)
    if cost != budget or cost != sum(result['totals'][key] for key in
                                     ('generator_actor_forward_macs', 'critic_forward_macs')):
        raise ValueError('Fixed baseline forward budget differs')
    return result, folder


def initialization(generator_arrays, actor_arrays, seed):
    """The unchanged initialization body of the retained selected_train module."""
    torch.manual_seed(seed)
    model = JointLowCost(generator_arrays, actor_arrays)
    model.set_arm('joint')
    critic = ConditionalCritic().to(dtype=torch.float64)
    groups = [dict(params=list(model.theta.values()), lr=1e-4),
              dict(params=[model.alpha, model.beta], lr=3e-4),
              dict(params=list(critic.parameters()), lr=1e-3)]
    optimizer = torch.optim.Adam(groups, foreach=False, fused=False)
    sampling = torch.Generator().manual_seed(seed+10000)
    return model, critic, optimizer, sampling


def load_inputs(root):
    with np.load(root/'data.npz', allow_pickle=False) as source:
        data = {name: torch.from_numpy(source[name]).to(
            dtype=torch.int64 if name in ('id', 'label') else torch.float64) for name in source.files}
    arrays = []
    for name in ('generator.npz', 'actor.npz'):
        with np.load(root/name, allow_pickle=False) as source:
            arrays.append({key: source[key].copy() for key in source.files})
    return data, *arrays


def initial_state(path, old, model, critic, optimizer, sampling, batches):
    named = named_parameters(model, critic)
    arrays = {'parameter::'+name: value.detach().numpy().copy() for name, value in named.items()}
    arrays.update(sampling=sampling.get_state().numpy(), global_torch_rng=torch.get_rng_state().numpy(), batches=batches)
    metadata = dict(optimizer=optimizer_contract(optimizer, named), buffers=buffer_contract(model),
                    adam_state='empty_before_first_update', parameters={n: digest(p) for n, p in named.items()},
                    sampling_sha256=digest(sampling.get_state()), global_rng_sha256=digest(torch.get_rng_state()),
                    batches_sha256=hashlib.sha256(batches.tobytes()).hexdigest())
    if optimizer.state or len(named) != 22:
        raise ValueError('Initial Adam or parameter inventory differs')
    arrays['metadata'] = np.frombuffer(json.dumps(metadata, sort_keys=True).encode(), dtype=np.uint8)
    with np.load(old, allow_pickle=False) as source:
        if set(source.files) != set(arrays):
            raise ValueError('Baseline initial array inventory differs')
        for name, value in arrays.items():
            if value.shape != source[name].shape or value.dtype != source[name].dtype or not np.array_equal(value, source[name]):
                raise ValueError('Baseline initial state differs: '+name)
    with path.open('xb') as stream:
        np.savez_compressed(stream, **arrays)
    return metadata, {name: value.detach().clone() for name, value in named.items()}


def checkpoint(folder, stem, model, critic, optimizer, rng, batches, step, seed):
    if step == 0:
        with (folder/(stem+'.npz')).open('xb') as stream:
            stream.write((folder/'INITIAL_STATE.npz').read_bytes())
    else:
        save_checkpoint(folder/(stem+'.npz'), model, critic, optimizer, rng, batches, step, seed)
    with (folder/(stem+'_GLOBAL_RNG.npz')).open('xb') as stream:
        np.savez(stream, state=torch.get_rng_state().numpy())
    return dict(step=step, checkpoint=identity(folder/(stem+'.npz')),
                global_rng=identity(folder/(stem+'_GLOBAL_RNG.npz')), sampling_sha256=digest(rng.get_state()))


def load_closed(folder, stem, step, generator, actor, seed, batches):
    model, critic, optimizer, sampling = initialization(generator, actor, seed)
    if step == 0:
        with np.load(folder/(stem+'.npz'), allow_pickle=False) as source:
            for name, parameter in named_parameters(model, critic).items():
                if not np.array_equal(parameter.detach().numpy(), source['parameter::'+name]):
                    raise ValueError('Step-zero diagnostic state differs')
            if not np.array_equal(batches, source['batches']):
                raise ValueError('Step-zero batches differ')
            sampling.set_state(torch.from_numpy(source['sampling'].copy()))
    else:
        metadata, saved_batches = restore_checkpoint(folder/(stem+'.npz'), model, critic, optimizer, sampling)
        if metadata['step'] != step or metadata['seed'] != seed or not np.array_equal(saved_batches, batches):
            raise ValueError('Closed diagnostic state differs')
    with np.load(folder/(stem+'_GLOBAL_RNG.npz'), allow_pickle=False) as source:
        torch.set_rng_state(torch.from_numpy(source['state'].copy()))
    return model, critic
