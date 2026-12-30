"""Direct replacement of the real block 23 output matrix, no new readout.

Requires field_preserve.py and the same frozen weights. No labels, gradients,
or new native claims. Both host FP32 and exact Q24 update paths are tested.
"""
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.special import expit
from sklearn.datasets import load_digits
import batched
import field_edit as fe
import field_preserve as fp
import forge
import forward
import ink
import ink_alt
import language_cell as lc

Q = 1 << 24
check = fp.check
phase = np.minimum(np.arange(1024) % 64, 63 - np.arange(1024) % 64)
E = np.eye(32, dtype='<i8')[phase]


def exact_profile(w):
    # Each group carries a common shift. Choose opposite shifts greedily
    # only when both the stored binary32 and Q24 changes are exactly equal.
    p = np.zeros((32, 1024), dtype='<i8')
    f = w.astype('<f8')
    q = fp.quant(w, Q)
    for power in range(13, 24):
        unit = Q >> power
        good = []
        for sign in (-1, 1):
            z = (f + sign*unit/Q).astype('<f4')
            ok = ((z.astype('<f8') - f == sign*unit/Q)
                  & (fp.quant(z, Q) - q == sign*unit))
            valid = ok.reshape(16, 64, 1024).all(axis=0)
            good.append(valid[:32] & valid[32:][::-1] & (p == 0))
        for j in range(1024):
            minus, plus = [list(np.flatnonzero(g[:, j])) for g in good]
            for i in minus:
                if p[i, j]:
                    continue
                k = next((t for t in reversed(plus) if t != i and not p[t, j]), None)
                if k is not None:
                    p[i, j], p[k, j] = -unit, unit
    check((p.sum(0) == 0).all() and np.any(p, axis=0).all(), 'empty shift')
    return p


def rank_certificate(p):
    # Rank <= 31 by zero column sums. Certify a nonzero 31x31 minor modulo m.
    m = 1000003
    a = p.copy() % m
    pivots = []
    for j in range(a.shape[1]):
        r = len(pivots)
        nonzero = np.flatnonzero(a[r:, j])
        if not len(nonzero):
            continue
        i = r + int(nonzero[0])
        a[[i, r]] = a[[r, i]]
        a[r] = (a[r] * pow(int(a[r, j]), -1, m)) % m
        a[r+1:] = (a[r+1:] - a[r+1:, j:j+1] * a[r]) % m
        pivots.append(j)
        if len(pivots) == 31:
            return pivots
    raise ValueError('rank < 31')


def artifact(parent, d, path):
    w = parent.take('blocks.23.out.weight')
    p = exact_profile(w)
    with path.open('xb') as f:
        np.savez_compressed(f, P=p.astype('<i2'), phase=phase.astype('u1'),
                            parent=np.array(fp.PARENT))
    with np.load(path, allow_pickle=False) as z:
        check(np.array_equal(z['phase'], phase) and z['parent'].item() == fp.PARENT
              and np.array_equal(z['P'], p), 'patch mismatch')
        delta = z['P'].astype('<i8')[z['phase'].astype('<i8')]
    edited = (w.astype('<f8') + delta/Q).astype('<f4')
    check(np.array_equal(edited.astype('<f8')-w, delta/Q), 'binary32 storage')
    check(np.array_equal(fp.quant(edited, Q) - fp.quant(w, Q), delta), 'Q24 storage')
    check(np.array_equal(fp.quant(d, 1 << 45)/2**45, d), 'decoder lift')
    for m in (Q, 1 << 45):
        dq = fp.quant(d, m)
        col = fp.ip(dq, E.T)
        check((col == col[:, :1]).all(), 'groupwise direction')
        check(not fp.count(fp.ip(dq, delta.T)), 'decoder leak')
    return p, edited, dict(parent=fp.PARENT, field=fp.FIELD, decoder=fp.DECODER,
                           original_w_sha256=fe.sha(w), edited_w_sha256=fe.sha(edited),
                           patch_sha256=forge.sha(path), bytes=path.stat().st_size,
                           rank_mod_1000003_pivots=rank_certificate(p), rank=31,
                           changed_coefficients=fp.count(delta),
                           changed_columns=fp.count(np.any(delta, axis=0)),
                           max_update=fp.imax(delta)/Q, exact_binary32_storage=True,
                           exact_q24_storage=True, real_product_changes=0,
                           q24_product_changes=0,
                           histogram_abs_q24_units={str(i):fp.count(abs(delta) == i)
                                                    for i in np.unique(abs(delta))})


def balanced(n, denom):
    """Closest zero-sum integer vector for each exact row n/denom."""
    check(not fp.count(n.sum(1)), 'not centered')
    floor, rem = np.divmod(n, denom)
    k = -floor.sum(1)
    check(k.min() >= 0 and k.max() < n.shape[1], 'bad count')
    order = np.argsort(-rem, axis=1, kind='stable')
    pos = np.argsort(order, axis=1)
    add = pos < k[:, None]
    rounded = floor + add
    check(not fp.count(rounded.sum(1)), 'sum drift')
    error = add.astype('<i8')*denom - rem
    check(fp.imax(error) < denom, 'rounding bound')
    return rounded, error


def final_input(x, w, cfg):
    """The hidden input to the last W, in exactly the batched.layer order."""
    f = lambda z, s: batched.linear(z, w[s+'.weight'], w[s+'.bias'])
    u = x / np.sqrt(np.mean(x*x, -1, keepdims=True)+cfg.rms_eps)
    db, g, r, da, p = forward.coefficients(f(u, 'drive'), f(u, 'time'), cfg)
    b, a = cfg.initial_boundary, cfg.initial_ready
    trace = np.empty_like(x)
    for t in range(2):
        b, a = db[:, t]*b+g[:, t]*a+r[:, t], da[:, t]*a+p[:, t]
        trace[:, t] = 6*(b-.375)
    return trace*expit(f(u, 'gate'))


def replay(parent, raw, edited):
    cfg = parent.cfg
    x = batched.linear(raw, parent.take('input_projection.weight'),
                       parent.take('input_projection.bias'))
    for i in range(cfg.layers):
        w = {s+'.'+t:parent.take(f'blocks.{i}.{s}.{t}') for s in
             ('drive', 'time', 'gate', 'out') for t in ('weight', 'bias')}
        if i == 23:
            fork, drives = x.copy(), np.empty_like(x)
            w2 = dict(w)
            w2['out.weight'] = edited
        for j in range(0, len(x), 256):
            a = slice(j, j+256)
            if i == 23:
                drives[a] = final_input(x[a], w, cfg)
                fork[a] = batched.layer(x[a], w2, cfg)
                formula = x[a]+cfg.effective_residual_scale*batched.linear(
                    drives[a], edited, w['out.bias'])
                check(np.array_equal(fork[a], formula), 'wrong last input')
            x[a] = batched.layer(x[a], w, cfg)
    check(parent.used == set(parent.m['tensors'])-{'ink.weight'}, 'incomplete body')
    return [a.reshape(-1, 1024) for a in (x, fork, drives)]


def update(x, drives, p, rho, d):
    """Preserve the parent's quantized state projection. No body requantization."""
    r = int(round(rho*Q))
    g = fp.ip(fp.quant(drives, Q), p)
    bound = fp.imax(g) * r
    check(bound * 32 < 2**63, 'Q72 overflow')
    n = g*r
    a, err = balanced(n, Q*Q)
    naive = fp.rne(n, Q*Q)
    xq, dq = fp.quant(x, Q), fp.quant(d, Q)
    check(fp.imax(xq)+max(fp.imax(a), fp.imax(naive)) < 2**61, 'Q24 sum')
    y, alt = xq+a[:, phase], xq+naive[:, phase]
    ref = fp.ip(xq, dq)
    got, bad = fp.ip(y, dq), fp.ip(alt, dq)
    check(np.array_equal(ref, got), 'word corruption')
    return dict(q24_residual_scale=r, protected_words=int(ref.size),
                balanced_changed_words=fp.count(got != ref), naive_changed_words=fp.count(bad != ref),
                naive_imbalanced_events=fp.count(naive.sum(1)),
                changed_state_words=fp.count(y != xq), nonempty_events=fp.count(a.any(1)),
                max_error_vs_ideal_quantized_update=fp.imax(err)/(Q**3),
                strict_upper_bound=1/Q,
                max_update=fp.imax(a)/Q, max_naive_leak=fp.imax(bad-ref)/(Q*Q))


def run(args):
    parent = fp.Parent(args.stem)
    with np.load(args.field, allow_pickle=False) as f, np.load(args.intent, allow_pickle=False) as l:
        check(f['parent'].item() == l['parent'].item() == fp.PARENT, 'wrong stem')
        d, bank, tokens, weights = f['decoder'], f['field'], l['tokens'], l['weights']
        check(fe.sha(d) == fp.DECODER and fe.sha(bank) == fp.FIELD and
              fe.sha(tokens) == fp.TOKENS and fe.sha(weights) == fp.INTENT and
              np.array_equal(d[:14], l['decoder']), 'wrong heads')
        keys = [tuple(s.split()) for s in tokens]
    p, edited, info = artifact(parent, d, args.patch)
    print('Exact stored matrix certificate', info['changed_coefficients'], flush=True)
    images, lines = load_digits().images/16., lc.fixture(args.seq)
    m, k = len(images), len(lines)
    check((m, k) == (1797, 700), 'counts')
    text, _ = lc.encode(lines+fp.AUX, keys, weights)
    raw = np.concatenate((ink.features(images), text))
    x, fork, drives = replay(parent, raw, edited)
    check(fe.sha(x) == 'fb5464b0e5360b882580985638fc319d8922c00e7aedf1f97afac31e76b362ec',
          'parent hidden digest differs from field_preserve replay')
    print('Parent replay matches', flush=True)
    edges = ink_alt.features(images)[:, 64:]
    def read(z):
        frames = (z @ d.T)[:2*m].reshape(-1, 64)
        fields = np.concatenate((np.float32(np.sqrt(.6))*frames, edges), axis=1)
        words = fp.quant(z[2*m:2*(m+k)] @ d[:14].T, 32)
        return fe.pool(fields, bank), words
    a, s = read(x)
    b, t = read(fork)
    observed = dict(tensors_used=len(parent.used), samples_images=m, samples_commands=k,
                    synthetic_for_word_check=len(fp.AUX),
                    fp32_changed_state_words=fp.count(x != fork), fp32_max_hidden_change=fp.peak(x-fork),
                    fp32_changed_class_scores=fp.count(a != b), fp32_max_class_change=fp.peak(a-b),
                    fp32_winner_changes=fp.count(a.argmax(1) != b.argmax(1)),
                    fp32_command_symbol_changes=fp.count(s != t))
    return dict(artifact=info, replay=observed,
                balanced=update(x, drives, p, parent.cfg.effective_residual_scale, d))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ['stem', 'field', 'intent', 'seq', 'patch', 'out']:
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    check(args.seq.name == 'seq.in' and not args.patch.exists() and
          not args.out.exists(), 'unlabeled input and fresh output required')
    report = run(args)
    with args.out.open('x') as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write('\n')
