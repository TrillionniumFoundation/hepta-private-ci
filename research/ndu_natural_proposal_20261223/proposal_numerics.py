"""Candidate CPU Torch arithmetic. Import/run only in the frozen qualified runtime."""
from fractions import Fraction
import math
import struct

import torch
import torch.nn.functional as functional

from proposal_sites import FrozenTextSites, TrainingLabels
from proposal_types import CONTEXTS, digest, require

HEAD_NAMES = ('base.head0_w', 'base.head0_b')
HEAD_SHAPES = ((16448, 16), (16448,))


def f64_bits(value):
    value = float(value)
    require(math.isfinite(value), 'Finite binary64 metadata value required')
    return struct.pack('>d', value).hex()


def words(value):
    require(value.device.type == 'cpu' and value.dtype == torch.float32,
            'Actual CPU binary32 words required')
    return value.detach().contiguous().numpy().astype('<f4', copy=False).tobytes(order='C')


def stats(value):
    value = value.detach()
    raw = words(value)
    finite = bool(torch.isfinite(value).all())
    require(finite and value.numel() > 0, 'Nonempty finite tensor summary required')
    norm = math.sqrt(float((value.detach().double()**2).sum()))
    return dict(shape=list(value.shape), count=value.numel(), bytes=len(raw), sha256=digest(raw),
        finite=True, finite_count=value.numel(), min_f64_bits=f64_bits(value.min()),
        max_f64_bits=f64_bits(value.max()), l2_f64_bits=f64_bits(norm),
        linf_f64_bits=f64_bits(value.abs().max()))


def head_blocks(model):
    require(model.arm == 'phase_trainable' and model.phase is not None,
            'Frozen phase_trainable model required')
    blocks = dict(model.blocks())
    selected = tuple(blocks[name] for name in HEAD_NAMES)
    for value, shape in zip(selected, HEAD_SHAPES):
        require(tuple(value.shape) == shape and value.dtype == torch.float32
                and value.device.type == 'cpu' and value.requires_grad,
                'Original active binary32 text-head block required')
    require(sum(value.numel() for value in selected) == 279616, 'Two-head-block coordinate count')
    return selected


def site_tensors(sites, labels, *, dtype=torch.float32, contexts=CONTEXTS):
    require(type(sites) is FrozenTextSites and type(labels) is TrainingLabels,
            'Separately frozen sites and labels required')
    require(dtype in (torch.float32, torch.float64) and type(contexts) is tuple
            and contexts in (CONTEXTS, CONTEXTS[:2]), 'Declared training/qualification site prefix required')
    chosen = tuple(site for site in sites.sites if site.context_index in contexts)
    h = torch.tensor([struct.unpack('<16f', site.state_f32) for site in chosen], dtype=dtype)
    inputs = h.clone()
    delta = torch.tensor([(2*i-15)/240 for i in range(16)], dtype=dtype)
    for sign in (-1, 1):
        mask = torch.tensor([site.sign == sign for site in chosen], dtype=torch.bool)
        inputs[mask] = torch.tanh(h[mask]+sign*delta)
    targets = torch.full((len(chosen), 64), 256, dtype=torch.int64)
    lengths = []
    for row, site in enumerate(chosen):
        raw = labels.text_bytes[site.context_index-8]
        tokens = list(raw)+[256]
        targets[row, :len(tokens)] = torch.tensor(tokens, dtype=torch.int64)
        lengths.append(len(tokens))
    return inputs, targets, torch.tensor(lengths, dtype=torch.int64)


def batched_logits(weight, bias, inputs):
    require(tuple(weight.shape) == HEAD_SHAPES[0] and tuple(bias.shape) == HEAD_SHAPES[1]
            and inputs.ndim == 2 and inputs.shape[1] == 16 and inputs.shape[0] in (38, 152),
            'Declared batched text-head layout required')
    require(weight.dtype == bias.dtype == inputs.dtype and weight.dtype in (torch.float32, torch.float64)
            and weight.device.type == bias.device.type == inputs.device.type == 'cpu',
            'Uniform CPU dtype required')
    logits = functional.linear(inputs, weight, bias).reshape(inputs.shape[0], 64, 257)
    require(bool(torch.isfinite(logits).all()), 'Finite complete text logits required')
    return logits


def text_loss(logits, targets, lengths):
    require(logits.ndim == 3 and tuple(logits.shape[1:]) == (64, 257)
            and tuple(targets.shape) == tuple(logits.shape[:2]) and targets.dtype == torch.int64
            and tuple(lengths.shape) == (logits.shape[0],) and lengths.dtype == torch.int64,
            'Declared true-token loss layout required')
    require(bool(((lengths >= 2) & (lengths <= 64)).all())
            and bool(((targets >= 0) & (targets <= 256)).all())
            and bool((targets[:, 0] < 256).all()), 'Nonempty byte targets plus EOS required')
    logp = functional.log_softmax(logits, dim=-1)
    token_nll = -logp.gather(-1, targets.unsqueeze(-1)).squeeze(-1)
    mask = torch.arange(64).unsqueeze(0) < lengths.unsqueeze(1)
    per_site_ce = (token_nll*mask.to(logits.dtype)).sum(dim=1)/lengths.to(logits.dtype)
    first_target = logits[:, 0, :].gather(1, targets[:, :1]).squeeze(1)
    margin = functional.softplus(1.0+logits[:, 0, 256]-first_target, beta=1.0, threshold=20.0)
    value = (per_site_ce+margin).mean()
    require(bool(torch.isfinite(value)), 'Finite supervised proxy loss required')
    return value


def clipped_gradients(gradients):
    require(type(gradients) is tuple and len(gradients) == 2, 'Two ordered head gradients required')
    for value, shape in zip(gradients, HEAD_SHAPES):
        require(tuple(value.shape) == shape and value.dtype == torch.float32
                and value.device.type == 'cpu' and bool(torch.isfinite(value).all()),
                'Finite original-layout binary32 gradients required')
    norm = math.sqrt(sum(float((g.detach().double()**2).sum()) for g in gradients))
    require(math.isfinite(norm), 'Finite F64 joint gradient norm required')
    scale = 1.0/max(1.0, norm)
    scale32 = torch.tensor(scale, dtype=torch.float32)
    clipped = tuple(torch.mul(g.detach(), scale32) for g in gradients)
    return clipped, norm, scale, words(scale32).hex()


def adam_step(parameters, clipped, moments, step):
    """Separate F32 primitive operations; exact-rational bias factors cast F64 then F32."""
    require(type(step) is int and 1 <= step <= 32 and type(moments) is tuple
            and len(moments) == 2 and type(parameters) is tuple and len(parameters) == 2
            and type(clipped) is tuple and len(clipped) == 2,
            'Fixed Adam step, two blocks and (m,v) state required')
    first, second = moments
    require(type(first) is tuple and type(second) is tuple and len(first) == len(second) == 2,
            'Ordered per-block Adam moments required')
    scalar = lambda value: torch.tensor(float(value), dtype=torch.float32)
    b1, b2 = scalar(Fraction(9, 10)), scalar(Fraction(999, 1000))
    om1, om2 = scalar(Fraction(1, 10)), scalar(Fraction(1, 1000))
    c1, c2 = scalar(1-Fraction(9, 10)**step), scalar(1-Fraction(999, 1000)**step)
    lr, epsilon = scalar(Fraction(1, 32)), scalar(Fraction(1, 100000000))
    new_first, new_second, projections = [], [], []
    with torch.no_grad():
        for p, g, m, v, shape in zip(parameters, clipped, first, second, HEAD_SHAPES):
            require(all(tuple(t.shape) == shape and t.dtype == torch.float32
                        and t.device.type == 'cpu' and bool(torch.isfinite(t).all())
                        for t in (p, g, m, v)), 'Finite F32 Adam state layout required')
            m_next = torch.add(torch.mul(m, b1), torch.mul(g, om1))
            g_squared = torch.mul(g, g)
            v_next = torch.add(torch.mul(v, b2), torch.mul(g_squared, om2))
            m_hat, v_hat = torch.div(m_next, c1), torch.div(v_next, c2)
            denominator = torch.add(torch.sqrt(v_hat), epsilon)
            change = torch.mul(lr, torch.div(m_hat, denominator))
            proposed = torch.sub(p, change)
            require(all(bool(torch.isfinite(t).all()) for t in (m_next, v_next, proposed)),
                    'Finite Adam state and unprojected parameter proposal required')
            projections.append(int((proposed.abs() > 4).sum()))
            p.copy_(torch.clamp(proposed, -4.0, 4.0))
            new_first.append(m_next)
            new_second.append(v_next)
    metadata = dict(step=step, beta1_f32_le=words(b1).hex(), beta2_f32_le=words(b2).hex(),
        one_minus_beta1_f32_le=words(om1).hex(), one_minus_beta2_f32_le=words(om2).hex(),
        correction1_f32_le=words(c1).hex(), correction2_f32_le=words(c2).hex(),
        learning_rate_f32_le=words(lr).hex(), epsilon_f32_le=words(epsilon).hex(),
        projected_coordinates=projections, moment_reset=False,
        fused_add_multiply_or_torch_optimizer_used=False)
    return (tuple(new_first), tuple(new_second)), metadata
