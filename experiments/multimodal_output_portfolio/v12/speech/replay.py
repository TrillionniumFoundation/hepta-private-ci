"""Fixed-quota speech revision with a separate recognizer for settlement.

Run in v12/speech with python3 -B replay.py. Use --source PATH to point to
an independent checkout of v11/open. Never synthesizes audio or invokes ASR.
"""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[1] / "v11" / "open"
SIZE = 10
K = 5


def load(source):
    for record in (HERE / "inputs.sha256").read_text().splitlines():
        digest, name = record.split("  ")
        if sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"unrecognized V11 replay input {name}")
    sys.path[:0] = [str(source / "fresh"), str(source)]
    # Read older results with the older year vocabulary first. Importing
    # fresh/check.py then extends the shared slot dictionary in situ.
    import score
    import slots

    old_year = score.read("template")[0][:, score.BOTH]
    old_place = score.read("location")[0][:, score.BOTH]
    old_aac = np.array([slots.parse(r, v[2]) for r, v in zip(
        score.PANEL, score.records("template_aac.jsonl"), strict=True)], int)
    old = dict(year=int(old_year.sum()), place=int(old_place.sum()),
               aac_date_pass=int(old_aac[:, 2].sum()))
    import check

    inputs = check.PANEL
    if len(inputs) != 60 or [r["id"] for r in inputs] != list(range(60)):
        raise ValueError("row order")
    if {r["place"] for r in inputs} & {r["place"] for r in score.PANEL}:
        raise ValueError("overlap")
    year = np.array([r["years"][0] for r in inputs])
    tracks = check.records("year_media.jsonl")
    signals = {key: np.array([slots.parse(r, v[key]) for r, v in
                              zip(inputs, tracks, strict=True)], int)
               for key in ("same_wav", "aac")}
    # Reuse V11's content hashes and five-slot checks. Its primary pass
    # includes Whisper on the WAV, not either PocketSphinx observation.
    index = check.KEYS.index("primary")
    hits = [check.summarize(arm)[0][:, index] for arm in check.ARMS]
    return old, year, signals, hits


def allocate(scores, k=K, stable=False):
    """Marginal swap probabilities for a without-replacement subset per block."""
    x = np.array(scores, dtype=float)
    if (x.ndim != 1 or x.size == 0 or x.size % SIZE or not np.isfinite(x).all()
            or type(k) is not int or not 0 <= k <= SIZE):
        raise ValueError("invalid block or quota")
    if not k:
        return np.zeros_like(x)
    blocks = x.reshape(-1, SIZE)
    if stable:
        order = np.argsort(-blocks, kind="stable", axis=1)
        return (np.argsort(order, axis=1) < k).astype(float).ravel()
    cut = np.sort(blocks, axis=1)[:, -k, None]
    sure, tied = blocks > cut, blocks == cut
    share = (k - sure.sum(axis=1)) / tied.sum(axis=1)
    return (sure + tied * share[:, None]).ravel()


def features(year, first):
    """Only public inputs and year-first feedback. No alternative or settlement."""
    out = {"random": np.zeros(len(year)), "suffix7": (year % 10 == 7).astype(int)}
    for stream, bits in first.items():
        date = bits[:, 2]
        # The two semantic fields are informative only if their errors can
        # be fixed without spoiling the dates. This rule is exploratory.
        semantic = 2 - bits[:, 0] - bits[:, 3]
        out[stream + "_failures"] = 5 - bits.sum(1)
        out[stream + "_date"] = date
        out[stream + "_date_semantic"] = 3 * date + semantic
    return out


def window_value(year, signal):
    """Leave one whole ten-request block out. Fit one value per start year."""
    g = np.arange(len(year)) // SIZE
    out = []
    for block, date in zip(g, year, strict=True):
        others = signal[(g != block) & (year == date)]
        if not others.size:
            raise ValueError("unsupported year")
        out.append(others.mean())
    return np.array(out)


def ce(p):
    return np.log1p(np.expm1(3.0) * (1.0 - p)) / 3.0


def contrast(a, b, resample):
    def means(v):
        return v.reshape(-1, SIZE).mean(axis=1)[resample].mean(axis=1)
    x, y = means(a), means(b)
    return dict(rate_diff=float((a-b).mean()),
                rate_interval=np.quantile(x-y, [.025, .975]).tolist(),
                ce_diff=float(ce(a.mean())-ce(b.mean())),
                ce_interval=np.quantile(ce(x)-ce(y), [.025, .975]).tolist())


def joint_moments(scores, base, alt, k=K):
    """Exhaust all tied optimal subsets. One draw here is an entire block."""
    candidates = np.array(list(combinations(range(SIZE), k)), dtype=int)
    moments = []
    for x, a, b in zip(*(v.reshape(-1, SIZE) for v in (scores, base, alt)), strict=True):
        # Use the score threshold to avoid equality tests between floating sums.
        threshold = np.sort(x)[-k] if k else np.inf
        above = (x > threshold).sum()
        selected = ((x[candidates] >= threshold).all(axis=1)
                    & ((x[candidates] > threshold).sum(axis=1) == above))
        hits = a.sum() + (b-a)[candidates[selected]].sum(axis=1)
        moments.append(np.exp(3 * (1 - hits / SIZE)).mean())
    return np.array(moments)


def score_plans(year, first, base, alt):
    delta = alt-base
    scores = features(year, first)
    scores["window_fit"] = window_value(year, delta)
    scores["date_proxy"] = window_value(year, first["same_wav"][:, 2])
    if not np.array_equal(scores["date_proxy"], scores["same_wav_date"]):
        raise ValueError("proxy no longer identical")
    scores["oracle"] = delta
    policy = {name: allocate(s) for name, s in scores.items()}
    q = {name: base + p*delta for name, p in policy.items()}
    q["unchanged"] = base
    q["all_place"] = alt
    by_policy = {name: dict(expected=float(v.sum()), ce=float(ce(v.mean())),
                            gains_by_block=(v-base).reshape(-1, SIZE).sum(1).tolist())
                 for name, v in q.items()}
    for name, s in scores.items():
        by_policy[name]["batch_ce"] = float(np.log(joint_moments(s, base, alt).mean()) / 3)
    for name in ("unchanged", "all_place"):
        by_policy[name]["batch_ce"] = float(
            np.log(np.exp(3 * (1 - q[name].reshape(-1, SIZE).mean(1))).mean()) / 3)
    stable = {name: int((base + allocate(s, stable=True)*delta).sum())
              for name, s in scores.items() if name != "random"}
    # Six complete blocks, all 6**6 ordered bootstrap samples. These are
    # descriptive, conditional on the fitted rules and the recorded outcomes.
    resample = np.indices((6,)*6).reshape(6, -1).T
    comparisons = {name: {other: contrast(q[name], q[other], resample)
                           for other in ("suffix7", "random", "unchanged") if name != other}
                   for name in ("same_wav_date", "same_wav_date_semantic",
                                "same_wav_failures", "aac_date", "suffix7")}
    return dict(uniform_tie=by_policy, stable_tie=stable, paired=comparisons)


def frontier(year, base, alt):
    """Perfect-information bounds versus a post-hoc input-only policy class."""
    windows = np.unique(year)
    if not (len(windows) == SIZE and np.all(year.reshape(-1, SIZE) == windows)):
        raise ValueError("calendar composition")
    d = alt - base
    gains = {int(y): int(d[year == y].sum()) for y in windows}
    order = sorted(gains, key=lambda y: -gains[y])
    rows = []
    matrix = np.stack([d[year == y] for y in windows], axis=1)
    baseline = base.reshape(-1, SIZE).sum(axis=1)
    for k in range(SIZE + 1):
        simple = int(base.sum() + sum(gains[y] for y in order[:k]))
        perfect = int((base + allocate(d, k, stable=True)*d).sum())
        subsets = np.array(list(combinations(range(SIZE), k)), dtype=int)
        # One common calendar subset across blocks, versus free blockwise choice.
        hits = baseline[:, None] + matrix[:, subsets].sum(axis=2)
        if hits.sum(axis=0).max() != simple or hits.max(axis=1).sum() != perfect:
            raise ArithmeticError("frontier mismatch")
        batch_ce = np.log(np.exp(3 * (1 - hits / SIZE)).mean(axis=0)) / 3
        full_ce = np.log(joint_moments(d, base, alt, k).mean()) / 3
        rows.append(dict(k=k, date_best=simple, oracle=perfect,
                         date_batch_ce=float(batch_ce.min()), oracle_batch_ce=float(full_ce),
                         gap_ce=float(ce(simple/len(d)) - ce(perfect/len(d)))))
    return dict(year_gains=gains, ranked_start_years=order, budgets=rows)


def run(root):
    old, year, first, (base, alt) = load(root)
    rates = {stream: {int(y): int(bits[year == y, 2].sum()) for y in np.unique(year)}
             for stream, bits in first.items()}
    by_signal = {}
    for stream, bits in first.items():
        cells = []
        for status in (0, 1):
            ix = bits[:, 2] == status
            d = (alt - base)[ix]
            cells.append(dict(passed=bool(status), n=int(ix.sum()), year=int(base[ix].sum()),
                              place=int(alt[ix].sum()), gain=int((d>0).sum()), loss=int((d<0).sum())))
        by_signal[stream] = cells
    return dict(older_panel=old, date_slot_passes_per_six=rates, by_signal=by_signal,
                evaluation=score_plans(year, first, base, alt),
                retrospective_ceiling=frontier(year, base, alt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT)
    print(json.dumps(run(parser.parse_args().source.resolve()), indent=2, allow_nan=False))
