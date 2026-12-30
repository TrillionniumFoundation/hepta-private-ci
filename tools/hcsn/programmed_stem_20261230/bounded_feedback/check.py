"""Standalone local HIA verification. Only the independent test oracle grows with time."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from accumulator import Accumulator, LocalHIA, certified_decision, Q, D, F, K, TAU


HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
BOUND = 127 / (2 * (F - 1))


def check(ok):
    if not ok:
        raise AssertionError('bounded feedback mismatch')


def reference_step(weights, p, label, share):
    # Evaluate a dense transition matrix on arbitrary-precision integers.
    new = [w * (v if label else Q-v) for w, v in zip(weights, p)]
    if not share:
        return tuple(new)
    return tuple(sum((253 if i == j else 1) * new[j] for j in range(4)) for i in range(4))


def round_reference(weights):
    # Nearest integer then repair the sum, independent of the floor/sort implementation.
    den = sum(weights)
    targets = [w * D for w in weights]
    words = [(2 * z + den) // (2 * den) for z in targets]
    while (gap := D - sum(words)) != 0:
        sign = 1 if gap > 0 else -1
        i = max(range(4), key=lambda j: (sign * (targets[j] - words[j]*den), -sign*j))
        words[i] += sign
    return tuple(words)


class Trial:
    """Evaluation-only instrument. Compare both priors at two numeric precisions."""
    def __init__(self, kernel, share, source=None):
        self.model = Accumulator(kernel, share) if source is None else source.model.split(True)
        self.reference = (1,)*4 if source is None else source.reference
        self.share = share
        self.n = self.changed = self.uncertain = self.zeros = self.max_bits = 0
        self.max_error = self.max_tv = 0.
        self.min_tick = D
        self.trace = sha256()

    def predict(self, token, same, p):
        score, act = self.model.predict(token, same, p)
        check(score == sum(x*y for x, y in zip(self.model.weights, p)))
        check(act == (10 * score > 9 * K))
        num = sum(x*y for x, y in zip(self.reference, p))
        den = Q * sum(self.reference)
        ideal = 10 * num > 9 * den
        delta = abs(score * den - num * K)
        self.max_error = max(self.max_error, delta / (den*K))
        self.changed += int(act != ideal)
        if self.share:
            check(delta * (2*(F-1)) <= 127*den*K)
            decision = certified_decision(score)
            if decision is not None:
                check(decision == act == ideal)
            else:
                self.uncertain += 1
        self.trace.update(score.to_bytes(9, 'big') + bytes([act, ideal]))
        self.n += 1
        return {'bounded': (score/K, act), 'exact': (num/den, ideal)}

    def reveal(self, token, same, p, y):
        before = self.model.weights
        self.model.reveal(token, y)
        w = self.model.weights
        if same:
            self.reference = reference_step(self.reference, p, y, self.share)
            check(w == round_reference(reference_step(before, p, y, self.share)))
        else:
            check(w == before)
        den = sum(self.reference)
        diff = sum(abs(x*den-z*D) for x, z in zip(w, self.reference))
        self.max_tv = max(self.max_tv, diff / (2*den*D))
        self.min_tick = min(self.min_tick, min(w))
        self.max_bits = max(self.max_bits, den.bit_length())
        self.zeros += w.count(0)
        if self.share:
            check(diff*(F-1) <= 127*den*D)
            check(self.min_tick >= F)
            snap = self.model.checkpoint()
            check(len(snap) == 24 and Accumulator.restore(self.model.kernel, snap).weights == w)
        self.trace.update(b''.join(x.to_bytes(7, 'big') for x in w))

    def summary(self):
        return dict(predictions=self.n, max_abs_score_error=self.max_error, max_state_tv=self.max_tv,
                    decision_changes=self.changed, uncertified=self.uncertain if self.share else None,
                    min_state_ticks=self.min_tick, zero_coordinates=self.zeros,
                    oracle_denominator_peak_bits=self.max_bits, trace_sha256=self.trace.hexdigest())


def pair(kernel, source=None):
    return {key: Trial(kernel, key == 'switch', None if source is None else source[key])
            for key in ('static_prior', 'switch')}


def predict(pairing, token, same, p):
    return {name+'_'+method: value for name, trial in pairing.items()
            for method, value in trial.predict(token, same, p).items()}


def reveal(pairing, token, same, p, y):
    for trial in pairing.values():
        trial.reveal(token, same, p, y)


def nll(prob, y):
    return -math.log(prob if y else 1-prob)


def scores(records, labels):
    result = {}
    for k in records[0]:
        values = [r[k] for r in records]
        loss = math.fsum(nll(p, y) for (p, _), y in zip(values, labels))
        fp = sum(int(a and not y) for (_, a), y in zip(values, labels))
        fn = sum(int(not a and y) for (_, a), y in zip(values, labels))
        result[k] = dict(total_nll=loss, cost=9*fp+fn, false_positive=fp, missing=fn,
                         proposals=sum(int(a) for _, a in values))
    return result


def contrasts(records):
    result = {}
    for key, left, right in (
        ('input_quantization', 'static_prior_exact', 'float'),
        ('prior_change', 'switch_exact', 'static_prior_exact'),
        ('bounded_arithmetic', 'switch_bounded', 'switch_exact'),
    ):
        result[key] = dict(max_abs_score_delta=max(abs(r[left][0]-r[right][0]) for r in records),
                           decision_changes=sum(int(r[left][1] != r[right][1]) for r in records))
    return result


def episode(kernel, signals, labels, base, fb):
    check(fb.run_episode(signals, labels)['digest'] == base['digest'])
    active = [(fb.Editor(), pair(kernel))]
    history = [[], []]
    for t, obs in enumerate(signals):
        if t == 50:
            parent, root = active[0]
            saved = root['switch'].model.checkpoint()
            active = [(parent.split(True), pair(kernel, root)), (parent.split(False), pair(kernel))]
        pending = []
        for i, (host, models) in enumerate(active):
            f = host.predict(obs)['inherit']
            same, raw = host.outstanding[2:]
            p = tuple(round(float(x)*Q) for x in raw)
            row = predict(models, t, bool(same), p)
            row['float'] = (f, f > .9)
            history[i].append(row)
            pending.append((host, models, bool(same), p))
        # Reveal only after every branch has predicted.
        y = int(labels[t])
        for host, models, same, p in pending:
            host.reveal(t, y)
            reveal(models, t, same, p, y)
    check(saved == root['switch'].model.checkpoint())
    full = scores(history[0], labels)
    inherit = scores(history[0][50:], labels[50:])
    reset = scores(history[1], labels[50:])
    for result, previous in ((full['float'], base['full']['inherit']),
                             (inherit['float'], base['tail']['inherit']),
                             (reset['float'], base['tail']['reset'])):
        check(result['cost'] == previous['cost'] and
              abs(result['total_nll']-previous['total_nll']) < 1e-10)
    gates = {k: all(inherit[k]['total_nll'] < z['total_nll'] and inherit[k]['cost'] <= z['cost']
                    for z in (reset[k], base['tail']['static'])) for k in full}
    return dict(full=full, tail_inherit=inherit, tail_reset=reset, passed=gates,
                contrasts_150=contrasts(history[0]+history[1]),
                checks={name: {k:v.summary() for k,v in branch.items()}
                        for name, (_, branch) in zip(('prefix','inherit','reset'),
                        [(parent, root)]+active)})


def panel(kernel, root, checkpoint):
    import feedback as fb
    import numpy as np
    lock = json.loads((ENGINE/'FEEDBACK_LOCK.json').read_text())
    base = json.loads((ENGINE/'FEEDBACK_RESULTS.json').read_text())
    check(fb.freeze(root, checkpoint) == lock)
    x, y = fb.read_rows(root, 'test')
    p = fb.load_pen(checkpoint).logits(x)
    bins = [sorted(np.where(y == i)[0].tolist(),
                   key=lambda j: sha256(f"paired-v4:{j}".encode()).digest()) for i in range(10)]
    samples = fb.fresh.load(root/'v4raw', root/'fsdd'/'FSDD_RECORDING_PINS.json')
    out = {}
    for speaker, (pcm, length, label) in samples.items():
        rows = [bins[(int(d)+(0 if i%2 == 0 else 1+i//2%9))%10].pop(0) for i,d in enumerate(label)]
        expected = base['speakers'][speaker]
        check(sha256(np.array(rows, '>i4').tobytes()).hexdigest() == expected['pen_index_digest'])
        z = fb.transfer.logits(pcm, length)
        obs = [fb.observation(a, b, lock) for a, b in zip(p[rows], z)]
        target = (p[rows].argmax(1)==y[rows]) & (z.argmax(1)==label) & (y[rows]==label)
        out[speaker] = episode(kernel, obs, target, expected, fb)
    return out


def challenge(kind, t, w):
    if kind == 'reversal':
        return (7*Q//8, Q//8)*2, int(t < 2048)
    if kind == 'rotating':
        p = (Q-1678, 1678, Q//2-1, Q//2+1)
        r = (t//8) % 4
        return p[r:]+p[:r], (t//17+t//31) % 2
    # Choose the fourth coordinate by solving for an almost tied weighted mean.
    center = 9*Q//10
    prefix = (center - 256, center + 256, center + (t%63)-31)
    missing = TAU - sum(a*b for a, b in zip(prefix, w))
    last = max(1678, min(Q-1678, (2*missing+w[3])//(2*w[3])))
    return (*prefix, last), int((t % 10) != 9)


def stress(kernel, kind):
    models = pair(kernel)
    losses = {}
    prior_changes = 0
    for t in range(4096):
        p, y = challenge(kind, t, models['switch'].model.weights)
        row = predict(models, t, True, p)
        reveal(models, t, True, p, y)
        prior_changes += int(row['switch_exact'][1] != row['static_prior_exact'][1])
        for key, (prob, _) in row.items():
            losses[key] = losses.get(key, 0.) + nll(prob, y)
    if kind == 'reversal':
        check(len(set(models['static_prior'].reference)) == 1)
        check(models['static_prior'].min_tick == 0)
    return dict(total_nll=losses, prior_decision_changes=prior_changes,
                checks={k:v.summary() for k,v in models.items()})


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('invalid input accepted')


def guards(kernel):
    m = Accumulator(kernel)
    p = (Q//2,)*4
    checks = [lambda: m.predict(0, True, (Q,)*4), lambda: m.predict(0, False, p),
              lambda: m.predict(-1, True, p), lambda: m.predict(1<<64, True, p),
              lambda: m.reveal(0, 0), lambda: Accumulator.restore(kernel, bytes(24)),
              lambda: Accumulator.restore(kernel, bytes(23))]
    for fn in checks:
        reject(fn)
    m.predict(0, False, (0,)*4)
    busy = [lambda: m.reveal(1, 0), lambda: m.reveal(0, 1), lambda: m.reveal(0, True),
            lambda: m.predict(1, True, p), lambda: m.split(True), m.checkpoint]
    for fn in busy:
        reject(fn)
    m.reveal(0, 0)
    for score in (0, TAU-1, TAU, TAU+1, K-1, K):
        check(kernel.decision(score) == (10*score > 9*K))
    return len(checks)+len(busy)


def threshold_witness(kernel):
    # Post-pilot construction. An almost uniform first observation gives a small
    # known difference between the first two weights. Solve for opposing offsets
    # in the next two probabilities, accepting only clipped Q24 values.
    c = 9 * Q // 10
    for a in range(500000, 15000000, 401):
        p = (a+1, a, a, a)
        ref = reference_step((1,)*4, p, 1, True)
        w = round_reference(ref)
        gap = w[0] - w[1]
        z = (2*(TAU - c*D - 2*w[3]) + gap) // (2*gap)
        v = (c+z, c-z, c, c+2)
        if not (min(v) >= 1678 and max(v) <= Q-1678):
            continue
        predicted = sum(i*j for i,j in zip(w, v))
        num = sum(i*j for i,j in zip(ref, v))
        den = Q * sum(ref)
        if (10*predicted > 9*K) == (10*num > 9*den):
            continue
        test = Accumulator(kernel)
        test.predict(0, True, p)
        test.reveal(0, 1)
        score, act = test.predict(1, True, v)
        check(test.weights == w and score == predicted)
        check(act != (10*num > 9*den) and certified_decision(score) is None)
        check(abs(den*score-K*num) * (2*(F-1)) <= 127*den*K)
        return dict(first_q24=p, label=1, weights_after_first=w, second_q24=v,
                    bounded_margin=(10*score-9*K)/(10*K),
                    exact_margin=(10*num-9*den)/(10*den), exact_decision=10*num > 9*den,
                    bounded_decision=act, certified_decision=certified_decision(score),
                    method='constructed after the three stress tests')
    raise AssertionError('threshold witness missing')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--panel', nargs=2, metavar=('DATA', 'PAIRED_NPZ'), type=Path)
    args = parser.parse_args()
    kernel = LocalHIA()
    result = dict(alpha='1/64', state_bytes=24, max_scaled_bits=120, uniform_tv_bound=BOUND,
                  new_real_examples=0, rejections=guards(kernel), witness=threshold_witness(kernel),
                  stress={kind:stress(kernel, kind) for kind in ('reversal','rotating','threshold')})
    if args.panel:
        result['replay'] = panel(kernel, *args.panel)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
