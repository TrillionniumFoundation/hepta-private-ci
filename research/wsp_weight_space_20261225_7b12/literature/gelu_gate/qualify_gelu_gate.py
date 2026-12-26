"""Qualify a two-unit GELU correction and its preservation assumptions.

This is a mechanism reproduction on synthetic MLPs, not the WeightCode
ImageNet/ViT experiment. The author's pinned GELU fragment is executed.
"""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import numpy as np
from scipy.special import ndtr

AUTHOR_COMMIT = '1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b'
TEMPLATE_BLOB = '4462a127e6f8f4fda8f0ba89bbb1b48c20adf3a8'
K = 3.0


def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                git_blob=hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest())


def original_gelu(path):
    data = path.read_bytes()
    pin = identity(data)
    if pin['git_blob'] != TEMPLATE_BLOB:
        raise ValueError('AUTHOR_TEMPLATE_IDENTITY_MISMATCH')
    text = data.decode()
    # The template contains non-Python substitution fields outside this function.
    lines = text.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith('def _gelu('))
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end].startswith((' ', '\t'))):
        end += 1
    fragment = ''.join(lines[start:end]).rstrip() + '\n'
    node = ast.parse(fragment)
    if len(node.body) != 1 or not isinstance(node.body[0], ast.FunctionDef):
        raise ValueError('UNEXPECTED_GELU_FRAGMENT')
    scope = dict(np=np, GELU_C=math.sqrt(2 / math.pi))
    exec(compile(fragment, str(path) + '#_gelu', 'exec'), scope)
    return scope['_gelu'], dict(template=pin, fragment=identity(fragment.encode()))


def exact_gelu(a):
    return a * ndtr(a)


def gate(gelu, a):
    return gelu(a) - gelu(a - K)


def real_tail_bound(kind, margin):
    """Real-arithmetic bounds; no blanket floating-point enclosure is claimed."""
    if margin < 1:
        raise ValueError('TAIL_MARGIN_MUST_BE_AT_LEAST_ONE')
    if kind == 'exact_erf':
        return sum(math.exp(-x * x / 2) / math.sqrt(2 * math.pi)
                   for x in (margin, margin + K))
    c = math.sqrt(2 / math.pi)
    return sum(x * math.exp(-2 * c * (x + .044715 * x ** 3))
               for x in (margin, margin + K))


def program(w1, b1, w2, b2, protected, direction, threshold, slope, offset, gelu):
    """Write exactly two existing units; include their removed mean contribution."""
    indices = np.asarray([0, 1])
    old_hidden = gelu(protected @ w1[indices].T + b1[indices])
    means = old_hidden.mean(axis=0)
    a, b, c, d = (x.copy() for x in (w1, b1, w2, b2))
    a[indices] = slope * direction
    b[indices] = [-slope * threshold, -slope * threshold - K]
    c[:, 0], c[:, 1] = -offset / K, offset / K
    d += w2[:, indices] @ means
    return (a, b, c, d), means


def forward(weights, x, gelu):
    w1, b1, w2, b2 = weights
    return gelu(x @ w1.T + b1) @ w2.T + b2


def mechanism(gelu, kind):
    rng = np.random.default_rng(2026122507)
    d, hidden, outputs, n = 5, 8, 3, 64
    w1 = rng.normal(scale=.2, size=(hidden, d))
    b1 = rng.normal(scale=.1, size=hidden)
    w2 = rng.normal(scale=.2, size=(outputs, hidden))
    w2[:, :2] *= 1e-4
    b2 = rng.normal(scale=.1, size=outputs)
    clean = rng.normal(scale=.3, size=(n, d)); clean[:, 0] = rng.uniform(-2, -1, n)
    affected = clean.copy(); affected[:, 0] += 4
    direction = np.eye(d)[0]; slope, threshold = 4., 0.
    offset = np.asarray([.2, -.1, .05])
    parent = (w1, b1, w2, b2)
    edited, means = program(*parent, clean, direction, threshold, slope, offset, gelu)
    result = []
    for label, x, ideal_shift in [('protected', clean, np.zeros(outputs)),
                                   ('affected', affected, -offset)]:
        a = slope * (x @ direction - threshold)
        old_hidden = gelu(x @ w1[:2].T + b1[:2])
        removal = -(old_hidden - means) @ w2[:, :2].T
        correction = -gate(gelu, a)[:, None] * offset[None, :] / K
        base = forward(parent, x, gelu); candidate = forward(edited, x, gelu)
        predicted = removal + correction
        identity_error = float(np.max(np.abs((candidate - base) - predicted)))
        assert identity_error < 2e-15
        margin = float(-a.max() if label == 'protected' else a.min() - K)
        tail = real_tail_bound(kind, margin) / K
        removed_bound = np.abs(old_hidden - means) @ np.abs(w2[:, :2]).T
        bound = removed_bound + np.abs(offset)[None, :] * tail
        observed_error = np.abs(candidate - base - ideal_shift)
        assert np.all(observed_error <= bound + 2e-15)
        y = base.argmax(axis=1)
        sorted_base = np.sort(base, axis=1)
        original_margin = sorted_base[:, -1] - sorted_base[:, -2]
        # The bound below protects parent decisions only on the protected region.
        proven = original_margin > 2 * bound.max(axis=1)
        unchanged = candidate.argmax(axis=1) == y
        if label == 'protected':
            assert np.all(unchanged[proven])
        result.append(dict(cohort=label, rows=n, real_preactivation_margin=margin,
            formula_replay_max_error=identity_error,
            max_error_from_ideal_shift=float(observed_error.max()),
            max_real_bound=float(bound.max()), old_mean_fold_max_residual=float(np.abs(removal).max()),
            finite_sample_logit_bound_checked=True,
            protected_decisions_with_margin_bound=int(proven.sum()) if label=='protected' else None,
            observed_parent_decisions_unchanged=int(unchanged.sum())))
    changed = {}
    for name, before, after in zip(('w1','b1','w2','b2'),parent,edited):
        delta = after - before
        changed[name] = dict(changed_entries=int(np.count_nonzero(delta)),
            relative_frobenius=float(np.linalg.norm(delta) / np.linalg.norm(before)),
            update_rank=int(np.linalg.matrix_rank(delta)) if delta.ndim==2 else None)
    f32parent = tuple(v.astype(np.float32) for v in parent)
    f32edited = tuple(v.astype(np.float32) for v in edited)
    fp32 = forward(f32edited, clean.astype(np.float32), gelu)
    fp64 = forward(edited, clean, gelu)
    return dict(kind=kind, cohorts=result, changed_tensors=changed,
        f32_vs_f64_protected_output_max_abs=float(np.max(np.abs(fp32-fp64))),
        float_bounds_scope='Analytic inequalities concern real GELU; F64 checked with stated tolerance; F32 difference observed separately',
        gradient_updates=0, actual_checkpoint_forwards=0,
        author_model_quality_reproduced=False)


def main():
    p=argparse.ArgumentParser();p.add_argument('--author-template',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if args.output.exists():raise ValueError('OUTPUT_EXISTS')
    startcpu,startwall=time.process_time(),time.perf_counter()
    author,pins=original_gelu(args.author_template)
    points=np.asarray([-8.,-4.,-2.,-.75,0.,.75,1.5,2.25,3.,3.75,5.,7.,11.])
    grid=np.linspace(-12,15,27001)
    values=[];bounds=[]
    for name,fun in [('author_tanh',author),('exact_erf',exact_gelu)]:
        g=gate(fun,grid)/K
        values.append(dict(kind=name, points=points.tolist(),normalized_values=(gate(fun,points)/K).tolist(),
            observed_grid_min=float(g.min()),observed_grid_max=float(g.max()),
            observed_negative_count=int(np.count_nonzero(g<0)),observed_above_one_count=int(np.count_nonzero(g>1))))
        for margin in (1.,2.,4.,6.):
            left=grid[grid<=-margin];right=grid[grid>=K+margin]
            actual=max(float(np.max(np.abs(gate(fun,left)))),float(np.max(np.abs(gate(fun,right)-K))))
            theoretical=real_tail_bound(name,margin)
            assert actual<=theoretical+4e-14
            bounds.append(dict(kind=name,margin=margin,real_tail_bound=theoretical,
                               observed_grid_tail_max=actual))
    out=dict(schema='hepta-gelu-gate-mechanism.v1',author_commit=AUTHOR_COMMIT,source=pins,
        own_source=identity(Path(__file__).read_bytes()),python=platform.python_version(),numpy=np.__version__,
        K=K,gates=values,tail_checks=bounds,compiled_MLPs=[mechanism(author,'author_tanh'),mechanism(exact_gelu,'exact_erf')],
        scope='Synthetic mechanism and algebra qualification; no ImageNet reproduction, no Hepta quality result',
        CPU_seconds=time.process_time()-startcpu,wall_seconds=time.perf_counter()-startwall)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x') as f:json.dump(out,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(dict(completed=True,CPU_seconds=out['CPU_seconds'],
        outputs=str(args.output),gate_extrema=[(x['kind'],x['observed_grid_min'],x['observed_grid_max']) for x in values])))


if __name__=='__main__':main()
