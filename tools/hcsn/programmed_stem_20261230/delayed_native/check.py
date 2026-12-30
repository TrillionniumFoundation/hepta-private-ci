"""Finite non-flip certificates for the locked V5 replay. The exact oracle is offline only."""
from fractions import Fraction as R
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
from delayed import evaluate as frozen
from delayed_native.iterator import CONFIG, D, F, K, Q, Delayed, LocalHIA, initial

LOCK = '33e83ce7737faf0675e2e78dcbe55bcd626951ee924caa998245dcb2f86ab398'
RESULTS = 'a106c5073952b4e9329a2b6e8b26b2927faf815f7425a052a7d5b455783619f4'
BOUND = R(253, 2*(F-1))
T = R(9, 10)
T64 = R(.9)
B = 1 << 64


def check(ok):
    if not ok:
        raise AssertionError('V5 replay or certificate mismatch')


def ceil_ratio(a, b):
    return (a + b - 1) // b


def spread(a, b):
    """Integer ceiling of 2^64 times a projective spread bound in TV units."""
    if min(a) == 0 or min(b) == 0:
        return None
    ratios = [R(x, y) for x, y in zip(a, b)]
    z = max(ratios) / min(ratios) - 1
    return ceil_ratio(B*z.numerator, 4*z.denominator)


def rational_inputs(values):
    raw = [v.as_integer_ratio() for v in values]
    scale = max(den for _, den in raw)
    return tuple(a * (scale // b) for a,b in raw), scale


def score(weights, p, den):
    return R(sum(x*v for x,v in zip(weights,p)), den*sum(weights))


def update(weights, vector, k, share):
    masses = [x*y for x,y in zip(weights,vector)]
    if not share:
        return tuple(masses)
    return tuple(sum((k[i] + 504*(i==j))*masses[j] for j in range(4)) for i in range(4))


def project(n):
    """Independent nearest rounding with sum repair, ties by index."""
    den = sum(n)
    z = [x * D for x in n]
    result = [(2*x+den)//(2*den) for x in z]
    while (r := D-sum(result)) != 0:
        step = 1 if r > 0 else -1
        i = max(range(4), key=lambda j:(step*(z[j]-den*result[j]), -step*j))
        result[i] += step
    return tuple(result)


class Exact:
    def __init__(self, k, share):
        self.k, self.share = k, share
        self.binary = self.quantized = k
        self.word = initial(k)
        self.input_ticks = self.posterior_ticks = 0

    def predict(self, p, den, q):
        a = score(self.binary, p, den)
        b = score(self.quantized, q, Q)
        one = max(abs(R(x,den) - R(y,Q)) for x, y in zip(p,q))
        input_bound = one + R(self.input_ticks, B) if any(q) else R(0)
        # Shared models get the all-horizon result. No-share only gets a path bound.
        state_bound = BOUND if self.share else R(self.posterior_ticks, B)
        return a, b, input_bound, state_bound if any(q) else R(0)

    def reveal(self, row, y):
        q = row.ticks
        if not any(q):
            check(y == 0)
            return
        p, den = rational_inputs(row.experts)
        a = p if y else tuple(den-x for x in p)
        b = q if y else tuple(Q-x for x in q)
        self.binary = update(self.binary, a, self.k, self.share)
        self.quantized = update(self.quantized, b, self.k, self.share)
        ideal = update(self.word, b, self.k, self.share)
        self.word = project(ideal)
        self.input_ticks += spread(b, a)
        if self.share:
            self.input_ticks = ceil_ratio(252*self.input_ticks, 253)
        else:
            inc = spread(self.word, ideal)
            self.posterior_ticks = B if inc is None else min(B, self.posterior_ticks+inc)
        tv = R(sum(abs(x*sum(self.quantized)-D*z) for x,z in zip(self.word, self.quantized)),
               2*D*sum(self.quantized))
        check(tv <= (BOUND if self.share else R(self.posterior_ticks, B)))


class Certificate:
    def __init__(self):
        self.n = self.certified = self.tight = self.flips = 0
        self.maxima = {}
        self.min_clearance = self.min_margin = R(1)
        self.closest = None
        self.digest = sha256()

    def observe(self, t, host, a, b, score_word, decision, in_bound, post_bound):
        # Distinguish binary64 arithmetic, expert quantization and prior-state rounding.
        orig, c = R(host), R(score_word,K)
        h = abs(orig-a)
        q = abs(a-b)
        w = abs(b-c)
        check(q <= in_bound and w <= post_bound and decision == (c > T))
        margin = abs(orig-T64)
        radius = h + in_bound + post_bound + abs(T64-T)
        exact_radius = h + q + w + abs(T64-T)
        clear = margin-radius
        if clear < self.min_clearance:
            self.min_clearance = clear
            self.closest = t
        self.min_margin = min(self.min_margin,margin)
        self.n += 1
        self.certified += int(clear > 0)
        self.tight += int(margin > exact_radius)
        self.flips += int((orig > T64) != decision)
        if margin > exact_radius:
            check((orig > T64) == (a > T) == (b > T) == decision)
        for name, val in (('float_arithmetic',h), ('expert_q24',q), ('posterior_q48',w),
                          ('expert_q24_bound',in_bound), ('posterior_q48_bound',post_bound),
                          ('combined_radius',radius)):
            self.maxima[name] = max(self.maxima.get(name,R(0)), val)
        # Store reproducible commitments to integer intervals rather than audio or label rows.
        self.digest.update(json.dumps([t, host.hex(), str(score_word), decision,
             str((margin*B).__floor__()), str((radius*B).__ceil__())]).encode())

    def summary(self):
        lower = int(self.min_margin*B)
        upper = (self.maxima['combined_radius']*B).__ceil__()
        check(lower > upper and self.n == self.certified == self.tight and self.flips == 0)
        return dict(events=self.n, proved_by_propagated_bound=self.certified,
                    proved_by_direct_rational_bound=self.tight, decision_flips=self.flips,
                    min_margin_floor_q64=str(lower), max_radius_ceil_q64=str(upper),
                    global_gap_floor_q64=str(lower-upper),
                    max_abs={k:float(v) for k,v in self.maxima.items()},
                    min_original_margin=float(self.min_margin), worst_event=self.closest,
                    min_propagated_clearance=float(self.min_clearance),
                    interval_digest=self.digest.hexdigest())


def new_refs():
    return {name:Exact(*cfg) for name,cfg in CONFIG.items()}


def counterfactual(kernel, signals, target):
    active = [j for j, s in enumerate(signals) if s[0]][::15]
    for j in active:
        alt = target.copy()
        alt[j] = ~alt[j]
        left, right = Delayed(kernel), Delayed(kernel)
        for t in range(j+5):
            original = (t-5, int(target[t-5])) if t >= 5 else None
            changed = (t-5, int(alt[t-5])) if t >= 5 else None
            obs = signals[t] if t < 250 else None
            check(left.step(obs, original) == right.step(obs, changed))
            check(left.frame() == right.frame())
        # The changed packet has not been delivered before step j+5.
        t = j+5
        obs = signals[t] if t < 250 else None
        left.step(obs, (j, int(target[j])))
        right.step(obs, (j, int(alt[j])))
        check(left.frame() != right.frame())
    return len(active)


def replay(kernel, signals, labels, expected):
    legacy, rows = frozen.run(signals, labels)
    for k, val in legacy.items():
        check(expected[k] == val)
    readers = [frozen.Lane() for _ in range(5)]
    refs = [new_refs() for _ in range(5)]
    certs = {k:Certificate() for k in rows[0]}
    live = Delayed(kernel)
    pending = [None]*5
    received = []
    decisions = []
    frames = sha256()
    splits = []
    for t in range(255):
        i = t % 5
        model = readers[i]
        seq = refs[i]
        before = live.frame()
        frames.update(before)
        restored = Delayed.restore(before, kernel)
        check(restored.frame() == before)
        packet = None
        if t >= 5:
            packet = (t-5, int(labels[t-5]))
            model.feedback(*packet)
            for exact in seq.values():
                exact.reveal(pending[i], packet[1])
        if 125 <= t < 130:
            readers[i] = model = model.split()
            seq['reset'] = Exact(*CONFIG['reset'])
            splits.append(tuple(seq['inherit'].word))
        signal = signals[t] if t < 250 else None
        row = live.step(signal, packet)
        check(row == restored.step(signal, packet) and live.frame() == restored.frame())
        lane = live.lanes[i]
        check(lane.count == bytearray(int(x) for x in model.count.flat))
        check(all(ref.word == lane.weights[name] for name,ref in seq.items()))
        if signal is None:
            check(row is None)
            continue
        check(model.score(t,signal) == rows[t])
        check(np.array_equal(model.last[3], row.experts))
        p, den = rational_inputs(row.experts)
        check(all(R(v,Q) == R(round(R(x*Q,den)),Q) for v,x in zip(row.ticks,p)))
        received.append({name:x/K for name,x in row.scores.items()})
        decisions.append(row.decisions)
        for name, host in rows[t].items():
            if name in seq:
                a,b,eb,wb = seq[name].predict(p, den, row.ticks)
            else:
                a,b = R(host), R(round(host*Q),Q)
                eb,wb = abs(a-b), R(0)
            certs[name].observe(t,host,a,b,row.scores[name],row.decisions[name],eb,wb)
        pending[i] = row
    check(live.cursor == 255 and all(l.pending is None for l in live.lanes))
    check(len(splits) == 5 and len(received) == 250)
    check(Delayed.restore(live.frame(),kernel).frame() == live.frame())
    frames.update(live.frame())

    def summarize(start):
        sums = {}
        for name in certs:
            stat = frozen.f.measure([r[name] for r in received[start:]], labels[start:])
            check(all((r[name] > .9) == d[name] for r,d in zip(received,decisions)))
            baseline = expected['tail' if start else 'full'][name]
            for key in ('proposals','false_positive','missing','cost'):
                check(stat[key] == baseline[key])
            sums[name] = {k:stat[k] for k in ('total_nll','cost','proposals')}
        return sums
    full, tail = summarize(0), summarize(125)
    passed = all(tail['inherit']['total_nll'] < tail[k]['total_nll'] and
                 tail['inherit']['cost'] <= tail[k]['cost'] for k in ('static','stay','reset'))
    check(passed == expected['passed'])
    return dict(certificates={k:v.summary() for k,v in certs.items()}, full=full, tail=tail,
                passed=passed, frame_digest=frames.hexdigest(), frame_checks=256,
                causal_pairs=counterfactual(kernel, signals, labels),
                active=expected['active'], frozen_digest=expected['prediction_digest'],
                inherited_split_q48=splits, final_q48=[l.weights['inherit'] for l in live.lanes])


def guards(kernel):
    m = Delayed(kernel)
    def reject(fn):
        old = m.frame()
        try:
            fn()
        except ValueError:
            check(old == m.frame())
            return
        raise AssertionError('invalid packet admitted')
    obs = (False, 0, .6, .4)
    reject(lambda:m.step(None))
    reject(lambda:m.step(obs,(0,0)))
    reject(lambda:m.step((True,16,.5,.5)))
    reject(lambda:m.step((True,1,float('nan'),.5)))
    reject(lambda:Delayed.restore(bytes(931),kernel))
    reject(lambda:Delayed.restore(bytes(932),kernel))
    for _ in range(5):
        m.step(obs)
    for packet in (None, (1,0), (0,1), (0,False), (0,2)):
        reject(lambda:m.step(obs,packet))
    for t in range(5,250):
        m.step(obs,(t-5,0))
    reject(lambda:m.step(obs,(245,0)))
    for t in range(250,255):
        m.step(None,(t-5,0))
    reject(lambda:m.step(None,(250,0)))
    return 13


def main(data, weights):
    check(frozen.sha((frozen.HERE/'LOCK.json').read_bytes()) == LOCK)
    check(frozen.sha((frozen.HERE/'RESULTS.json').read_bytes()) == RESULTS)
    check(frozen.pinned() == json.loads((frozen.HERE/'LOCK.json').read_text()))
    check(set(CONFIG)==set(frozen.CONFIG))
    for k,(prior,share) in CONFIG.items():
        check(tuple(frozen.CONFIG[k][0]*8)==prior and frozen.CONFIG[k][1]==int(share)/64)
    cal = json.loads((ENGINE/'FEEDBACK_LOCK.json').read_text())
    check(frozen.f.freeze(data,weights)==cal)
    baseline = json.loads((frozen.HERE/'RESULTS.json').read_text())
    x, y = frozen.f.read_rows(data,'test')
    pen = frozen.f.load_pen(weights).logits(x)
    pairings = frozen.pair(y)
    kernel = LocalHIA()
    out = {}
    for speaker,(pcm,length,label) in frozen.samples(data).items():
        idx = pairings[speaker]
        check(np.array_equal(label,[int(n[0]) for n in frozen.groups()[speaker]]))
        expected = baseline['speakers'][speaker]
        check(frozen.sha(np.asarray(idx,'>i4').tobytes()) == expected['row_digest'])
        z = frozen.transfer.logits(pcm,length)
        signals = [frozen.f.observation(a,b,cal) for a,b in zip(pen[idx],z)]
        truth = (pen[idx].argmax(1)==y[idx]) & (z.argmax(1)==label) & (y[idx]==label)
        out[speaker] = replay(kernel, signals, truth, expected)
    check(set(out) == set(baseline['speakers']))
    all_certs = [c for s in out.values() for c in s['certificates'].values()]
    lower = min(int(c['min_margin_floor_q64']) for c in all_certs)
    upper = max(int(c['max_radius_ceil_q64']) for c in all_certs)
    check(lower > upper and sum(c['events'] for c in all_certs) == 5000)
    summary = dict(min_margin_floor_q64=str(lower), max_radius_ceil_q64=str(upper),
                   global_gap_floor_q64=str(lower-upper),
                   certified=sum(c['proved_by_propagated_bound'] for c in all_certs),
                   flips=sum(c['decision_flips'] for c in all_certs))
    return dict(speakers=out, gate=all(s['passed'] for s in out.values()), frame_bytes=931,
                all_outputs=summary,
                invalid_rejections=guards(kernel), all_horizon_shared_tv_bound=float(BOUND),
                threshold_representation_gap=float(abs(T64-T)), frozen_lock_sha256=LOCK,
                frozen_results_sha256=RESULTS, new_examples=0, adopted=False)


if __name__ == '__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
