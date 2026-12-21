"""Fixed source/input identities and CPU runtime for the proposed selected-path study."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np
import torch
from estimators import ARMS
from path_math import require

HERE = Path(__file__).resolve().parent
SOURCES = ('DESIGN_ZH.md', 'PROTOCOL_CANDIDATE.md', 'PATH_API.md', 'QUALIFICATION_PROTOCOL.md',
    'path_math.py', 'selected_paths.py', 'estimators.py', 'experiment_io.py',
    'qualification_paths.py', 'qualification_gradients.py', 'qualification_baselines.py',
    'qualify.py', 'complete_diagnostics.py', 'training_state.py', 'train.py')
SEEDS = (1103, 2207, 3301)
REFERENCE = dict(bytes=9383, sha256='a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891')
INPUTS = {
 'train.npz': dict(bytes=211074, sha256='912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5'),
 'generator_1103.npz': dict(bytes=63135, sha256='f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5'),
 'generator_2207.npz': dict(bytes=63092, sha256='605ff058ed4c02f375e159d3c9ffdd8287ce5e92f067687e07deff76c8a72070'),
 'generator_3301.npz': dict(bytes=63069, sha256='24bf2abf02cf870087282be435ecb0fde70fb9ec972f35e33a315ac66d382e0e'),
 'actor_1103.npz': dict(bytes=13456, sha256='3bd5b97faaf6f344350d8eed2006311025500e91ba56836fee80904f73b58918'),
 'actor_2207.npz': dict(bytes=13459, sha256='1da294f20f6d93200968ed0e7f050736c820ec59bdf0a11d138be704c7f1f3a2'),
 'actor_3301.npz': dict(bytes=13453, sha256='80997e6b7ca57fdc90460ecde1476581270d3cb715b6474c28fd33b4c2684144')}
PLAN = dict(seeds=list(SEEDS), arms=list(ARMS), steps=600, batch_size=64, replicas=2,
    batch_seed_offset=1200000, sample_seed_offsets=[2100000, 12100000], greedy_seed_offset=22100000,
    theta_lr=1e-4, phi_lr=1e-3, adam_betas=[0.9, 0.999], adam_epsilon=1e-8, weight_decay=0,
    training_rows=1078, qualification_rows=[0, 1], qualification_ids=[1059, 205],
    budget=18000, actor_macs=288, fee=5e-6, span=1.04208, dtype='float64',
    probability_atol=2e-10, logprob_atol=2e-10, feature_atol=2e-11, reward_atol=2e-12, objective_atol=2e-10,
    mass_atol=2e-13, gradient_atol=2e-9, gradient_rtol=2e-8,
    difference_steps=[1e-5, 3e-6], difference_atol=5e-9, difference_rtol=2e-5,
    direction_seed_offset=1300000, intraop_threads=2, interop_threads=1,
    qualification_wait_seconds=900, training_wait_seconds=7200,
    total_fits=9, total_updates=5400, total_pi_training_paths=691200, extra_greedy_training_paths=0,
    forced_qualification_paths=1920, sampled_pi_qualification_paths=12, greedy_qualification_paths=6)


def identity(path):
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), 'Expected owned regular artifact')
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def dump(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def npz(path, values):
    with Path(path).open('xb') as f:
        np.savez_compressed(f, **values)


def arrays(path):
    with np.load(path, allow_pickle=False) as a:
        return {k: a[k].copy() for k in a.files}


def tensor(value):
    return torch.from_numpy(np.asarray(value, dtype=np.float64).copy())


def options(description):
    p = argparse.ArgumentParser(description)
    for name in ('inputs', 'reference-model', 'runtime-prefix', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--freeze-sha256', required=True)
    p.add_argument('--publication', required=True)
    return p


def verify(args):
    freeze = HERE/'SOURCE_FREEZE.json'
    require(identity(freeze)['sha256'] == args.freeze_sha256, 'Source freeze mismatch')
    stored = json.loads(freeze.read_bytes())
    require(stored['schema'] == 'hepta.selected-trajectory-training.freeze.v1'
            and stored['plan'] == PLAN and set(stored['sources']) == set(SOURCES)
            and stored['inputs'] == INPUTS and stored['reference_model'] == REFERENCE, 'Different scientific contract')
    observed = dict(source_freeze=identity(freeze), sources={}, inputs={}, reference_model=identity(args.reference_model))
    for name in SOURCES:
        observed['sources'][name] = identity(HERE/name)
        require(observed['sources'][name] == stored['sources'][name], 'Source changed: '+name)
    for name, expected in INPUTS.items():
        observed['inputs'][name] = identity(args.inputs/name)
        require(observed['inputs'][name] == expected, 'Fixed input changed: '+name)
    require(observed['reference_model'] == REFERENCE, 'Wrong independent complete-tree source')
    require(len(args.publication) == 40 and all(c in '0123456789abcdef' for c in args.publication), 'Published source identity')
    return observed


def runtime(prefix):
    require(sys.version_info[:3] == (3, 14, 4) and np.__version__ == '2.3.5'
            and torch.__version__ == '2.14.0+cpu', 'Fixed CPU toolchain required')
    require(Path(sys.prefix).resolve() == prefix.resolve() and torch.version.cuda is None
            and torch.version.hip is None, 'Unexpected interpreter/accelerator environment')
    modules = {n: str(Path(m.__file__).resolve()) for n, m in (('numpy', np), ('torch', torch))}
    require(all(Path(p).is_relative_to(prefix.resolve()) for p in modules.values()), 'Module outside isolated runtime')
    torch.set_num_threads(PLAN['intraop_threads'])
    torch.set_num_interop_threads(PLAN['interop_threads'])
    torch.use_deterministic_algorithms(True)
    require(torch.get_default_device().type == 'cpu', 'Non-CPU default device')
    return dict(python=sys.version, executable=sys.executable, prefix=str(prefix.resolve()), modules=modules,
        numpy=np.__version__, torch=torch.__version__, intraop=torch.get_num_threads(),
        interop=torch.get_num_interop_threads(), deterministic=torch.are_deterministic_algorithms_enabled())


def model_class(path):
    require(identity(path) == REFERENCE, 'Unverified reference import')
    spec = importlib.util.spec_from_file_location('hepta_selected_complete_reference', path)
    require(spec is not None and spec.loader is not None, 'Reference import specification')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == path.resolve(), 'Reference module origin')
    return module.JointLowCost


def initial(inputs, seed, cls):
    require(seed in SEEDS, 'Unknown initialization seed')
    generator, actor = arrays(inputs/f'generator_{seed}.npz'), arrays(inputs/f'actor_{seed}.npz')
    require(all(v.dtype.kind == 'f' and np.isfinite(v).all() for v in (*generator.values(), *actor.values())),
            'Invalid retained initialization')
    model = cls(generator, actor)
    model.set_arm('joint')
    require(len(list(model.parameters())) == 18 and len(model.theta) == 16
            and all(p.requires_grad and p.dtype == torch.float64 and p.device.type == 'cpu' for p in model.parameters()),
            'All joint parameter groups required')
    return model


def read_training(root):
    data = arrays(root/'train.npz')
    require(set(data) == {'x', 'target', 'label', 'id'}, 'Training archive fields')
    for name, width in (('x', 128), ('target', 64)):
        x = data[name]
        require(x.dtype == np.float32 and x.shape == (1078, width) and np.isfinite(x).all()
                and ((x >= 0) & (x <= 1)).all(), 'Training array layout: '+name)
    require(np.isin(data['x'][:, 64:], [0, 1]).all(), 'Observed-mask bits')
    for name in ('id', 'label'):
        require(data[name].dtype == np.int64 and data[name].shape == (1078,), 'Training integer layout')
    require(np.isin(data['label'], np.arange(10)).all() and len(np.unique(data['id'])) == 1078
            and ((data['id'] >= 0) & (data['id'] < 1797)).all()
            and data['id'][:2].tolist() == PLAN['qualification_ids'], 'Fixed training identities')
    return data


def batch(data, rows):
    return tensor(data['x'][rows]), tensor(data['target'][rows]), torch.from_numpy(data['label'][rows].copy())


def state_arrays(model):
    return {name: value.detach().cpu().numpy().copy() for name, value in model.state_dict().items()}


def state_identity(model):
    result = {}
    for name, value in state_arrays(model).items():
        result[name] = dict(shape=list(value.shape), dtype=value.dtype.str,
                            sha256=hashlib.sha256(value.tobytes(order='C')).hexdigest())
    return result


def manifest(root):
    root = Path(root)
    files = {p.relative_to(root).as_posix(): identity(p) for p in sorted(root.rglob('*')) if p.is_file()}
    dump(root/'MANIFEST.json', files)
    return files


def new_output(args):
    for protected in (HERE, args.inputs, args.reference_model.parent, args.runtime_prefix):
        require(not args.output.resolve().is_relative_to(protected.resolve()), 'Output must be isolated')
    args.output.mkdir(parents=True, exist_ok=False)
