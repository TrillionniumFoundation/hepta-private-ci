"""One frozen conditional-credit qualification; no optimizer or new training data."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

PLAN = dict(snapshots=['initial', 'step600'], input_indices=[357, 8], risks=[0, 1, 5],
            profiles=['ideal_p', 'midpoint_q_integrand'], model_cases=12, gradient_tensor_comparisons=528,
            model_parameter_coordinates=14471, critic_parameter_coordinates=4161,
            mean_generator_actor_macs=177865344, mean_critic_macs=47604096,
            full_tree_calls=12, forced_selected_histories=11520, moment_gradient_calls=24,
            full_gradient_calls=48, sampling_replay_paths=64, sampling_replay_cases=4,
            numeric_grid_cases=20, numeric_rejections=8, training_pair_rejections=4,
            fraction_records=52, fraction_checks=147, common_kernel_records=24, optimizer_updates=0)


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Only declared ordinary files are accepted')
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def verify(root):
    freeze_id = identity(root/'SOURCE_FREEZE.json')
    freeze = json.loads((root/'SOURCE_FREEZE.json').read_text())
    if freeze['schema'] != 'hepta.ndu.image-credit.freeze.v1' or freeze['plan'] != PLAN:
        raise ValueError('Fixed scientific plan differs')
    declared = {**freeze['sources'], **freeze['inputs']}
    if set(freeze['inputs']) != {'data.npz', 'generator.npz', 'actor.npz', 'INITIAL_STATE.npz', 'step600.npz'}:
        raise ValueError('Fixed input inventory differs')
    if {p.name for p in root.iterdir()} != set(declared)|{'SOURCE_FREEZE.json'}:
        raise ValueError('Scientific directory is not the declared closed snapshot')
    for name, expected in declared.items():
        if Path(name).name != name or identity(root/name) != expected:
            raise ValueError('Fixed source/input bytes differ: '+name)
    return dict(files=declared, freeze=freeze_id)


def write(path, value):
    def encode(item):
        if isinstance(item, Fraction):
            return dict(numerator=item.numerator, denominator=item.denominator)
        raise TypeError(type(item).__name__)
    with path.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, default=encode, allow_nan=False)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--publication', required=True)
    args = parser.parse_args()
    root, output = Path(__file__).resolve().parent, args.output.resolve()
    if (not sys.flags.isolated or sys.flags.optimize or root == output or root in output.parents
            or len(args.publication) != 40 or any(c not in '0123456789abcdef' for c in args.publication)):
        raise ValueError('Isolated fixed-publication/output contract')
    before = verify(root)
    output.mkdir(exist_ok=False)
    result = dict(passed=False, publication=args.publication, plan=PLAN, identity_before=before)
    state, started, code = {}, time.perf_counter_ns(), 1
    try:
        import numpy as np
        import torch
        from credit_fraction import run as fraction_run
        from credit_sampling_checks import boundaries, run_sampling
        from qualify_credit_means import run_means
        if str(torch.__version__) != '2.14.0+cpu' or np.__version__ != '2.3.5':
            raise ValueError('Frozen CPU numeric runtime differs')
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        state['stage'] = 'fraction'
        state['fraction_records'], state['fraction_checks'] = [], []
        fraction = fraction_run(state['fraction_records'], state['fraction_checks'])
        write(output/'FRACTION.json', fraction)
        state.pop('fraction_records'); state.pop('fraction_checks')
        if len(fraction['records']) != 52 or len(fraction['checks']) != 147 or not fraction['passed']:
            raise ValueError('Fraction scope did not close')
        state['stage'] = 'numeric_boundaries'
        write(output/'BOUNDARIES.json', boundaries())
        with np.load(root/'data.npz', allow_pickle=False) as archive:
            data = {name: torch.from_numpy(archive[name].copy()).to(
                dtype=torch.int64 if name in ('id', 'label') else torch.float64) for name in archive.files}
        if (set(data) != {'x', 'target', 'label', 'id'} or data['x'].shape != (512, 128)
                or data['target'].shape != (512, 64) or data['label'].shape != (512,)
                or len(set(data['id'].tolist())) != 512 or data['label'][[357, 8]].tolist() != [7, 9]):
            raise ValueError('Retained training input selection differs')
        arrays = {}
        for key in ('generator', 'actor'):
            with np.load(root/(key+'.npz'), allow_pickle=False) as archive:
                arrays[key] = {name: archive[name].copy() for name in archive.files}
        snapshots = {}
        for key, name in (('initial', 'INITIAL_STATE.npz'), ('step600', 'step600.npz')):
            with np.load(root/name, allow_pickle=False) as archive:
                snapshots[key] = {n.removeprefix('parameter::'): archive[n].copy()
                                  for n in archive.files if n.startswith('parameter::')}
            if (sum(a.size for n, a in snapshots[key].items() if n.startswith('model.')) != 14471
                    or sum(a.size for n, a in snapshots[key].items() if n.startswith('critic.')) != 4161):
                raise ValueError('Snapshot coordinate count differs')
        state['stage'] = 'full_gradients'
        result['means'] = run_means(data, arrays['generator'], arrays['actor'], snapshots, output, state)
        write(output/'MEANS.json', result['means'])
        state['stage'] = 'sampling_replay'
        result['sampling'] = run_sampling(data, arrays['generator'], arrays['actor'], snapshots, output, state)
        write(output/'SAMPLING.json', result['sampling'])
        result['identity_after'] = verify(root)
        if result['identity_after'] != before:
            raise ValueError('Frozen input/source changed')
        result.update(passed=True, optimizer_updates=0, heldout_inputs=0, finite_grid_bias_corrected=False)
        code = 0
    except BaseException:
        result['failure'] = traceback.format_exc()
        current_work = state.pop('active_work', None)
        if current_work is not None:
            state['partial_calls'], state['partial_attempts'] = current_work.calls, current_work.attempts
        result['failed_state'] = state
        write(output/'FAILED.json', dict(failure=result['failure'], state=state))
    result.update(elapsed_ns=time.perf_counter_ns()-started, exit_code=code)
    write(output/'RESULT.json', result)
    write(output/'MANIFEST.json', {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()})
    print(json.dumps(dict(passed=result['passed'], exit_code=code)), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
