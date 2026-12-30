"""Bounded independent rational oracle; this file does not auto-execute.

Derivative references use exact three-point differences of the degree-two
coordinate polynomial, independently of the displayed analytic derivative.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import itertools
import json
import os
import struct
import time
import four_modal_law as K


def reference(probabilities):
    if type(probabilities) is not tuple or len(probabilities) != 4:
        raise ValueError('Four reference probabilities')
    if not all(F(1, 16) <= u <= F(15, 16) for u in probabilities):
        raise ValueError('Reference probability support')
    coeff = {(0, 1): -F(1, 2), (0, 2): -F(1, 16), (0, 3): -F(1, 16),
             (1, 2): -F(1, 16), (1, 3): -F(1, 16), (2, 3): -F(1, 16)}
    masses, bases, zs = [], [], []
    for atom in itertools.product((0, 1), repeat=4):
        base = F(1)
        z = tuple(F(bit)-u for bit, u in zip(atom, probabilities))
        for bit, u in zip(atom, probabilities):
            base *= u if bit else 1-u
        masses.append(base*(1+sum(c*z[i]*z[j] for (i, j), c in coeff.items())))
        bases.append(base)
        zs.append(z)
    return tuple(masses), tuple(bases), tuple(zs), coeff


def input_cases():
    encode = lambda x: struct.pack('<d', x)
    cases = set(itertools.product(tuple(encode(x) for x in (1/16, 1/2, 15/16)), repeat=4))
    near = (int.from_bytes(encode(1/16), 'little')+1).to_bytes(8, 'little')
    cases.add((near,)*4)
    base = (encode(1/8), encode(1/4), encode(1/2), encode(3/4))
    for coordinate in range(4):
        for exponent in range(1019, 1023):
            for mantissa in (1, (1 << 51)-1):
                row = list(base)
                row[coordinate] = ((exponent << 52) | mantissa).to_bytes(8, 'little')
                cases.add(tuple(row))
    return tuple(sorted(cases))


def run(output):
    output = Path(output)
    if output.exists():
        raise ValueError('Create-only output directory')
    output.mkdir(parents=False)
    started = time.monotonic()
    assertions = 0
    cases = input_cases()
    if len(cases) > 114:
        raise ValueError('81+1+32 fixed input-case cap')
    digest = hashlib.sha256()
    complete_bytes = 0
    output_file = output/'EXACT_FOUR_MODAL_CASES.jsonl'

    def check(condition, label):
        nonlocal assertions
        assertions += 1
        if not condition:
            raise AssertionError(label)

    with output_file.open('xb') as stream:
        for case, words in enumerate(cases):
            if time.monotonic()-started >= 120:
                raise TimeoutError('Full functional work wall cap')
            law = K.from_words(words)
            u = tuple(F.from_float(struct.unpack('<d', w)[0]) for w in words)
            masses, bases, centered, coefficients = reference(u)
            check(tuple(F(m, K.M) for m in law.grid) == u, 'Four original-word decodings')
            check(tuple(F(w, K.DENOMINATOR) for w in law.weights) == masses, 'Independent centered-product law')
            check(sum(masses) == 1 and min(masses) >= F(1171, 268435456), 'Total and full positive support')
            for j in range(4):
                check(sum(p for atom, p in zip(K.ATOMS, masses) if atom[j]) == u[j], 'Single-coordinate marginal')
            for (i, j), coefficient in coefficients.items():
                actual = tuple(sum(p for atom, p in zip(K.ATOMS, masses) if (atom[i], atom[j]) == pair)
                               for pair in itertools.product((0, 1), repeat=2))
                c = coefficient*u[i]*(1-u[i])*u[j]*(1-u[j])
                expected = ((1-u[i])*(1-u[j])+c, (1-u[i])*u[j]-c,
                            u[i]*(1-u[j])-c, u[i]*u[j]+c)
                check(actual == expected, 'Whole exact pair marginal')
            delta = F(1, 1 << 60)
            derivative_rows = []
            for j in range(4):
                direction = 1 if u[j] == F(1, 16) else -1 if u[j] == F(15, 16) else 0
                if direction:
                    first, second = list(u), list(u)
                    first[j] += direction*delta
                    second[j] += direction*2*delta
                    p1 = reference(tuple(first))[0]
                    p2 = reference(tuple(second))[0]
                    independent = tuple(direction*(-3*p0+4*a-b)/(2*delta)
                                        for p0, a, b in zip(masses, p1, p2))
                else:
                    left, right = list(u), list(u)
                    left[j] -= delta
                    right[j] += delta
                    pl = reference(tuple(left))[0]
                    pr = reference(tuple(right))[0]
                    independent = tuple((b-a)/(2*delta) for a, b in zip(pl, pr))
                derived = []
                for p, base, z in zip(masses, bases, centered):
                    dq = -sum(coefficient*z[b if a == j else a]
                              for (a, b), coefficient in coefficients.items() if j in (a, b))
                    derived.append(p*z[j]/(u[j]*(1-u[j]))+base*dq)
                derived = tuple(derived)
                check(derived == independent, 'Analytic derivative versus exact quadratic difference')
                check(sum(derived) == 0, 'Derivative of total mass')
                for k in range(4):
                    check(sum(d for atom, d in zip(K.ATOMS, derived) if atom[k]) == int(j == k),
                          'Derivative of each original marginal')
                derivative_rows.append(tuple(str(x) for x in derived))
            thresholds = tuple(sum(law.weights[:i]) for i in range(1, 16))
            points = {0, K.DENOMINATOR-1}
            for threshold in thresholds:
                points.update((threshold-1, threshold, threshold+1))
            classified = []
            for integer in sorted(points):
                expected = sum(integer >= t for t in thresholds)
                check(K.classify_uniform340(law, integer) == expected, 'Exact threshold boundary')
                words_r = K.limbs384(integer)
                check(K.classify_six_words(law, words_r) == expected, 'Six-word classification')
                high = words_r[:-1]+(words_r[-1] | (((1 << 44)-1) << 20),)
                check(K.classify_six_words(law, high) == expected, 'All 44 discarded high bits')
                classified.append({'R': str(integer), 'atom': expected})
            record = {'case': case, 'law': K.descriptor(law), 'exact_derivative_rows': derivative_rows,
                      'boundary_classifications': classified}
            raw = (json.dumps(record, sort_keys=True, separators=(',', ':'))+'\n').encode()
            if len(raw) > 32768 or complete_bytes+len(raw) > 114*32768:
                raise ValueError('Full 3,735,552-byte output cap; preserve complete prior prefix')
            stream.write(raw)
            digest.update(raw)
            complete_bytes += len(raw)
        stream.flush()
        os.fsync(stream.fileno())

    near = (int.from_bytes(struct.pack('<d', 1/16), 'little')+1).to_bytes(8, 'little')
    worst = K.from_words((near,)*4)
    check(all(w & 1 for w in worst.weights), 'All 16 worst-case weights odd')
    check(all(F(w, K.DENOMINATOR).denominator == K.DENOMINATOR for w in worst.weights),
          'Worst-case minimal denominator 2^340')
    rejected = []
    for raw in (b'', b'\x00'*7, b'\x00'*9)+tuple(struct.pack('<d', v) for v in
             (0.0, -0.0, -1.0, 1.0, float('inf'), -float('inf'), float('nan'))):
        try:
            K.decode_word(raw)
        except ValueError:
            rejected.append(raw.hex())
        else:
            raise AssertionError('Invalid word accepted')
    for bad in (-1, K.DENOMINATOR, True, 0.0):
        try:
            K.classify_uniform340(worst, bad)
        except ValueError:
            assertions += 1
        else:
            raise AssertionError('Invalid random input accepted')
    for left, right in (((-1, 0, 0, 0, 0, 1), (0, 0, 0, 0, 0, 0)),
                        ((0, 0, 0, 0, 0, 0), (True, 0, 0, 0, 0, 1))):
        try:
            K.less384(left, right)
        except ValueError:
            assertions += 1
        else:
            raise AssertionError('Unvisited invalid lower limb accepted')
    check(output_file.stat().st_size == complete_bytes
          and hashlib.sha256(output_file.read_bytes()).hexdigest() == digest.hexdigest(), 'Full case readback')
    report = {'schema': 'ndu.four-modal-joint-law.functional-result.v1', 'passed': True,
              'full_cases': len(cases), 'exact_assertions': assertions,
              'complete_cases': {'bytes': complete_bytes, 'sha256': digest.hexdigest()},
              'invalid_words_rejected': rejected, 'worst_case': K.descriptor(worst),
              'wall_seconds': time.monotonic()-started, 'new_random_draws': 0,
              'model_native_codec_target_calls': 0, 'HIA_execution': False,
              'four_modal_training_execution': False, 'global_W_optimality_claim': False}
    raw = (json.dumps(report, sort_keys=True, indent=2)+'\n').encode()
    with (output/'RESULT.json').open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return report
