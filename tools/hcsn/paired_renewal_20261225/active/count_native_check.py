"""Exercise both native programs with ideal prices, integer prices and actual speech."""

from pathlib import Path
from hashlib import sha256
import tempfile, sys, json
import numpy as np
import torch
from packed_check import invoke
from native_check import build
from count_native_src import N, Q, B, FB, GRID, OFFSET, SIZE, program
from contact_speech import Speech, excess
from cold_contact import K, mean
from quotes import boundary
from stochastic_clock import PERIOD
from vocab_model import timer, digest
from relation_results import read, check
from soft_record import encode, decode


def table():
    packet = read("count_native_table.json")
    check(packet["source"])
    t = np.asarray(packet["table"], dtype="<i8")
    if (
        t.shape != (SIZE,)
        or sha256(t.tobytes()).hexdigest() != packet["digest"]
        or packet["digest"]
        != "a802fa1dc5f75b25edef5fe48e4f33b1e0fb3c3ee657411e8674f03cca460541"
    ):
        raise ValueError("table mismatch")
    return t


def integer(k, t):
    a = k.astype("<i8")
    z = np.pad(a, ((0, 0), (2, 0)))
    v = z[:, 1:-1]
    pair = z[:, :-2] + v
    idx = np.clip(t[a] + t[v + a] - t[v] + t[pair + a] - t[pair], 0, Q)
    scale = 1 << (B - GRID)
    i = OFFSET + idx // scale
    target = t[i] + ((idx % scale) * (t[i + 1] - t[i]) + scale // 2) // scale
    word = 1 << (B - FB)
    return ((target + word // 2) // word).astype("<u2"), target


def floating(k):
    a = torch.from_numpy(k.astype("<i8")).double() / N
    z = torch.nn.functional.pad(a, (2, 0))
    v = z[:, 1:-1]
    pair = z[:, :-2] + v
    j = (mean(a) + mean(v + a) - mean(v) + mean(pair + a) - mean(pair)) / (
        3 * PERIOD * K
    )
    prices = boundary(0.081 + 0.018 * j)
    return (prices * 2**FB).round().numpy().astype("<u2"), prices.numpy()


def smoke(f, g, t):
    rng = np.random.default_rng(59617)
    k = rng.integers(0, N + 1, (16384, 16), dtype="<u2")
    k[:1024] = np.arange(1024)[:, None]
    k[1024:2048, 0:2] = N
    k[1024:2048, 2] = np.arange(1024)
    k[2048:3072, ::2] = 0
    k[2048:3072, 1::2] = N
    p = np.empty_like(k)
    y = np.empty_like(k)
    assert invoke(f, k, t, p) == 0
    ref, fixed = integer(k, t)
    assert np.array_equal(ref, p)
    ideal, raw = floating(k)
    diff = np.abs(fixed - Q * raw)
    assert diff.max() < 6
    for b in (p, ideal):
        y.fill(65535)
        assert invoke(g, b, t, y) == 0 and np.array_equal(y, k)
    refused = 0
    for fn, x in [(f, k), (g, p)]:
        for missing in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
            assert invoke(fn, x, t, y, missing) == 255
            refused += 1
        for j in [0, 15, 16, k.size - 1]:
            b = x.copy()
            b.flat[j] = 65535
            assert invoke(fn, b, t, y) == 255
            refused += 1
    return dict(
        points=k.size,
        peak=float(diff.max()),
        different=int((p != ideal).sum()),
        refused=refused,
    )


def native(f, g, k, t):
    p = np.empty_like(k)
    x = np.empty_like(k)
    info = {}
    with timer(info, "send"):
        assert invoke(f, k, t, p) == 0
    with timer(info, "receive"):
        assert invoke(g, p, t, x) == 0
    assert np.array_equal(x, k)
    with timer(info, "floating"):
        ideal, raw = floating(k)
    with timer(info, "integer"):
        words, ref = integer(k, t)
    assert (
        np.array_equal(p, words)
        and invoke(g, ideal, t, x) == 0
        and np.array_equal(x, k)
    )
    err = float(np.abs(ref - Q * raw).max())
    assert err < 6
    return x, dict(
        points=k.size,
        bytes=p.nbytes,
        different=int((ideal != p).sum()),
        peak=err,
        clock=info,
        wire=sha256(p.tobytes()).hexdigest(),
        ideal=sha256(ideal.tobytes()).hexdigest(),
    )


@torch.no_grad()
def speech(f, g, t, folder, seed):
    old = read(f"crossing_{seed}_cold.json")
    check(old["fixed"]["sources"])
    prior = old["row"]
    packet = torch.load(
        folder / f"grid_{seed}.pt", weights_only=True, map_location="cpu"
    )
    assert {k: digest(v) for k, v in packet["weights"].items()} == prior["weights"]
    with torch.enable_grad():
        m = Speech("cold")
    m.load_state_dict(packet["weights"])
    h = packet["h"]
    y, s = packet["y"], packet["speaker"]
    meta = read("shd_rev_index.json")
    assert h.shape == (2264, 12, 16) and torch.all((h >= 0) & (h <= 1))
    assert np.array_equal(y.numpy(), decode(meta["labels"])) and np.array_equal(
        s.numpy(), decode(meta["people"])
    )
    held = (s == 4) | (s == 5)
    k = (N * h).round().numpy().astype("<u2").reshape(-1, 16)
    out, run = native(f, g, k, t)

    def logits(h):
        x = torch.stack((h - m.r0, excess(h, 0.0) - m.r1), -1)
        return m.head(6 * x.flatten(1))

    def rebuild(q):
        return logits(torch.from_numpy(q.astype("<i8")).reshape(h.shape).double() / N)

    w = logits(h)
    ref = rebuild(k)
    got = rebuild(out)
    assert torch.equal(ref, got)
    live = w.argmax(1)
    current = got.argmax(1)
    assert torch.equal(live, packet["pred"]) and np.array_equal(
        live.numpy(), decode(prior["test"]["prediction"])
    )
    before = live == y
    after = current == y

    def panel(mask):
        return [
            int((q & mask).sum())
            for q in (before, after, before & ~after, ~before & after, live != current)
        ]

    return dict(
        seed=seed,
        drive=digest(h),
        scores=digest(got),
        native=run,
        peak_logit=float((w - ref).abs().max()),
        all=panel(y >= 0),
        held=panel(held),
        prediction=encode(current.numpy().astype("u1")),
    )


def run(assembler, folder):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    t = table()
    programs = ["fire_send", "fire_read"]
    with tempfile.TemporaryDirectory() as tmp:
        compiled = []
        for decoder, name in enumerate(programs):
            out = Path(tmp) / name
            out.mkdir()
            compiled.append(
                build(assembler, out, name + ".hepta", lambda: program(decoder), name)
            )
        f, g = (item[0] for item in compiled)
        trial = smoke(f, g, t)
        rows = [speech(f, g, t, folder, s) for s in (431, 773, 991)]
    files = [
        "NATIVE_COUNT_PLAN.md",
        "count_speech_restore.py",
        "count_native_check.py",
        "count_native_src.py",
        "count_native_table.json",
        "fire_send.hepta",
        "fire_read.hepta",
        "cold_contact.py",
        "contact_speech.py",
        "native_check.py",
        "packed_check.py",
        "shd_rev_index.json",
        *[f"crossing_{s}_cold.json" for s in (431, 773, 991)],
    ]
    return dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in files},
        programs={k: v[1] for k, v in zip(programs, compiled)},
        exercise=trial,
        classification_fields="before after lost gained changed".split(),
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(*map(Path, sys.argv[1:3])), separators=(",", ":"), allow_nan=False
        )
    )
