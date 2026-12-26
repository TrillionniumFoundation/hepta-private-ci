"""Price every ordered 10-bit pair. Run native HIA decoding and relation scoring."""

from pathlib import Path
import json, sys, tempfile
import hashlib
from time import process_time, perf_counter
import numpy as np
import torch
from mpmath import iv
from rate_bounds import I, Jet, barrier
from compact_src import N, F, ORIGIN, SPAN, generate
from compact_table import propose
from native_check import build
from relation_hia_src import make, LABELS
from relation_hia_check import problem, predict, reference
from relation_data import Corpus, sha
from phase_words import lookup
from pair_clock import source, final
from packed_check import invoke
from vocab_model import timer


def fingerprint(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def pack(prices):
    q = (prices * 2**F).round().long() - ORIGIN
    assert 0 <= int(q.min()) <= int(q.max()) < SPAN
    return q.numpy().astype("<u2")


def collision(x, bits):
    i, j = divmod(int(x), N + 1)
    a = iv.pi * (I(1) / 6 + I(i) / (2 * N))
    b = iv.pi * (I(1) / 6 + I(j) / (2 * N)) / 2
    d = I(".85") / (12 * iv.pi) * (-iv.sin(a) + 2 * iv.sin(b) + 4 * iv.sin(a + b))
    s = -I(2) / 3 + I(i + j) / (8 * N)
    code = []
    for p in (s + d, s - d):
        quote = barrier(Jet(I(".09") + I(".009") * p)).x * 2**bits
        k = round(float(quote.a))
        assert abs(quote - k) < I(".5")
        code.append(k)
    return code


def verify_collisions(prices):
    records = []
    for bits in range(1, F):
        q = (prices * 2**bits).round().long().numpy()
        key = q[:, 0] * 2 ** (bits + 1) + q[:, 1]
        order = key.argsort(kind="stable")
        match = np.flatnonzero(np.diff(key[order]) == 0)
        if not len(match):
            raise ValueError(bits)
        k = match[0]
        a, b = map(int, order[k : k + 2])
        words = collision(a, bits)
        assert a != b and words == collision(b, bits)
        records.append([bits, a, b, *words])
    return records


def grid(f, table):
    clock = {}
    with timer(clock, "source"):
        p = torch.linspace(1 / 6, 2 / 3, N + 1, dtype=torch.float64)
        r, u, err = source(p, p)
    with timer(clock, "price"):
        all_ids = torch.arange((N + 1) ** 2)
        prices = torch.cat(
            [
                final(torch.stack((r[x // (N + 1), 0], r[x % (N + 1), 1]), 1))[0]
                for x in all_ids.split(16384)
            ]
        )
        codes = pack(prices)
    with timer(clock, "decode"):
        y = np.empty(len(codes), dtype="<i8")
        for offset in range(0, len(codes), 65536):
            sl = slice(offset, offset + 65536)
            if invoke(f, codes[sl], table, y[sl]):
                raise ArithmeticError(("reject", offset))
    np.testing.assert_array_equal(y, all_ids.numpy())
    with timer(clock, "collisions"):
        records = verify_collisions(prices)
    assert np.unique(codes.view("<u4")).size == len(codes)
    bad = np.zeros(1, dtype="<i8")
    rejected = 0
    for s in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
        assert invoke(f, codes[:1], table, bad, s) == 255
        rejected += 1
    for pair in [[0, 0], [SPAN - 1, SPAN - 1], [0, SPAN], [65535, 123], [123, 65535]]:
        assert invoke(f, np.array(pair, dtype="<u2"), table, bad) == 255
        rejected += 1
    return (
        codes,
        r,
        dict(
            count=len(codes),
            input_bytes=codes.nbytes,
            speed_error=err,
            minimum=int(codes.min()),
            maximum=int(codes.max()),
            hash=fingerprint(codes),
            decoded=fingerprint(y),
            negative=rejected,
            collisions=records,
            clocks=clock,
        ),
    )


def score(c, mode, programs, codes, rates, table, book):
    decode, score = programs
    clock = {}
    with timer(clock, "setup"):
        ids, n, seen, model, normal, keys, full, _ = problem(c, mode, book)
        _, ref = reference(ids, model, keys, full)
    with timer(clock, "offsets"):
        ends = np.cumsum([len(v) for v in ids])
        starts = np.r_[0, ends[:-1]]
        current = np.concatenate(ids)
        prev = np.roll(current, 1)
        prev[starts] = 0
    with timer(clock, "cached_price"):
        sent = codes[(N + 1) * prev + current]
    with timer(clock, "direct_price"):
        pair = torch.stack((rates[prev, 0], rates[current, 1]), 1)
        physical = pack(final(pair)[0])
        assert np.array_equal(physical, sent)
    packet = np.empty(len(sent), dtype="<i8")
    outputs = [np.empty(len(v) + LABELS, dtype="<i8") for v in ids]

    def measure(physical):
        start, wall = process_time(), perf_counter()
        if physical:
            if invoke(decode, sent, table, packet):
                raise ValueError("decode")
            old, cur = np.divmod(packet, N + 1)
            if (old[starts] != 0).any() or (cur == 0).any():
                raise ValueError("start")
            contiguous = old == np.roll(cur, 1)
            contiguous[starts] = True
            if not contiguous.all():
                raise ValueError("history")
        else:
            cur = current
        for a, b, y in zip(starts, ends, outputs, strict=True):
            if invoke(score, cur[a:b], model, y):
                raise ValueError("score")
        times = [process_time() - start, perf_counter() - wall]
        np.testing.assert_array_equal(
            np.concatenate([v[LABELS:] for v in outputs]), current
        )
        result = np.stack([v[:LABELS] for v in outputs])
        np.testing.assert_array_equal(result, ref)
        assert np.array_equal(predict(result), predict(normal))
        return times

    times = []
    for j in range(6):
        rec = {}
        for v in [j % 2 == 0, j % 2 != 0]:
            rec["compact" if v else "direct"] = measure(v)
        if j > 0:
            times.append(rec)
    stats = c.measure(c.route(predict(ref[n:])), seen)
    gold = json.loads(Path("relation_hia_check.json").read_text())["modes"][mode]
    assert stats == gold["actual"] and fingerprint(ref) == gold["scores_sha256"]
    return dict(
        tokens=len(sent),
        bytes=sent.nbytes,
        groups=len(ids),
        score_sha256=fingerprint(ref),
        strict=stats["test"]["both"],
        clocks=clock,
        pairs=times,
    )


def run(assembler, small, path):
    torch.set_num_threads(1)
    clock = {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "id").mkdir()
        with timer(clock, "build"):
            f, a = build(assembler, folder, "quotepair.hepta", generate, "quotepair")
            g, b = build(
                assembler,
                folder / "id",
                "routeids.hepta",
                lambda: make(False),
                "routeids",
            )
        with timer(clock, "table"):
            table = propose()
            assert (
                fingerprint(table)
                == json.loads(Path("compact_table.json").read_text())["table"]
            )
        codes, r, record = grid(f, table)
        print("grid", record["count"], file=sys.stderr, flush=True)
        c = Corpus(small, path)
        ready, _ = lookup()
        tests = {
            k: score(c, k, (f, g), codes, r, table, ready) for k in ["full", "half"]
        }
    files = [
        "compact_src.py",
        "quotepair.hepta",
        "compact_check.py",
        "compact_table.py",
        "compact_table.json",
        "native_check.py",
        "relation_hia_check.py",
        "relation_hia_check.json",
        "routeids.hepta",
        "pair_clock.py",
    ]
    return dict(
        sources={k: sha(k) for k in files},
        programs=[a, b],
        clock=clock,
        grid=record,
        models=tests,
    )


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=1, allow_nan=False))
