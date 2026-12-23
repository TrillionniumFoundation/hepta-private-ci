"""Typed V2 delegation; complete phase parameters, clone, checkpoint and update."""
import hashlib
import math
import struct
import torch
from torch import nn
import neural_media_model as original
from phase_initial import PhaseInitial

ARMS = ('plain', 'phase_fixed', 'phase_trainable')
BODY_NAMES = ('bias_0', 'U_1', 'bias_1')


class PhaseMedia(nn.Module):
    def __init__(self, base, phase, arm):
        super().__init__()
        if arm not in ARMS or (phase is None) != (arm == 'plain'):
            raise ValueError('Exact architecture arm required')
        self.base, self.phase, self.arm = base, phase, arm
        self.counts = dict(initial=0, head=0, policy=0, advance=0, phase_rows=0)
        self.blocks()

    def initial(self, embedding, mask):
        self.counts['initial'] += 1
        hidden = self.base.initial(embedding, mask)
        if self.phase is not None:
            self.counts['phase_rows'] += 1
            hidden = self.phase(hidden.unsqueeze(0))[0]
        return hidden

    def head(self, *args):
        self.counts['head'] += 1
        return self.base.head(*args)

    def policy(self, *args):
        self.counts['policy'] += 1
        return self.base.policy(*args)

    def advance(self, *args):
        self.counts['advance'] += 1
        return self.base.advance(*args)

    def blocks(self, active=False):
        blocks = [('base.'+n, self.base.weights[n]) for n, _ in original.SHAPES]
        if self.phase is not None:
            blocks += [('phase.'+n, getattr(self.phase, n)) for n in BODY_NAMES]
        if (sum(p.numel() for _, p in blocks) != original.PARAMETERS+(24 if self.phase else 0)
                or len({id(p) for _, p in blocks}) != len(blocks)
                or {id(p) for _, p in blocks} != {id(p) for p in self.parameters()}):
            raise ValueError('Complete registered parameter coverage required')
        for name, p in blocks:
            required = not name.startswith('phase.') or self.arm == 'phase_trainable'
            if p.requires_grad != required or p.dtype != torch.float32 or p.device.type != 'cpu':
                raise ValueError('Arm activity / CPU F32 contract differs')
        return [(n, p) for n, p in blocks if p.requires_grad] if active else blocks

    def clone(self):
        base = original.NeuralMedia(static=False)
        phase = None
        if self.phase is not None:
            # Shared read-only use; the source core checks its mutable object's signature.
            phase = PhaseInitial(self.phase.engine, self.phase.body_snapshot(),
                steps=self.phase.steps, dtype=torch.float32,
                train_body=self.arm == 'phase_trainable')
        result = PhaseMedia(base, phase, self.arm)
        with torch.no_grad():
            for (name, source), (other, target) in zip(self.blocks(), result.blocks()):
                if name != other or source.data_ptr() == target.data_ptr():
                    raise ValueError('Clone order/storage alias')
                target.copy_(source)
        if result.checkpoint()[0] != self.checkpoint()[0]:
            raise ValueError('Clone did not preserve every stored word')
        return result

    def checkpoint(self):
        base_raw, old = self.base.checkpoint()
        layout = [{**r, 'name': 'base.'+r['name'], 'requires_grad': True} for r in old['layout']]
        parts, offset = [base_raw], len(base_raw)
        if self.phase is not None:
            self.phase.body_snapshot()
            for name in BODY_NAMES:
                value = getattr(self.phase, name)
                raw = original.tensor_words(value)
                layout.append(dict(name='phase.'+name, shape=list(value.shape), offset=offset,
                                   bytes=len(raw), requires_grad=value.requires_grad))
                parts.append(raw)
                offset += len(raw)
        raw = b''.join(parts)
        meta = dict(schema='natural-phase-complete-f32-checkpoint-v1', arm=self.arm,
            layout=layout, parameters=len(raw)//4,
            active_parameters=sum(p.numel() for _, p in self.blocks(active=True)),
            original_initial_fusion=original.FUSION, sha256=hashlib.sha256(raw).hexdigest())
        if self.phase is not None:
            meta['phase'] = dict(steps=self.phase.steps, held_U_0=[[0.0]]*4,
                center=-0.2, scale=0.1, signature_repr=repr(self.phase.engine.signature),
                internal_dtype='binary64', parameter_dtype='F32LE',
                train_body=self.arm == 'phase_trainable')
        return raw, meta


def initialized(arm, engine):
    base = original.NeuralMedia(static=False)
    initialization = base.initialized()  # Before phase parameter registration.
    body = engine.scalar.initial_body(original.SEED)
    phase = None if arm == 'plain' else PhaseInitial(engine, body, steps=4,
                    dtype=torch.float32, train_body=arm == 'phase_trainable')
    model = PhaseMedia(base, phase, arm)
    if phase is not None:
        opposite = 'phase_fixed' if arm == 'phase_trainable' else 'phase_trainable'
        other_base = original.NeuralMedia(static=False)
        other_base.load_state_dict(base.state_dict(), strict=True)
        other = PhaseMedia(other_base, PhaseInitial(engine, body, steps=4,
            dtype=torch.float32, train_body=opposite == 'phase_trainable'), opposite)
        if model.checkpoint()[0] != other.checkpoint()[0]:
            raise AssertionError('Fixed/trainable initial base and body differ')
    initialization.update(phase_body_seed=2026122304+original.SEED,
                          fixed_trainable_initial_words_checked=phase is not None)
    return model, initialization


def gradient(model, training):
    if len(training) != 8:
        raise ValueError('Eight admitted training contexts required')
    blocks = model.blocks(active=True)
    loss = original.soft_partition(model, training, factorized=False)
    if not bool(torch.isfinite(loss)):
        raise ArithmeticError('Nonfinite original soft objective')
    values = torch.autograd.grad(loss, [p for _, p in blocks], create_graph=False)
    if not all(bool(torch.isfinite(g).all()) for g in values):
        raise ArithmeticError('Nonfinite complete active gradient')
    norm = math.sqrt(sum(float((g.double()**2).sum()) for g in values))
    if not math.isfinite(norm):
        raise ArithmeticError('Nonfinite gradient norm')
    scale = original.STEP/max(1.0, norm)
    parts, records, offset = [], [], 0
    for (name, p), g in zip(blocks, values):
        raw = original.tensor_words(g)
        records.append(dict(name=name, shape=list(p.shape), offset=offset, bytes=len(raw),
                            sha256=hashlib.sha256(raw).hexdigest()))
        parts.append(raw)
        offset += len(raw)
    word = lambda value: struct.pack('>d', float(value)).hex()
    metadata = dict(schema='natural-phase-active-gradient-v1', blocks=records,
        active_coordinates=offset//4,
        frozen_blocks_not_requested=[n for n, p in model.blocks() if not p.requires_grad],
        surrogate_value_f64_bits=word(loss.detach()), gradient_l2_f64_bits=word(norm),
        scale_f64_bits=word(scale), step='1/8', global_norm_cap='1',
        full_active_gradient_arrays_saved=True, actual_serialized_gradient_claimed=False)
    return values, b''.join(parts), metadata, scale


def restore(template, raw, layout):
    if hashlib.sha256(raw).hexdigest() != layout['sha256'] or layout['arm'] != template.arm:
        raise ValueError('Checkpoint identity/arm mismatch')
    result = template.clone()
    expected = result.checkpoint()[1]['layout']
    if layout['layout'] != expected:
        raise ValueError('Checkpoint layout mismatch')
    with torch.no_grad():
        for (name, target), item in zip(result.blocks(), expected):
            if name != item['name']:
                raise ValueError('Checkpoint parameter order differs')
            start, size = item['offset'], item['bytes']
            values = struct.unpack('<%df' % (size//4), raw[start:start+size])
            target.copy_(torch.tensor(values, dtype=torch.float32).reshape(item['shape']))
    check_raw, check_layout = result.checkpoint()
    if check_raw != raw or check_layout != layout:
        raise ValueError('Complete checkpoint roundtrip failed')
    return result


def update(model, values, scale):
    if len(values) != len(model.blocks(active=True)) or not math.isfinite(scale) or not 0 < scale <= original.STEP:
        raise ValueError('All active gradient blocks / finite positive scale required')
    candidate = model.clone()
    rows = []
    with torch.no_grad():
        for (name, old), (other, new), g in zip(model.blocks(active=True),
                                               candidate.blocks(active=True), values):
            if (name != other or g.shape != old.shape or g.dtype != old.dtype
                    or g.device != old.device or not bool(torch.isfinite(g).all())):
                raise AssertionError('Active clone/gradient layout or finiteness differs')
            bound = 1 if name == 'phase.U_1' else 4
            new.sub_(scale*g)
            if not bool(torch.isfinite(new).all()):
                raise ArithmeticError('Nonfinite proposal before projection')
            count = int((new.abs() > bound).sum())
            new.clamp_(-bound, bound)
            rows.append(dict(name=name, box=[-bound, bound], projected_coordinates=count,
                gradient_l2=float(torch.linalg.vector_norm(g.double())),
                update_l2=float(torch.linalg.vector_norm((new-old).double()))))
        if candidate.phase is not None:
            candidate.phase.body_snapshot()
        for (name, old), (_, new) in zip(model.blocks(), candidate.blocks()):
            if not old.requires_grad and not torch.equal(old, new):
                raise AssertionError('Frozen block updated: '+name)
    candidate.checkpoint()
    return candidate, rows
