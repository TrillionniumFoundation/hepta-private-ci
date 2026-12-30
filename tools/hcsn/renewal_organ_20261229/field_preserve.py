"""Direct cross-head edit and lattice certificate for the pinned 0.1B PERC1 stem.

Uses the two published heads without gold labels. CPU only. Rebuilds native
HIA Q24 and Q38 heads. The matrix projections and edit are on the host.
"""
from pathlib import Path
import argparse
import json
import tempfile

import numpy as np
from scipy.linalg import hadamard
from sklearn.datasets import load_digits
import batched
import field_edit as fe
import forge
import ink
import ink_alt
import language_cell as lc
from tools.hcsn.renewal_organ_20261229 import hia_joint as joint, hia_readout as head

PARENT = 'c1b046e0e54098d90faaac554495f862fdfc2db80376043949ce4efcf6a06caf'
DECODER = '0c46f72c9f7cb0b7e7754a5ef5fc19ea3de849b7a30b35d191486cfbdc24425d'
FIELD = 'e8f415c9fe5c5ad8dbbbdca45458267fbdf5c2a5cba630a694d2b804c79fa3f3'
TOKENS = '685d2f1187717d6cbb30cce72ecac5e202fa44221314b84f8e2fb16e8d9aae18'
INTENT = '17141cad3c9e4b9b66320d5bd1d52d5f5d9f776fc229c0973037d65486a19acc'
WORDS = ('add', 'restaurant', 'weather', 'play', 'rate', 'find', 'cinema')
AUX = [f'{a} {b}' for a in WORDS for b in WORDS] + [
    'weather play zxq zxq', 'play weather zxq zxq', 'zxq play', 'zxq weather']
Q = 1 << 24
check = head.check


def count(x):
    return int(np.count_nonzero(x))


def peak(x):
    return float(np.max(np.abs(x)))


def changes(a, b):
    return count(np.any(a.reshape(len(a), -1) != b.reshape(len(b), -1), axis=1))


def imax(x):
    return max(abs(int(x.min())), abs(int(x.max())))


def quant(x, q):
    check(np.isfinite(x).all() and peak(x) * q < 2**61, 'quantizer domain')
    return np.rint(x.astype('<f8') * q).astype('<i8')


def ip(a, b):
    """Exact rows of a against rows of b with a checked conservative bound."""
    check(a.dtype == b.dtype == '<i8' and a.ndim == b.ndim == 2, 'integer rows')
    check(a.shape[1] * imax(a) * imax(b) < 2**63, 'possible i64 overflow')
    return a @ b.T


def rne(n, d):
    """Nearest integer, ties to even, also for negative numerators."""
    quotient, rem = np.divmod(n, d)
    return quotient + ((2 * rem > d) | ((2 * rem == d) & (quotient % 2 != 0)))


class Parent:
    def __init__(self, folder):
        self.folder = folder
        path = folder / 'manifest.json'
        check(forge.sha(path) == PARENT, 'manifest')
        self.m = json.loads(path.read_text())
        check(self.m['source'] == forge.pin() and self.m['preset'] == '0.1B', 'source')
        self.cfg = forge.program.config_for('0.1B')
        self.used = set()

    def take(self, n):
        path = self.folder / (n + '.npy')
        check(forge.sha(path) == self.m['tensors'][n]['sha256'], n)
        a = np.load(path, allow_pickle=False)
        check(a.dtype == '<f4' and np.isfinite(a).all(), n)
        self.used.add(n)
        return a

    def dense(self, inputs, patch):
        x = batched.linear(inputs, self.take('input_projection.weight'),
                           self.take('input_projection.bias'))
        for i in range(self.cfg.layers):
            w = {s + '.' + t: self.take(f'blocks.{i}.{s}.{t}') for s in
                 ('drive', 'time', 'gate', 'out') for t in ('weight', 'bias')}
            if i == 23:
                y = x.copy()
                # Replay a separately edited fork from exactly the same input.
                w2 = dict(w)
                w2['out.weight'] = w['out.weight'].copy()
                w2['out.weight'][:, :15] = patch['out23_cols']
                for j in range(0, len(x), 256):
                    y[j:j+256] = batched.layer(y[j:j+256], w2, self.cfg)
            for j in range(0, len(x), 256):
                x[j:j+256] = batched.layer(x[j:j+256], w, self.cfg)
        check(self.used == set(self.m['tensors']) - {'ink.weight'}, 'tensor coverage')
        check(np.isfinite(x).all() and np.isfinite(y).all(), 'nonfinite state')
        return x.reshape(-1, 1024), y.reshape(-1, 1024)


def compile_edit(parent, field, intent, path):
    """Read frozen matrices and write two separate forks before opening any events."""
    with np.load(field, allow_pickle=False) as f, np.load(intent, allow_pickle=False) as l:
        check(f['parent'].item() == l['parent'].item() == PARENT and
              f['generation'].item() == 1, 'parent/generation')
        d, bank, lex, weights = f['decoder'], f['field'], l['tokens'], l['weights']
        check(fe.sha(d) == DECODER and fe.sha(bank) == FIELD and
              fe.sha(lex) == TOKENS and fe.sha(weights) == INTENT, 'published heads')
        check(np.array_equal(d, parent.take('input_projection.weight').T / 16) and
              np.array_equal(l['decoder'], d[:14]), 'decoder mismatch')
        check(all(np.array_equal(l[k], v) for k, v in
                  [('priority', lc.PRIORITY), ('half', lc.HALF), ('combine', lc.SUM)]),
              'intent program')
        keys = [tuple(s.split()) for s in lex]
        k0, w0 = lc.lexicon()
        check(k0 == keys and np.array_equal(w0, weights), 'hand lexicon')
    h = hadamard(32, dtype='<i8')[:, 1:]
    b = np.tile(np.vstack((h, h[::-1])), (16, 1))
    check(np.array_equal(ip(b.T, b.T), np.eye(31) * 1024), 'orthogonality')
    # A common exact dyadic denominator exists for these stored binary32 values.
    lifted = d.astype('<f8') * 2**45
    check(np.array_equal(lifted, lifted.astype('<i8')), 'dyadic lift')
    nulls = {}
    for bits in [8, 12, 16, 20, 24, 28, 30, 32, 45]:
        cert = ip(quant(d, 1 << bits), b.T)
        nulls[str(bits)] = imax(cert)
        check(nulls[str(bits)] == 0, 'uncertified write direction')
    check(np.linalg.matrix_rank(d.astype('<f8')) == 32, 'numerical rank')
    # Exact full rank over Q by a nonzero modular minor. Work in Python ints.
    prime = 1000003
    mat = [[int(v) % prime for v in row] for row in lifted]
    pivots = []
    for col in range(1024):
        r = len(pivots)
        s = next((i for i in range(r, 32) if mat[i][col]), None)
        if s is None:
            continue
        mat[r], mat[s] = mat[s], mat[r]
        inv = pow(mat[r][col], -1, prime)
        for i in range(r+1, 32):
            a = mat[i][col] * inv % prime
            mat[i] = [(x - a*y) % prime for x, y in zip(mat[i], mat[r])]
        pivots.append(col)
        if len(pivots) == 32:
            break
    check(len(pivots) == 32, 'missing full rank minor')
    b = b[:, :15]
    v = (b / 32).astype('<f4')
    h = np.vstack((d[:14], np.zeros(1024, '<f4')))
    old = parent.take('blocks.23.out.weight')[:, :15]
    edited = old + v
    check(count(edited != old) == old.size, 'empty direct update')
    with path.open('xb') as stream:
        np.savez_compressed(stream, parent=np.array(PARENT), B=b.astype('i1'),
                            H=h, V=v, out23_cols=edited)
    with np.load(path, allow_pickle=False) as z:
        patch = {k: z[k] for k in z.files}
    for key, expected in [('B', b), ('H', h), ('V', v), ('out23_cols', edited)]:
        check(np.array_equal(patch[key], expected), 'checkpoint changed')
    info = dict(parent_sha256=PARENT, field_sha256=FIELD, decoder_sha256=DECODER,
                intent_weights_sha256=INTENT, tokens_sha256=TOKENS,
                patch_sha256=forge.sha(path), patch_bytes=path.stat().st_size,
                patch_arrays={k: fe.sha(a) for k, a in patch.items()},
                lift_bits=45, cert_max_int_residual=nulls, cert_columns=31,
                rank_prime=prime, rank_mod_p_pivots=pivots, exact_rank=32,
                real_nullity=992, selected_columns=15,
                last_layer_replaced_coefficients=old.size,
                last_layer_delta_rounding_max=peak(edited.astype(float)-old-v),
                last_layer_real_decoder_leak_max=peak(d.astype(float) @
                                                     (edited.astype(float)-old)))
    return d, bank, keys, weights, patch, info


def real_edit(x, v, h, m):
    z = x @ h.T
    z[:, -1] = m
    return x + (z - x @ v) @ v.T


def lattice(x, d, b, m, bits):
    """Round on the shared integer sublattice or independently by coordinate."""
    q = 1 << bits
    xq, dq = quant(x, q), quant(d, q)
    check(count(ip(dq, b.T)) == 0, 'null certificate')
    base = ip(xq, dq)
    target = base[:, :15].copy()
    target[:, -1] = int(m * q * q)
    proj = ip(xq, b.T)
    check(imax(proj) * (q//32) + imax(target) < 2**62, 'residual bound')
    numer = target - (q//32) * proj
    step = rne(numer, 32*q)
    delta = ip(step, b)
    alt_delta = rne(ip(numer, b), 32*q)
    check(max(imax(alt_delta), imax(delta)) + imax(xq) < 2**61, 'sum bound')
    guard = xq + delta
    naive = xq + alt_delta
    decoded, alternative = ip(guard, dq), ip(naive, dq)
    check(np.array_equal(base, decoded), 'lattice broke a decoder word')
    actual = ip(guard, b.T)
    check(imax(actual) * (q//32) + imax(target) < 2**62, 'readback bound')
    err = target - (q//32) * actual
    check(imax(err) <= 16*q and not count(rne(err, 32*q)), 'error or idempotence')
    stats = dict(scale=q, words=int(base.size), exact_decoder_word_changes=count(base != decoded),
                 coordinate_word_changes=count(base != alternative),
                 coordinate_max_decoder_delta=peak(base-alternative) / q**2,
                 lattice_side_channel_bound=16/q, lattice_side_channel_max=peak(err) / q**2,
                 max_coordinate_edit=peak(delta)/q, changed_state_words=count(delta),
                 second_write_changes=0)
    return (base / q**2, decoded / q**2, alternative / q**2,
            actual / (32*q), ip(naive, b.T) / (32*q), stats)


def rewrite_stream(states, d, b):
    """Repeated retargeting test. Values are prescribed, not learned."""
    # Both old decoders are protected because L is a literal prefix of D.
    # Use 64 language events and 64 image events in one fixed 128-row panel.
    x = quant(states, Q)
    dq = quant(d, Q)
    base = ip(x, dq)
    greatest = 0
    changed = 0
    for t in range(64):
        # Permute the selected 14 decoder rows and flip one external bit.
        selectors = np.roll(np.arange(14), t % 14)
        target = np.column_stack((base[:, selectors],
                                  np.full(len(x), (1+2*(t%2))*(Q*Q//4), dtype='<i8')))
        proj = ip(x, b.T)
        check(imax(proj) * (Q//32) + imax(target) < 2**62, 'stream bound')
        delta = ip(rne(target - (Q//32)*proj, 32*Q), b)
        check(imax(delta) + imax(x) < 2**61, 'stream sum')
        x += delta
        changed += count(delta)
        check(np.array_equal(ip(x, dq), base), 'stream drift')
        proj = ip(x, b.T)
        check(imax(proj) * (Q//32) + imax(target) < 2**62, 'readback bound')
        greatest = max(greatest, imax(target - (Q//32)*proj))
        check(greatest <= 16*Q, 'stream error')
    return dict(rewrites=64, event_rows=len(x), protected_words_checked=64*base.size,
                protected_word_changes=0, total_state_word_changes=changed,
                max_channel_error=greatest/Q**2, upper_bound=16/Q)


def native_intents(engine, words):
    """Reject an invalid utterance as a unit. Never clamp to make the HIA code pass."""
    good = ((words >= 0) & (words <= 31)).all(axis=(1, 2))
    out = np.full((len(words), 7), -1, dtype='<i8')
    before = engine.calls
    for i in np.flatnonzero(good):
        row = (words[i].reshape(-1) * (Q//32)).tolist() + [0]*4
        u, r = engine.step(row, lc.HALF, lc.Z)
        a, t = engine.step(u + (0,)*12, lc.SUM, lc.Z)
        check(not any(r) and not any(t), 'HIA Q38 carry')
        ref = words[i].reshape(2, 2, 7).sum(axis=(0, 1))
        check(np.array_equal(a[:7], ref * (Q//128)), 'HIA Q38 sum')
        out[i] = np.array(a[:7]) // (Q//128)
    return out, good, engine.calls - before


def q24_pool(v, bankq):
    """Exact integer oracle using binary64 products and sums under the checked bound."""
    a = quant(v, Q)
    check(max(peak(a), peak(bankq)) <= Q, 'field input domain')
    def maxnorm2(t):
        return int(np.sum(t*t, axis=1).max())   # <= 320*Q**2 < 2**63
    check(maxnorm2(a) * maxnorm2(bankq) < 2**106, 'Cauchy bound')
    raw = a.astype('<f8') @ bankq.astype('<f8').T
    top = np.sort(raw.reshape(-1, 10, 8, 108).max(-1), axis=-1).astype('<i8')
    return 4*top[:, :, -1] + top[:, :, -2]


def run(args):
    parent = Parent(args.stem)
    d, bank, keys, weights, patch, info = compile_edit(
        parent, args.field, args.intent, args.patch)
    h, v, b = patch['H'], patch['V'], patch['B'].astype('<i8')
    # First access to observations. No target or label is used.
    images = load_digits().images / 16.
    lines = lc.fixture(args.seq)
    n, k = len(images), len(lines)
    check((n, k) == (1797, 700), 'sample counts')
    text, _ = lc.encode(lines + AUX, keys, weights)
    raw = np.concatenate((ink.features(images), text), axis=0)
    edges = ink_alt.features(images)[:, 64:]
    x, internal = parent.dense(raw, patch)
    info.update(tensors_used=len(parent.used),
                coefficients_used=sum(parent.m['tensors'][key]['count'] for key in parent.used),
                images=n, utterances=k, synthetic=len(AUX), raw_sha256=fe.sha(raw),
                hidden_sha256=fe.sha(x), fitted_samples=0, labels_consulted=0,
                layers=parent.cfg.layers, gradient_steps=0)
    print('verified parent and executed both final-layer forks', flush=True)
    with tempfile.TemporaryDirectory(prefix='field_preserve_') as folder:
        engine, q24, builds = joint.build(Path(folder))
    bankq = quant(bank, Q)
    truth = (text[:, :, :14]*32).astype('<i8')
    baseline = {}
    report = {}
    native_result = None
    # Keep the two language axes separate. The old head pools them.
    def observe(name, decoded, private, compare, fixed=False, native=False, separate=None):
        nonlocal native_result
        check(np.isfinite(decoded).all(), 'finite decoder')
        z = decoded[:2*n].reshape(-1, 64)
        word_channels = decoded[2*n:, :14].reshape(-1, 2, 14)
        if not fixed:
            # A separate GEMM with the published language decoder is used below.
            word_channels = separate.reshape(-1, 2, 14)
        words = quant(word_channels, 32)
        pooled, valid, calls = native_intents(engine, words)
        aux = private[2*n:].reshape(-1, 2, 15)
        error = peak(word_channels[:k] - truth[:k]/32)
        summary = dict(max_symbol_input_error=error,
                       half_cell_margin=1/64-error, rejected=count(~valid[:k]),
                       vs_raw_symbol_changes=count(words[:k] != truth[:k]),
                       q38_calls_including_synthetic=calls,
                       discrete_trace_sha256=fe.sha(words[:k]), sums_sha256=fe.sha(pooled[:k]),
                       private_ordered_trace_correct=k-changes(quant(aux[:k, :, :14], 32), truth[:k]),
                       private_metadata_correct=count(aux[:k, :, -1] > .5))
        fields = np.concatenate((np.float32(np.sqrt(.6))*z, edges), axis=1)
        score = q24_pool(fields, bankq) if fixed else fe.pool(fields, bank)
        divisor = 5*Q**2 if fixed else 1
        if native:
            # All 1,797 guarded images through actual native HIA. The parent and
            # guard have already been checked to give identical integer inputs.
            native_scores, winners, native_result = head.q24_head(q24, fields, bank)
            check(np.array_equal(score/divisor, native_scores) and
                  np.array_equal(score.argmax(1), winners), 'native PERC mismatch')
        baseline[name] = (z, word_channels, words, pooled, valid, score, aux, fields)
        z0, u0, w0, p0, ok, s0, _, f0 = baseline[compare]
        both = valid[:k] & ok[:k]
        fp_pool, fp_valid = baseline['fp32'][3:5]
        both_fp = valid[:k] & fp_valid[:k]
        fp_routes = lc.argmax(fp_pool[:k][both_fp])
        summary.update(max_delta=peak(word_channels[:k]-u0[:k]),
                       comparable_vs_fp32=count(both_fp),
                       changed_routes_vs_fp32=count(lc.argmax(pooled[:k][both_fp]) != fp_routes),
                       routes_sha256=fe.sha(lc.argmax(pooled[:k]).astype('<i8')) if valid[:k].all() else None,
                       changed_symbols=count(words[:k] != w0[:k]),
                       changed_traces=changes(words[:k], w0[:k]),
                       changed_validity=count(valid[:k] != ok[:k]),
                       comparable_utterances=count(both),
                       changed_sums=changes(pooled[:k][both], p0[:k][both]),
                       changed_routes=count(lc.argmax(pooled[:k][both]) != lc.argmax(p0[:k][both])))
        fp_z, fp_scores = baseline['fp32'][0], baseline['fp32'][5]
        vision = dict(max_decoder_delta=peak(z-z0), changed_decoder_words=count(z != z0),
                      max_decoder_delta_vs_fp32=peak(z-fp_z),
                      max_class_delta_vs_fp32=peak(score.astype('<f8')/divisor - fp_scores),
                      changed_fields=changes(fields, f0),
                      changed_class_scores=count(score != s0),
                      changed_score_vectors=changes(score, s0),
                      max_class_delta=peak(score-s0)/divisor,
                      changed_winners=count(score.argmax(1) != s0.argmax(1)),
                      changed_winners_vs_fp32=count(score.argmax(1) != baseline['fp32'][5].argmax(1)),
                      scores_sha256=fe.sha(score))
        report[name] = dict(against=compare, language=summary, vision=vision)

    wrong = 4*d[np.roll(np.arange(15), -1)].T.copy()
    guarded = real_edit(x, v, h, .75)
    for label, a in [('fp32', x), ('fp32_out23', internal),
                     ('fp32_lanes', guarded), ('fp32_nonnull', real_edit(x, wrong, h, .75))]:
        separate = a[2*n:] @ d[:14].T
        observe(label, a @ d.T, a @ v, 'fp32', separate=separate)
        report[label].update(changed_hidden=count(a != x), max_hidden_delta=peak(a-x))
    # Prior exports are used as fixed digests only, never as supervision.
    info['same_prior_perc_scores'] = report['fp32']['vision']['scores_sha256'] == (
        '9682800986071cd424932cf0f90a4bfed3db65690009575a4f3b70dc3e59a82b')
    info['same_prior_intent_routes'] = report['fp32']['language']['routes_sha256'] == (
        '3220cc7488529b902a27f6ff33055812e588340fba61131c047c94299220d833')
    protected = baseline['fp32_lanes']
    check(np.array_equal(protected[2], truth), 'symbol preservation')
    check(np.array_equal(quant(protected[6][:, :, :14], 32), truth), 'private readback')
    # The stored FP32 body can introduce nonzero roundoff on a second write.
    info['fp32_second_write_max'] = peak(real_edit(guarded, v, h, .75) - guarded)
    info['fp32_second_write_changed'] = count(real_edit(guarded, v, h, .75) != guarded)
    print('evaluated FP32 and off-null controls', flush=True)
    stream = rewrite_stream(np.vstack((x[:64], x[2*n:2*n+64])), d, b)
    certificates = {}
    for bits in (8, 12, 24):
        prefix = f'q{bits}'
        base, guard, naive, memory, unguarded, cert = lattice(x, d, b, .75, bits)
        certificates[prefix] = cert
        original = ip(quant(x, 1 << bits), b.T) / (32 * (1 << bits))
        observe(prefix, base, original, prefix, True)
        observe(prefix + '_coordinate', naive, unguarded, prefix, True)
        observe(prefix + '_lanes', guard, memory, prefix, True, native=(bits == 24))
        check(np.array_equal(baseline[prefix][7], baseline[prefix + '_lanes'][7])
              and np.array_equal(baseline[prefix][5], baseline[prefix + '_lanes'][5]),
              'protected field divergence')
        lanes = report[prefix + '_lanes']
        check(lanes['language']['changed_traces'] == 0 and lanes['language']['changed_sums'] == 0
              and lanes['vision']['changed_score_vectors'] == 0, 'protected readout')
        print('finished', prefix, flush=True)
    check(np.array_equal(baseline['q24_lanes'][2], truth), 'Q24 words')
    # Recovery of event order in 21 unordered pairs. The two within-half inputs
    # deliberately collapse before the parent. A write cannot separate them.
    a0 = baseline['fp32'][3][k:]
    a1 = protected[3][k:]
    trace = quant(protected[6][k:, :, :14], 32)
    pairs = [(7*i+j, 7*j+i) for i in range(7) for j in range(i+1, 7)]
    coll = sum(np.array_equal(a0[i], a0[j]) for i, j in pairs)
    distinct = sum(not np.array_equal(trace[i], trace[j]) for i, j in pairs)
    check(coll == distinct == 21 and np.array_equal(text[k+49], text[k+50]) and
          np.array_equal(trace[49], trace[50]), 'collision controls')
    # Paired counterfactuals on identical pre-edit states. Each independent bit
    # comes from an explicit external signal. No bit is inferred from a command.
    same = x[2*(n+k):2*(n+k+49)]
    marks = np.array([.25, .75], dtype='<f4')
    written = np.stack([(real_edit(same, v, h, m) @ v)[:, -1] for m in marks])
    tags = (marks[:, None] > .5)
    metadata_right = count((written > .5) == tags)
    metadata_off = count(((same @ v)[:, -1] > .5) == tags)
    check(metadata_right == 196 and metadata_off == 98, 'external tag')
    # First event identical. A scheduler that reads lane 15 chooses the second
    # event. The old language route is compared for EACH fixed continuation.
    pos = 2*(n+k+51)
    check(np.array_equal(x[pos], x[pos+2]), 'prefix mismatch')
    before = int(x[pos] @ v[:, -1] > .5)
    after = int(guarded[pos] @ v[:, -1] > .5)
    old, new = lc.argmax(a0[51:]), lc.argmax(a1[51:])
    check(np.array_equal(old, new) and old[before] != new[after], 'feedback witness')
    witnesses = dict(unordered_pairs=len(pairs), old_sum_collisions=coll,
                     private_traces_separated=distinct,
                     within_half_collision=AUX[49:51], same_encoding=True,
                     same_private_trace=True, tag_trials=int(written.size),
                     supplied_tag_correct=metadata_right, no_tag_correct=metadata_off,
                     feedback=dict(continuations=AUX[51:], old_fixed_routes=old.tolist(),
                                   new_fixed_routes=new.tolist(), selected_before=before,
                                   selected_after=after, route_before=int(old[before]),
                                   route_after=int(new[after])))
    info.update(q38_native_calls=engine.calls,
                q24_native_full_images_arm='q24_lanes',
                q24_integer_oracle_all_quantized_arms=True)
    return dict(identity=info, builds=builds, branches=report, lattice=certificates,
                native_q24=native_result, witnesses=witnesses, stream=stream)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ['stem', 'field', 'intent', 'seq', 'patch', 'out']:
        p.add_argument('--'+name, type=Path, required=True)
    args = p.parse_args()
    check(args.seq.name == 'seq.in', 'only unlabeled utterances')
    check(not args.patch.exists() and not args.out.exists(), 'choose fresh output paths')
    result = run(args)
    with args.out.open('x') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
