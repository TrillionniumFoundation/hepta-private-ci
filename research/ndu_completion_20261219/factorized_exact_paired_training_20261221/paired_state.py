"""Owned trajectories and stage timings; source-only until frozen execution."""
import hashlib
import json
import os
from pathlib import Path
import time
import numpy as np
import torch
from paired_contract import PLAN, identity, require


def dump(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def row(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False)+'\n')
    stream.flush(); os.fsync(stream.fileno())


def npz(path, values):
    with Path(path).open('xb') as stream:
        np.savez_compressed(stream, **values)
        stream.flush(); os.fsync(stream.fileno())


def vector_identity(value):
    require(value.dtype == np.dtype('<f8') and value.ndim == 1, 'Wrong trajectory vector format')
    return dict(bytes=value.nbytes, sha256=hashlib.sha256(value.tobytes(order='C')).hexdigest())


def layout(model):
    answer, offset = [], 0
    for name, p in model.named_parameters():
        require(p.dtype == torch.float64 and p.device.type == 'cpu' and p.requires_grad, 'All joint parameters required')
        answer.append(dict(name=name, shape=list(p.shape), start=offset, end=offset+p.numel()))
        offset += p.numel()
    require(len(answer) == PLAN['parameters'] and offset == PLAN['parameter_elements'], 'Fixed 18-tensor inventory changed')
    return answer


def vector(model, gradients=False):
    parts = []
    for name, p in model.named_parameters():
        value = p.grad if gradients else p
        require(value is not None and value.dtype == torch.float64 and value.device.type == 'cpu'
                and torch.isfinite(value).all(), 'Missing/nonfinite full-tree component: '+name)
        parts.append(value.detach().cpu().numpy().reshape(-1).copy())
    result = np.concatenate(parts).astype('<f8', copy=False)
    require(result.shape == (PLAN['parameter_elements'],), 'Wrong flattened parameter inventory')
    return result


def slices_identity(values, description):
    return {item['name']: vector_identity(values[item['start']:item['end']]) for item in description}


def buffers(model):
    return {name: value.detach().cpu().numpy().copy() for name, value in model.named_buffers()}


def check_buffers(model, expected):
    actual = buffers(model)
    require(set(actual) == set(expected) and all(np.array_equal(actual[n], expected[n]) for n in expected),
            'Fixed normalizer/cost buffers changed')


def adam_steps(model, optimizer, expected):
    clocks = {}
    for name, p in model.named_parameters():
        state = optimizer.state.get(p, {})
        require(set(state) == {'step', 'exp_avg', 'exp_avg_sq'}, 'Adam state inventory differs: '+name)
        step = state['step']
        require(torch.is_tensor(step) and step.numel() == 1 and torch.isfinite(step).all()
                and float(step) == expected, 'Adam clock differs: '+name)
        for key in ('exp_avg', 'exp_avg_sq'):
            require(state[key].shape == p.shape and torch.isfinite(state[key]).all(), 'Nonfinite Adam moment: '+name)
        clocks[name] = int(float(step))
    require(len(clocks) == 18, 'All 18 Adam clocks required')
    return clocks


def checkpoint(root, name, model, optimizer=None):
    # State checkpoints retain standard coordinates. No raw-actor fold/dot is executed.
    values = {k: v.detach().cpu().numpy().copy() for k, v in model.state_dict().items()}
    npz(root/(name+'_state.npz'), values)
    if optimizer is not None:
        states = {n+'/'+k: v.detach().cpu().numpy().copy() for n, p in model.named_parameters()
                  for k, v in optimizer.state[p].items()}
        npz(root/(name+'_optimizer.npz'), states)


class Timings:
    def __init__(self):
        self.values = {}

    def begin(self):
        return time.monotonic(), time.process_time()

    def end(self, name, start):
        wall, cpu = time.monotonic()-start[0], time.process_time()-start[1]
        value = self.values.setdefault(name, dict(wall_seconds=0.0, cpu_seconds=0.0, calls=0))
        value['wall_seconds'] += wall; value['cpu_seconds'] += cpu; value['calls'] += 1
        return dict(wall_seconds=wall, cpu_seconds=cpu)


class Trajectory:
    """Preallocation is not completion; valid rows advance only after flush/fsync."""
    def __init__(self, root, description):
        self.root, self.description = root, description
        self.parameter_rows = self.gradient_rows = 0
        self.closed = False
        self.maps = {}
        dump(root/'PARAMETER_LAYOUT.json', description)
        for name, rows in (('parameters', PLAN['steps']+1), ('loss_gradients', PLAN['steps'])):
            path = root/(name+'.npy')
            require(not path.exists(), 'Trajectory path exists')
            value = np.lib.format.open_memmap(path, mode='w+', dtype='<f8', shape=(rows, PLAN['parameter_elements']))
            self.maps[name] = value
            value[:] = np.nan
            self.flush(name)

    def flush(self, name):
        self.maps[name].flush()
        with (self.root/(name+'.npy')).open('rb') as stream:
            os.fsync(stream.fileno())

    def parameters(self, step, values):
        require(not self.closed and step == self.parameter_rows and 0 <= step <= PLAN['steps'], 'Parameter row order')
        digest = vector_identity(values)
        self.maps['parameters'][step] = values
        self.flush('parameters'); self.parameter_rows += 1
        return digest

    def gradients(self, step, values):
        require(not self.closed and step == self.gradient_rows+1 and 1 <= step <= PLAN['steps'], 'Gradient row order')
        digest = vector_identity(values)
        self.maps['loss_gradients'][step-1] = values
        self.flush('loss_gradients'); self.gradient_rows += 1
        return digest

    def counts(self):
        return dict(parameter_rows=self.parameter_rows, gradient_rows=self.gradient_rows,
                    preallocated_parameter_rows=601, preallocated_gradient_rows=600)

    def close(self):
        if self.closed:
            return
        errors = []
        for name, value in self.maps.items():
            try:
                self.flush(name)
            except BaseException as error:
                errors.append(dict(stage='flush', file=name, error=repr(error)))
            try:
                value._mmap.close()
            except BaseException as error:
                errors.append(dict(stage='close', file=name, error=repr(error)))
        self.closed = True
        dump(self.root/'TRAJECTORY_CLOSE.json', dict(**self.counts(), errors=errors, closed_without_error=not errors))
        require(not errors, 'Trajectory persistence/close failure')


def manifest(root):
    files = {p.relative_to(root).as_posix(): identity(p) for p in sorted(root.rglob('*')) if p.is_file()}
    dump(root/'MANIFEST.json', files)
    return files
