"""Differential tests of the entire byte ABI, including failure atomicity."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from random import Random
from struct import pack
import sys
from time import perf_counter_ns

from native_entry import WordMachine, IMAGE
from native_reference import WordFrame, start_weights, host, finite_differences


def check(ok, message):
    if not ok:
        raise ValueError(message)


def valid_frames():
    r = Random(5282801)
    for i in range(192):
        v = r.choice([2, 3, 4, 5, 7, 8, 9, 16, 21, 32, 64])
        d = r.choice([1, 2, 3, 4, 7, 8, 11, 16])
        n = r.randrange(21)
        steps = r.randrange(17)
        examples = tuple((r.randrange(v), r.randrange(v)) for _ in range(n))
        w = start_weights(v, d, r)
        yield "random", WordFrame(v, d, w, examples, steps, r.randrange(v))
    for w in [(0., -0., 0., -0.), (4., -4., 4., -4.),
              (1., 1., -2., -1.), (-4., 2., 4., 2.)]:
        yield "order", WordFrame(2,1,w,(),32,1)
    for scale in [5e-324, 2.**-1022, 2.**-650, 2.**-450, 2.**-54, 0.125]:
        w = (scale, -scale, -1., 1., 0., scale, -scale, -0.)
        yield "tiny", WordFrame(2,2,w,((0,1), (1,0))*5,7)
    yield "max_symbols", WordFrame(64,16,(0.,)*2048,(),1024,63)
    yield "max_rows", WordFrame(2,1,(0.,)*4,((1,0),)*65536,1,1)


def suite(machine=None):
    begin = perf_counter_ns()
    stream = sha256()
    cases = Counter()
    codes = Counter()
    split = 0

    def invoke(group, f, want):
        nonlocal split
        truth = host(f)
        check(truth[0] == want, (group, want, truth[0]))
        row = f.input()
        stream.update(pack("<QQ", len(row), truth[0]) + row + (truth[1] or b""))
        if machine:
            check(machine(f) == truth, ("mismatch", group, cases[group]))
            n, m = f.capacities()
            check(machine.invoke(row, n+9, m+15, n) == truth, "extra room")
        if not want and f.lessons:
            at = len(f.lessons)//2
            left = replace(f, lessons=f.lessons[:at], steps=0)
            run = machine or host
            code, state = run(left)
            check(code == 0, "cut")
            weights, tokens = left.parse(state)
            check(not tokens, "empty output")
            right = replace(f, weights=weights, lessons=f.lessons[at:])
            check(run(right) == truth, "cut mismatch")
            split += 1
        cases[group] += 1
        codes[want] += 1

    for label, f in valid_frames():
        invoke(label, f, 0)
    base = WordFrame(2,1,(1.,-1.,0.,0.),((1,0), (1,1)),1)
    for field, xs in dict(v=(0,1,65,2**64-1), d=(0,17,2**64-1),
                          start=(2,2**64-1), steps=(1025,)).items():
        for x in xs:
            f = replace(base, **{field:x})
            check(host(f) == (2,None), "header oracle")
            if machine:
                check(machine.invoke(f.input(), 96, 128) == (2,None), "header")
            codes[2] += 1
            cases["header"] += 1
    for bad in [float("inf"), float("-inf"), float("nan"), 4.000000000000001, -5.]:
        invoke("weight", replace(base, weights=base.weights[:3]+(bad,)), 2)
    for pair in [(2,0),(0,2),(2**64-1,1),(1,2**64-1)]:
        invoke("late", replace(base, lessons=base.lessons+(pair,)), 2)
    invoke("too_many", replace(base, lessons=((0,1),)*65537), 2)
    invoke("work_cap", WordFrame(64,16,(0.,)*2048,((0,1),)*2049), 1)
    invoke("update_range", WordFrame(2,16,(4.,)*64,((0,1),)), 3)
    # Only the latent update crosses the accepted range.
    invoke("latent_range", WordFrame(2,1,(4.,1.,0.125,0.),((0,0),)), 3)
    raw = base.input()
    n, m = base.capacities()
    malformed = [(raw[:l], n, m) for l in range(len(raw))]
    malformed += [(raw + b"\x00", n, m), (raw, 0, m), (raw, n, 0),
                  (raw, n-1, m), (raw, n, m-1)]
    for row, a, b in malformed:
        if machine:
            check(machine.invoke(row,a,b) == (1,None), "shape")
        cases["shape"] += 1
        codes[1] += 1
    return dict(image=IMAGE if machine else None, cases=dict(cases), codes=dict(codes),
                split=split, frame_digest=stream.hexdigest(), gradients=finite_differences(),
                elapsed_ns=perf_counter_ns()-begin)


if __name__ == "__main__":
    print(json.dumps(suite(WordMachine(sys.argv[1]) if len(sys.argv)>1 else None), sort_keys=True))
