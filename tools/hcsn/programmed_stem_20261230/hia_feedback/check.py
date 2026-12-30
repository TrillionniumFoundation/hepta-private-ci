"""CPU-only replay of the declared HIA ABI, integer reference, and frozen feedback panel."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
import sys

from posterior import Mixer, Q, S, TAU, q24_output, readout, simplex
from native import Native


HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent


def check(condition):
    if not condition:
        raise AssertionError("HIA feedback conformance failure")


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("invalid argument accepted")


def integer_oracle(masses, probabilities):
    # Independent exact-rational formulation of nearest-simplex projection.
    scaled = [Fraction(Q * v, sum(masses)) for v in masses]
    weights = [round(x) for x in scaled]
    while (difference := Q - sum(weights)) != 0:
        direction = 1 if difference > 0 else -1
        j = max(range(4), key=lambda i: (direction*(scaled[i]-weights[i]), -direction*i))
        weights[j] += direction
    score = sum(w * p for w, p in zip(weights, probabilities))
    return score, max(score - TAU, 0)


def conformance(kernel):
    rng = Random(20261230)
    start = kernel.calls.copy()
    bounds = (Q, Q, 1, S)
    for w in (0, 1, Q//2, Q-1, Q):
        for p in (0, 1, Q//2, Q-1, Q):
            for y in (0, 1):
                for acc in (0, 1, TAU, S-1, S):
                    check(kernel.mass(w, p, y, acc) == w * abs(Q*(1-y)-p) + acc)
    cuts = (0, 1, TAU-1, TAU, TAU+1, S-1, S)
    for x in cuts:
        for tau in cuts:
            check(kernel.gate(x, tau) == max(0, x-tau))
    for score in (*cuts, Q//2, 3*Q//2, S-Q//2):
        check(q24_output(score) == round(Fraction(score, Q)))
    check(q24_output(TAU) == q24_output(TAU+1))
    for _ in range(8192):
        w, p, y, acc = [rng.randint(0, k) for k in bounds]
        check(kernel.mass(w, p, y, acc) == w * abs(Q*(1-y)-p) + acc)
        x, tau = rng.randrange(S+1), rng.randrange(S+1)
        check(kernel.gate(x, tau) == max(0, x-tau))
    rejected = 0
    for f, limits in ((kernel.mass, bounds), (kernel.gate, (S, S))):
        for i, k in enumerate(limits):
            for bad in (-1, k+1, 1<<64, False, 1.0):
                args = [0] * len(limits)
                args[i] = bad
                reject(lambda: f(*args))
                rejected += 1
    for masses in [(1, 1, 1, 1), (3, 3, 3, 1), (3, 3, 3, 3), (1, 0, 1, 1)] + [
            tuple(rng.getrandbits(512) for _ in range(4)) for _ in range(1024)]:
        p = tuple(rng.randint(0, Q) for _ in range(4))
        check(readout(kernel, simplex(masses), p) == integer_oracle(masses, p))
    m = Mixer(kernel)
    reject(lambda: m.reveal(0, 1))
    m.predict(False, [0]*4)
    reject(lambda: m.predict(False, [0]*4))
    reject(lambda: m.reveal(0, 1))
    reject(lambda: m.reveal(1, 0))
    reject(lambda: m.split(True))
    m.reveal(0, 0)
    # A rare expert can lose all its Q24 mass before the sequence reverses.
    challenge = {}
    for exact in (True, False):
        m = Mixer(kernel, wide=exact)
        for t in range(60):
            m.predict(True, (.875, .125, .875, .125))
            m.reveal(t, int(t < 30))
        challenge['wide' if exact else 'renormalized_q24'] = simplex(m.mass)
    check(challenge['wide'] == (Q//4,)*4)
    check(challenge['renormalized_q24'] != challenge['wide'])
    return dict(host_input_rejections=rejected, protocol_rejections=5,
                boundary_and_random_mass=8442, boundary_and_random_gate=8241,
                exact_rational_projection_tests=1028, reversal_60=challenge,
                calls={key: v-start[key] for key, v in kernel.calls.items()})


def replay_episode(kernel, obs, labels, expected, fb, exact):
    check(fb.run_episode(obs, labels)['digest'] == expected['digest'])
    states = [(fb.Editor(), Mixer(kernel, wide=exact), (1,)*4)]
    scores, reset_scores, drifts = [], [], []
    changes = rounded_changes = 0
    max_bits = 0
    zero_terms = 0
    true_zero_terms = 0
    start = kernel.calls.copy()
    trace = sha256()
    for t, signal in enumerate(obs):
        if t == 50:
            parent, root, numerators = states[0]
            snapshot = root.mass
            states = [(parent.split(b), root.split(b), numerators if b else (1,)*4)
                      for b in (True, False)]
        pending = []
        for branch, (host, model, reference) in enumerate(states):
            f64 = host.predict(signal)['inherit']
            same, v = host.outstanding[2:]
            score, excess = model.predict(same, v)
            p = tuple(round(float(a) * Q) for a in v)
            check((score, excess) == integer_oracle(reference, p))
            check((excess > 0) == (10*score > 9*S))
            q24 = q24_output(score)
            check(q24 == round(Fraction(score, Q)))
            rounded_changes += int((10*q24 > 9*Q) != (excess > 0))
            trace.update(json.dumps((t, branch, score, excess)).encode())
            (reset_scores if branch else scores).append(score/S)
            drifts.append(abs(score/S-f64))
            changes += int((excess > 0) != (f64 > .9))
            pending.append((host, model, reference, same, p))
        # Neither branch may observe the label before both predictions have finished.
        label = int(labels[t])
        states = []
        for host, model, reference, same, p in pending:
            host.reveal(t, label)
            model.reveal(t, label)
            if same:
                reference = tuple(n * (x if label else Q-x) for n, x in zip(reference, p))
                if not exact:
                    # Recover the projected weights via four independent basis queries.
                    reference = tuple(integer_oracle(reference, [int(i==j) for i in range(4)])[0]
                                      for j in range(4))
            ratio = Q//4 if exact else (Q//4 if reference == (1,)*4 else 1)
            check(model.mass == tuple(ratio * a for a in reference))
            max_bits = max(max_bits, max(a.bit_length() for a in model.mass))
            zero_terms += simplex(model.mass).count(0)
            true_zero_terms += model.mass.count(0)
            states.append((host, model, reference))
    check(root.mass == snapshot and len(scores) == 100 and len(reset_scores) == 50)
    result = dict(full=fb.measure(scores, labels), tail_inherit=fb.measure(scores[50:], labels[50:]),
                  tail_reset=fb.measure(reset_scores, labels[50:]), predictions=len(drifts),
                  max_abs_score_delta_float=max(drifts), changed_decisions=changes,
                  decision_changes_if_rounded_before_gate=rounded_changes,
                  zero_readout_coordinates=zero_terms, zero_state_coordinates=true_zero_terms,
                  max_numerator_bits=max_bits, trace_sha256=trace.hexdigest(),
                  calls={key: v-start[key] for key, v in kernel.calls.items()})
    inherited = result['tail_inherit']
    result['passed'] = all(inherited['total_nll'] < r['total_nll'] and inherited['cost'] <= r['cost']
                           for r in (result['tail_reset'], expected['tail']['static']))
    if exact:
        # The expert floor is the one specified in the frozen feedback protocol.
        matches = sum(int(x[0]) for x in obs)
        floor_ticks = round(.0001 * Q)
        bound = math.log(4) - matches * (
            math.log1p(-2 / floor_ticks) + math.log1p(-.5 / (.00009999 * Q)))
        best = min(expected['full'][k]['total_nll'] for k in
                   ('static', 'conservative', 'half', 'local'))
        regret = result['full']['total_nll'] - best
        check(regret <= bound + 1e-10)
        result['full_regret_vs_best_unquantized_expert'] = regret
        result['full_regret_upper_bound'] = bound
        result['matched_predictions'] = matches
    return result


def panel(kernel, root, checkpoint):
    sys.path.insert(0, str(ENGINE))
    import feedback as fb
    import numpy as np
    lock = json.loads((ENGINE/'FEEDBACK_LOCK.json').read_text())
    baseline = json.loads((ENGINE/'FEEDBACK_RESULTS.json').read_text())
    check(fb.freeze(root, checkpoint) == lock)
    x, y = fb.read_rows(root, 'test')
    p = fb.load_pen(checkpoint).logits(x)
    bins = [sorted(np.where(y == i)[0].tolist(), key=lambda j: sha256(f"paired-v4:{j}".encode()).digest())
            for i in range(10)]
    samples = fb.fresh.load(root/'v4raw', root/'fsdd'/'FSDD_RECORDING_PINS.json')
    out = {}
    for speaker, (pcm, length, label) in samples.items():
        rows = [bins[(int(d)+(0 if i%2==0 else 1+i//2%9))%10].pop(0) for i,d in enumerate(label)]
        expected = baseline['speakers'][speaker]
        check(sha256(np.array(rows, '>i4').tobytes()).hexdigest() == expected['pen_index_digest'])
        z = fb.transfer.logits(pcm, length)
        obs = [fb.observation(a,b,lock) for a,b in zip(p[rows], z)]
        target = (p[rows].argmax(1)==y[rows]) & (z.argmax(1)==label) & (y[rows]==label)
        out[speaker] = {mode: replay_episode(kernel, obs, target, expected, fb, mode=='wide')
                        for mode in ('wide','renormalized_q24')}
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--panel', nargs=2, metavar=('DATA','PAIRED_NPZ'), type=Path)
    options = parser.parse_args()
    native = Native()
    result = dict(conformance=conformance(native), adopted=False, production_changes=False,
                  independent_new_examples=0)
    if options.panel:
        result['frozen_panel_replay'] = panel(native, *options.panel)
    result['calls'] = native.calls
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
