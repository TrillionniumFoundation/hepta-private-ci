"""Durable records, owned failure evidence, and the actual qualification-exit gate."""
import json
import math
import os
from pathlib import Path
import numpy as np
import torch
from experiment_io import HERE, PLAN, SEEDS, dump, identity, npz, state_arrays, verify
from path_math import Work, require


def write_row(stream, row):
    stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n')
    stream.flush()
    os.fsync(stream.fileno())


def snapshot(root, stem, value):
    """Raw arrays preserve masked -inf and failure NaNs; JSON stores typed links."""
    collected = {}

    def pack(item):
        if isinstance(item, torch.Tensor):
            return pack(item.detach().cpu().numpy().copy())
        if isinstance(item, np.ndarray):
            require(item.dtype.kind != 'O', 'Object array in evidence')
            key = 'array_'+str(len(collected))
            collected[key] = item.copy()
            return dict(array=key, shape=list(item.shape), dtype=item.dtype.str)
        if isinstance(item, np.generic):
            return pack(item.item())
        if item is None or isinstance(item, (str, bool, int)):
            return item
        if isinstance(item, float):
            return item if math.isfinite(item) else dict(nonfinite_scalar=repr(item), type='float')
        if isinstance(item, dict):
            require(all(isinstance(k, str) for k in item), 'Non-string evidence key')
            return {k: pack(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [pack(v) for v in item]
        raise TypeError('Unsupported evidence type: '+type(item).__name__)

    structure = pack(value)
    npz(Path(root)/(stem+'.npz'), collected)
    dump(Path(root)/(stem+'.json'), structure)
    return dict(arrays=identity(Path(root)/(stem+'.npz')), structure=identity(Path(root)/(stem+'.json')))


def rng_states(generators):
    return [g.get_state().clone() for g in generators]


def parameter_evidence(model, optimizer=None):
    result = dict(state=state_arrays(model), gradients={name: None if p.grad is None else p.grad.detach().clone()
                  for name, p in model.named_parameters()})
    if optimizer is not None:
        result['optimizer'] = {name: dict(optimizer.state.get(p, {})) for name, p in model.named_parameters()}
        names = {id(p): name for name, p in model.named_parameters()}
        result['optimizer_groups'] = [{**{k: v for k, v in group.items() if k != 'params'},
            'parameters': [names[id(p)] for p in group['params']]} for group in optimizer.param_groups]
    return result


def failure_evidence(error):
    """Only this candidate's own traceback frames and explicit local names."""
    output = {key: getattr(error, key) for key in
        ('evidence', 'selected_path_evidence', 'complete_diagnostic_evidence') if hasattr(error, key)}
    allowed = {str((HERE/name).resolve()) for name in
        ('selected_paths.py', 'estimators.py', 'qualification_paths.py', 'complete_diagnostics.py')}
    keys = ('draws', 'decisions', 'spent', 'used', 'done', 'counts', 'routes', 'token', 'image',
            'text_p', 'pi_logp', 'actor_logp', 'token_logp', 'rng_before', 'paths', 'forced', 'metadata')
    frames, current = [], error.__traceback__
    while current is not None:
        frame = current.tb_frame
        if str(Path(frame.f_code.co_filename).resolve()) in allowed:
            values = {key: frame.f_locals[key] for key in keys if key in frame.f_locals}
            work = frame.f_locals.get('work')
            if isinstance(work, Work):
                values['work_calls'], values['work_attempts'] = list(work.calls), list(work.attempts)
            for key in ('model', 'selected', 'reference'):
                candidate = frame.f_locals.get(key)
                if isinstance(candidate, torch.nn.Module):
                    values[key+'_state'] = parameter_evidence(candidate)
            frames.append(dict(function=frame.f_code.co_name, line=current.tb_lineno, values=values))
        current = current.tb_next
    output['owned_partial_frames'] = frames
    return output


def qualification_gate(args):
    receipt = json.loads(args.qualification_receipt.read_bytes())
    require(identity(args.qualification_receipt)['sha256'] == args.qualification_receipt_sha256,
            'Actual qualification-exit receipt changed')
    require(receipt['schema'] == 'hepta.selected-trajectory-training.qualification-exit.v1'
            and receipt['actual_exit_code'] == 0 and receipt['terminal_state'] == 'succeeded'
            and receipt['timed_out'] is False
            and all(receipt[k] is True for k in ('output_complete', 'output_durable', 'exit_confirmed'))
            and receipt['source_freeze_sha256'] == args.freeze_sha256
            and receipt['publication'] == args.publication
            and receipt['driver_identity'] == identity(HERE/'qualify.py'), 'Qualification OS exit did not close')
    root, path = args.qualification, args.qualification/'MANIFEST.json'
    require(identity(path)['sha256'] == receipt['qualification_manifest_sha256'], 'Qualification manifest mismatch')
    files = json.loads(path.read_bytes())
    require(set(files) == {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p != path},
            'Incomplete qualification originals')
    for name, expected in files.items():
        member = root/name
        require(member.resolve().is_relative_to(root.resolve()) and identity(member) == expected,
                'Changed qualification member: '+name)
    result = json.loads((root/'RESULT.json').read_bytes())
    require(result['schema'] == 'hepta.selected-trajectory-training.qualification.v1'
            and result['passed'] is True and result['exit_code'] == 0 and result['optimizer_updates'] == 0
            and result['plan'] == PLAN and result['completed_seeds'] == list(SEEDS)
            and result['identity_before'] == result['identity_after'] == verify(args)
            and result['forced_paths'] == 1920 and result['sampled_pi_paths'] == 12 and result['greedy_paths'] == 6
            and result['finite_difference_comparisons'] == 216
            and result['baseline_checks']['ordered_pairs'] == 4
            and result['baseline_checks']['actual_pair_arm_gradients'] == 12,
            'Different or incomplete scientific qualification')
    return receipt
