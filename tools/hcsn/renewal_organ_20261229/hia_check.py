"""Seeded cross-check of HIA assembly, integer arithmetic, and the optional ELF.

Run python hia_check.py --native for the three-way test. Without --native only
the source interpreter and the integer oracle run. An absent ELF fails native.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from random import Random
from struct import pack

if __package__:
    from . import hia_q38 as h
else:
    import hia_q38 as h


def oracle(x, rows, r):
    outputs = [divmod(x[i]*a + x[j]*b + d*h.Q + carry, h.S)
               for (i, j, a, b, d), carry in zip(rows, r, strict=True)]
    return tuple(zip(*outputs))


def check(native=True):
    engines = [h.CarryAssembly()]
    if native:
        engines.append(h.CarryNative())
    rng = Random(291238)
    q, s = h.Q, h.S
    tiny = [[i, i, s-(1 << 14), 0, 1 << 14] for i in range(20)]
    trace = sha256()

    def case(x, c, r):
        ref = oracle(x, c, r)
        xb, cb, rb = tuple(x), tuple(map(tuple, c)), tuple(r)
        for engine in engines:
            if engine.step(x, c, r) != ref:
                raise AssertionError(f"mismatch {engine.backend} {engine.calls}")
            if (tuple(x), tuple(map(tuple, c)), tuple(r)) != (xb, cb, rb):
                raise AssertionError("input mutation")
        trace.update(pack("<192q", *xb, *(k for row in cb for k in row), *rb, *ref[0], *ref[1]))
        return ref

    # The upstream three-step smoke trajectory and the cost of dropping carry.
    a, ar = case([0]*32, tiny, [0]*20)
    b, br = case(a + (0,)*12, tiny, ar)
    c, cr = case(b + (0,)*12, tiny, br)
    dropped, _ = case(b + (0,)*12, tiny, [0]*20)
    if (a, b, c, ar, br, cr, dropped) != (
            (1,)*20, (1,)*20, (2,)*20, (0,)*20, (s-16384,)*20, (s-32768,)*20, (1,)*20):
        raise AssertionError("carry regression")

    # Full row budget, alternating ends of the input buffer and maximum carry.
    for row in ([0, 31, s, 0, 0], [31, 0, 0, s, 0], [0, 31, 0, 0, s], [31, 0, 0, 0, 0]):
        case([q]*32, [row]*20, [s-1]*20)

    # Cross-coupled streaming events, control gating (rows change each event).
    x, r = (q//2,)*20, (0,)*20
    for _ in range(512):
        rows = []
        for _ in range(20):
            u, v, w = sorted(rng.randrange(s+1) for _ in range(3))
            rows.append([rng.randrange(32), rng.randrange(32), u, v-u, w-v])
        x, r = case(x + tuple(rng.randrange(q+1) for _ in range(12)), rows, r)

    bad = [([True]+[0]*31, tiny, [0]*20), ([1.0]*32, tiny, [0]*20),
           ([0]*31, tiny, [0]*20), ([q+1]*32, tiny, [0]*20),
           ([-1]*32, tiny, [0]*20), ([0]*32, tiny[:-1], [0]*20),
           ([0]*32, tiny, [0]*19), ([0]*32, tiny, [s]*20)]
    for row in ([0, 0, 1, 0, True], [0, 32, 0, 0, 0], [1, 0, s, 0, 1],
                [0, 0, 0, -1, 0], [0, 0, 0, 0], [0, 0, 0, 0, 1 << 64]):
        bad.append(([0]*32, [row]+tiny[1:], [0]*20))
    for engine in engines:
        before = engine.calls
        for args in bad:
            try:
                engine.step(*args)
            except ValueError:
                continue
            raise AssertionError("invalid input accepted")
        if engine.calls != before:
            raise AssertionError("unexpected native call")
    return {
        "schema": "hepta-research-hia-q38-check-v1",
        "upstream": h.UPSTREAM, "compiler_upstream": h.COMPILER,
        "assembly_sha256": h.ASSEMBLY, "elf_sha256": h.ELF if native else None,
        "source_core_sha256_from_upstream_build": h.CORE,
        "calls_by_backend": {e.backend: e.calls for e in engines},
        "oracle_words_per_backend": engines[0].calls * 40,
        "rejected_before_execution_per_backend": len(bad),
        "random_stream_steps": 512, "seed": 291238,
        "smoke_first_coordinate": [a[0], b[0], c[0]],
        "dropped_carry_last_coordinate": dropped[0],
        "inputs_oracle_trace_sha256": trace.hexdigest(),
        "agreement": True, "native_recompiled": False,
        "scope": "bounded 20-row temporal primitive only",
    }


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--native", action="store_true")
    print(json.dumps(check(parser.parse_args().native), ensure_ascii=False, indent=2))
