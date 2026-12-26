"""Compare the selection gap and the quantization gap for fixed purchases."""

import argparse
import os
from pathlib import Path

import fit
import learn
import media
import numpy as np
import panel
import score
import segments
import torch
from evidence import ce, cluster
from joint import T

from blend_rule import SEEDS, pack
from curves import MENU, costs
from exact_pixel import oracle
from panels import document, offers
from select_rule import save, sha


@torch.no_grad()
def measure(folder, study, legacy, corpus):
    torch.set_num_threads(1)
    old = document("blend/estimates_v1.json")[corpus]
    if corpus == "crema":
        raw, _ = segments.load(study / "bins", "final")
        source = study / "training.npz"
    else:
        raw = media.load(legacy / "rav", panel.GROUPS["diagnostic"])
        source = legacy / "content_panel.npz"
    x = torch.as_tensor(score.features_from_fit(raw, source), dtype=T)
    target = np.tile(raw["frames"][:, [24, 20, 21, 22, 23]], (2, 1, 1, 1, 1))
    combined = []
    persons = []
    events = 0
    largest = 0
    for seed in SEEDS:
        key = f"supervised-{seed}"
        if sha(folder / f"{corpus}-final-{seed}.npz") != old["panels"][str(seed)]:
            raise ValueError("panel changed")
        bank = pack(folder, corpus, "final", seed)
        use = bank["first"] == 2
        if corpus == "crema":
            rec, model = fit.recover(study, "supervised", seed)
        else:
            rec = document("content/score_v1.json")["fits"][key]
            model = learn.restore(
                legacy / "content_fits" / (key + ".pt"),
                "supervised",
                seed,
                rec["weight"],
            )
        if rec["panel"] != sha(source):
            raise ValueError("normalization")
        _, _, pred = score.predictions(model, x)
        p, q = (offers(raw, x, pred, g)[use] for g in (0, 2))
        grades = score.forms(raw, {"x": x}, pred)
        fixed = grades[use, 0][:, [0, 2]]
        _, _, grid = costs(p, q, target[use], fixed)
        np.testing.assert_array_equal(grid, bank["risk"][use])
        best, weights, swept = oracle(p, q, target[use], fixed)
        events += swept
        largest = max(largest, int(weights[:, :, 1].max()))
        table = np.repeat(bank["base"][:, None], 4, axis=1)
        table[use] = np.column_stack(
            (
                grid[:, MENU.index((7, 7))],
                grid[:, MENU.index((7, 8))],
                grid.min(1),
                best,
            )
        )
        if (table[:, 3] > table[:, 2] + 1e-14).any():
            raise ArithmeticError("impossible grid")
        combined.append(table)
        persons.append(bank["actor"])
        print(corpus, seed, len(grid), swept, flush=True)
    y = np.concatenate(combined)
    group = np.concatenate(persons)
    a, b, v, t = ce(cluster(y, group))
    original = old["by_rule"]
    if abs(v - original["oracle"]["ce"]) > 1e-14:
        raise ValueError("different oracle")
    current = original["risk_f_grid"]["ce"]
    return {
        "estimates_sha256": sha(Path("estimates_v1.json")),
        "all_rows": len(group),
        "purchases": old["paid"],
        "threshold_terms_including_unused_amplitudes": events,
        "largest_witness_denominator": largest,
        "fixed_77": a,
        "fixed_78": b,
        "feedback": current,
        "grid_ceiling": v,
        "continuous_ceiling": t,
        "unavailable_grid_gain": v - current,
        "grid_resolution_room": t - v,
        "lost_resolution_share": (t - v) / (t - current),
        "feedback_minus_fixed_77": current - a,
        "feedback_minus_fixed_78": current - b,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("folder", "study", "legacy", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("corpus", choices=("crema", "rav"))
    a = p.parse_args()
    os.umask(0o077)
    save(a.output, measure(a.folder, a.study, a.legacy, a.corpus))
