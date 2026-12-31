"""CPU reference timing on the same input tuples. No I/O in measured sections."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import statistics
import struct
import sys
import time

from route_order import HERE, kernels, require


def helpers(root):
    table = kernels(root)[0]
    decay = table[0][0]
    powers = tuple(3**j for j in range(15))
    packed = dict(one_pole=len(struct.pack('<d', decay)),
                  powers=len(struct.pack('<15i', *powers)),
                  fast=len(struct.pack('<15d', *(v for row in table.values() for v in row))))
    require(packed == {'one_pole': 8, 'powers': 60, 'fast': 120}, 'packed tables')

    def last(x):
        return x[-1] > 0

    def pole(x):
        y = 0.
        for v in x:
            y = decay*y+v
        return y > 0

    def hcsn(x):
        b = a = c = f = .5
        for v in x:
            db, da, g, rb, ra = table[v]
            b, a = db*b+g*a+rb, da*a+ra
            db, da, g, rb, ra = table[-v]
            c, f = db*c+g*f+rb, da*f+ra
        db, _, g, rb, _ = table[0]
        return db*b+g*a+rb > db*c+g*f+rb

    def threshold(x, d):
        k, v = sum(x), x[-1]
        value = k if d >= 2 else 2*v-k if d <= -2 else v
        return value > 0, k

    def reduced_pair(x, d):
        k, v = sum(x), x[-1]
        value = k if d >= 2 else 2*v-k if d <= -2 else v
        return (value or v) > 0, k

    def four(x, d):
        k = j = 0
        for v in x:
            k, j = k+v, v-j
        t, n = 2*x[-1]-k, len(x)
        s = powers[(n+k)//2]-powers[(n-k)//2]
        l = powers[(n+t)//2]-powers[(n-t)//2]
        a = powers[(n+j)//2]-powers[(n-j)//2]
        return powers[max(d, 0)]*s+powers[max(-d, 0)]*l+a+(1 << n)*x[-1] > 0, k

    def mixed(expert):
        def gate(x, d):
            k = sum(x)
            value = k > 0 if d >= 2 else 2*x[-1]-k > 0 if d <= -2 else expert(x)
            return value, k
        return gate

    return ({'last': last, 'one_pole': pole, 'hcsn_prior': hcsn},
            {'threshold': threshold, 'four': four, 'hcsn_gate': mixed(hcsn), 'pole_gate': mixed(pole), 'pair': reduced_pair},
            packed)


def benchmark(root, permuted=False):
    fixed, adaptive, packed = helpers(root)
    batches = [list(product((-1, 1), repeat=n)) for n in (8, 14)]
    require(sum(map(len, batches)) == 16640, 'batch')
    if permuted:
        batches = [[v[(4051*i+157) % len(v)] for i in range(len(v))] for v in batches]
    names = list(fixed)+list(adaptive)
    with (HERE/'route_experts.json').open() as f:
        report = json.load(f)
    expected = report['shuffled_sha256' if permuted else 'prediction_sha256']
    occupation = [0]*7
    for batch in batches:
        d = 0
        for x in batch:
            occupation[d+3] += 1
            d = max(-3, min(3, d+(1 if x[-1]*(sum(x)-x[-1]) > 0 else -1)))
    require(occupation == report['occupancy']['shuffled' if permuted else 'lexical'], 'state exposure')


    def run(key):
        result = bytearray()
        if key in fixed:
            fn = fixed[key]
            for batch in batches:
                for x in batch:
                    result.append(fn(x))
        else:
            fn = adaptive[key]
            for batch in batches:
                d = 0
                for x in batch:
                    answer, k = fn(x, d)
                    result.append(answer)
                    d = max(-3, min(3, d+(1 if x[-1]*(k-x[-1]) > 0 else -1)))
        return result

    # Five measured passes per method, with the order rotated by one each pass.
    check = {k: run(k) for k in names}
    require({k: sha256(v).hexdigest() for k, v in check.items()} == expected, 'V8 parity')
    times = {k: [] for k in names}
    for i in range(5):
        for k in names[i:]+names[:i]:
            start = time.process_time_ns()
            actual = run(k)
            elapsed = time.process_time_ns()-start
            times[k].append(elapsed)
            require(actual == check[k], 'nondeterministic '+k)
    return {'python': sys.version.split()[0], 'platform': platform.platform(),
            'gate_occupancy': occupation, 'clock': 'process_time_ns', 'questions_per_pass': 16640, 'packed_parameter_bytes': packed,
            'warmup': 1, 'repetitions': 5,
            'timings': {k: dict(median_ns=statistics.median(v), minimum_ns=min(v),
                              maximum_ns=max(v), samples_ns=v, prediction_sha256=sha256(check[k]).hexdigest())
                        for k, v in times.items()}}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE.parent)
    args = cli.parse_args()
    print(json.dumps({'lexical': benchmark(args.root), 'shuffled': benchmark(args.root, True)},
                     sort_keys=True))
