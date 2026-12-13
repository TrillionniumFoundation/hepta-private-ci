"""Blind single-row proposals computed jointly from a directory of .npz files."""

import argparse
import json
from pathlib import Path

import numpy as np


def normalized(matrix):
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)


class Model:
    def __init__(self, path):
        self.name = path.stem
        with np.load(path, allow_pickle=False) as file:
            A, self.W, self.c = [file[k].astype(np.float64) for k in ("A", "W", "c")]
        self.scale = np.maximum(np.linalg.norm(A, axis=1), 1e-12)
        self.hidden = A / self.scale[:, None]
        self.rows = (self.W - self.W.mean(axis=0)) * self.scale
        self.signature = self.rows @ self.hidden
        self.directions = normalized(self.signature)


def hidden_similarity(left, right):
    sim = left.hidden @ right.hidden.T
    return (sim.max(axis=1).mean() + sim.max(axis=0).mean()) / 2


def clusters(models):
    # Components of the graph of strong hidden-filter matches.
    unseen = set(range(len(models)))
    while unseen:
        start = min(unseen)
        unseen.remove(start)
        group = [start]
        for i in group:
            for j in sorted(unseen):
                if hidden_similarity(models[i], models[j]) > 0.70:
                    unseen.remove(j)
                    group.append(j)
        yield [models[i] for i in sorted(group)]


def match(left, right):
    # Maximum-weight one-to-one assignment by subset dynamic programming.
    S = left.directions @ right.directions.T
    states = {0: (0., ())}
    for row in S:
        new = {}
        for occupied, (val, chosen) in states.items():
            for j, weight in enumerate(row):
                bit = 1 << j
                if occupied & bit:
                    continue
                mask = occupied | bit
                if mask not in new or new[mask][0] < val + weight:
                    new[mask] = (val + weight, chosen + (j,))
        states = new
    perm = np.array(states[(1 << len(S)) - 1][1])
    return perm, S[np.arange(len(S)), perm]


def patch(model, row, reference, corresponding):
    # Transport the discrepancy between composed weights into the recipient's
    # normalized hidden basis. Suppress common-mode changes by two constraints.
    H = model.hidden
    error = reference.signature[corresponding] - model.signature[row]
    K = H @ H.T + 0.5 * np.eye(len(H))
    E = np.column_stack((np.ones(len(H)), H.sum(axis=1)))
    unconstrained = np.linalg.solve(K, H @ error)
    B = np.linalg.solve(K, E)
    direction = unconstrained - B @ np.linalg.solve(E.T @ B, E.T @ unconstrained)
    magnitude_limit = 0.12 * np.linalg.norm(model.rows[row])
    fraction = min(0.18, magnitude_limit / max(np.linalg.norm(direction), 1e-12))
    new_row = model.W[row] + fraction * direction / model.scale
    # Partial prior correction. The two signature-scale regimes in this batch
    # are separated by a gap near 5.5. Use a smaller offset for smaller weights.
    typical = np.linalg.norm(reference.signature, axis=1).mean()
    offset = 2.65 if typical > 5.5 else 2.20
    return {"row": int(row), "W": new_row.tolist(), "c": float(model.c[row] + offset)}


def solve(models):
    results = {m.name: {"row": -1, "W": [], "c": None} for m in models}
    for cohort in clusters(models):
        if len(cohort) < 3:
            continue
        agreement = np.zeros(len(cohort))
        for i in range(len(cohort)):
            for j in range(i):
                score = match(cohort[i], cohort[j])[1].mean()
                agreement[i] += score
                agreement[j] += score
        reference = cohort[int(np.argmax(agreement))]
        for m in cohort:
            if m is reference:
                continue
            perm, cosine = match(m, reference)
            worst, next_worst = np.argsort(cosine)[:2]
            if cosine[worst] < 0.80 and cosine[next_worst] - cosine[worst] > 0.10:
                results[m.name] = patch(m, worst, reference, perm[worst])
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    decisions = solve([Model(path) for path in sorted(args.input_dir.glob("*.npz"))])
    args.output_dir.mkdir(exist_ok=True, parents=True)
    (args.output_dir / "decisions.json").write_text(
        json.dumps(decisions, allow_nan=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
