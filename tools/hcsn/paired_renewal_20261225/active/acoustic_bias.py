"""Speaker and language shifts in the training file. No access to the official test."""

import json
import sys

import torch
from torch.nn import functional as F

from acoustic_cv import encode
from hear_search import load


def diagnose(x, y, s):
    report = []
    for held in sorted(set(s.tolist())):
        other = (s != 11) & (s != held)
        u = x[other]
        v = x[s == held]
        t = y[s == held]
        c = F.one_hot(y[other], 20).float()
        mu = u.mean(0)
        h = F.normalize(u - mu)
        w = torch.linalg.solve(h.T @ h + 3 * torch.eye(h.size(1)), h.T @ c)
        one = F.one_hot(t, 20).float()

        def check(b, w=w, t=t):
            z = F.normalize(b) @ w
            p = z.argmax(1)
            truth = z.gather(1, t[:, None])
            rank = 1 + (z > truth).sum(1)
            confusion = torch.bincount(t * 20 + p, minlength=400).view(20, 20)
            return {
                "correct": int((p == t).sum()),
                "top3": int((rank <= 3).sum()),
                "language": int((p // 10 == t // 10).sum()),
                "digit": int((p % 10 == t % 10).sum()),
                "modal": p.bincount(minlength=20).tolist(),
                "recall": confusion.diag().tolist(),
                "conf": confusion.tolist(),
            }

        eng = (one.T @ v) / one.sum(0).clamp_min(1)[:, None]
        base = (c.T @ u) / c.sum(0)[:, None]
        equal = (eng - base).mean(0)
        report.append(
            {
                "held": int(held),
                "n": len(v),
                "labels": one.sum(0).int().tolist(),
                "direction": float(F.cosine_similarity(eng - base, equal[None]).mean()),
                "shift_length": float(torch.norm(v.mean(0) - mu)),
                "width": float(torch.norm(v - v.mean(0), dim=1).mean()),
                "plain": check(v - mu),
                "whole": check(v - v.mean(0)),
            }
        )
        print(
            held,
            len(v),
            report[-1]["labels"],
            *(round(report[-1][k]["correct"] / len(v), 3) for k in ["plain", "whole"]),
            round(report[-1]["direction"], 3),
            flush=True,
        )
    return report


if __name__ == "__main__":
    torch.set_num_threads(1)
    (x, y, s), test = load(sys.argv[1], False)
    assert test is None
    records = diagnose(encode(x, "roll").flatten(1), y, s)
    print(
        records[-1]["plain"]["modal"],
        records[-1]["plain"]["language"],
        records[-1]["plain"]["top3"],
    )
    print(
        records[-1]["whole"]["modal"],
        records[-1]["whole"]["language"],
        records[-1]["whole"]["top3"],
    )
    print(records[-1]["plain"]["conf"])
    with open("acoustic_bias.json", "w") as f:
        json.dump(records, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")
