"""Apply only locked linear heads after withheld suffixes have been projected."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..fit import program as original_program, stamp
from ..samples import check, materialize, roster
from ..scoring import score_heads
from .fit import ARMS, HERE, program
from .panels import Panel, SEED, additional

DRAWS = 10000


def compare(diff, counts):
    sources = diff.mean(axis=(0, 1))
    gain = float(sources.mean())
    n = len(sources)
    wins = int((sources > 0).sum())
    q = np.quantile(counts @ sources / n, [.0125, .025, .975]).tolist()
    return dict(gain=gain, wins=wins, losses=int((sources < 0).sum()), ties=int((sources == 0).sum()),
                lower_0125=q[0], interval_95=q[1:], worst=float(sources.min()),
                by_source=sources.tolist(), passed=gain >= .001 and wins > n/2 and q[0] > 0.)


def evaluate(panel, heads, oracle=None):
    n = len(panel.held)
    arms = list(ARMS)
    if oracle is not None:
        arms.append("identity")
        heads = np.concatenate((heads, oracle[:, :, None]), axis=2)
    brier, hit = score_heads(panel.data, panel.held, heads)
    counts = np.random.default_rng([SEED, 102, n]).multinomial(n, np.full(n, 1/n), size=DRAWS)
    metrics = {}
    for i, name in enumerate(arms):
        score = brier[:, :, i]
        row = dict(brier=float(score.mean()), hit=float(hit[:, :, i].mean()),
                   worst_source=float(score.mean(axis=(0, 1)).max()))
        if i:
            row["versus"] = compare(score - brier[:, :, 0], counts)
        metrics[name] = row
    return dict(sources=n, dialogues=len(panel.data), steps=sum(len(y) for _, y in panel.data.values()),
                calls=sum(int(y.sum()) for _, y in panel.data.values()), metrics=metrics)


def score(repo, folder):
    work = Path(folder)
    frozen = json.loads((HERE/"training.json").read_text())
    previous = json.loads((HERE.parent/"training.json").read_text())
    check(previous["program"] == original_program() and frozen["program"] == program(), "program")
    with np.load(work/"heads.npz", allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    check(stamp(arrays) == frozen["weights"] and list(ARMS) == frozen["arms"], "archive")
    start = perf_counter()
    split = roster(repo)
    check(split.meta == frozen["original"], "train split")
    fixed = materialize(repo, split, held=True)
    others = additional(repo, split, scoring=True)
    check({k: p.meta for k, p in others.items()} == frozen["panels"], "new panels")
    loaded = perf_counter()
    tables, offset = {}, 0
    panels = dict(original=Panel(split.local, split.held, fixed, {}), **others)
    for k, panel in panels.items():
        upper = offset + len(panel.held)
        tables[k] = evaluate(panel, arrays["weights"][:, :, :, offset:upper],
                             arrays["oracle"] if k == "original" else None)
        offset = upper
    check(offset == arrays["weights"].shape[-2], "receivers")
    baseline = json.loads((HERE.parent/"refresh/results.json").read_text())["metrics"]["frozen_profile"]
    drift = max(abs(tables["original"]["metrics"]["nearest2"][k] - baseline[k])
                for k in ("brier", "hit"))
    check(drift < 1e-12, "two-neighbor baseline")
    original = tables["original"]["metrics"]
    gates = dict(shared=all(original[k]["versus"]["passed"] for k in ("shuffled", "no_group")),
                 transfer=all(tables[p]["metrics"]["no_group"]["versus"]["passed"] for p in others))
    done = perf_counter()
    timing = dict(load_s=loaded-start, score_s=done-loaded, fit=json.loads((work/"fit_time.json").read_text()))
    (work/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1) + "\n")
    return dict(weights=frozen["weights"], panels=tables, gates=gates, draws=DRAWS,
                original_two_neighbor_error=drift)


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
