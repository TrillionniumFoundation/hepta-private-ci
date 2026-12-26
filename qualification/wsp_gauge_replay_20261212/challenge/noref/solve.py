"""Weight-only decisions for impaired siblings or a single isolated model."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np


_spec = importlib.util.spec_from_file_location(
    "original_weight_solver", Path(__file__).resolve().parents[1] / "plan" / "solve.py"
)
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)
Model = _base.Model


def relative(values):
    return values / max(float(values.mean()), 1e-12)


def dimensions(model):
    # G is centered, so G G^+ is the projector perpendicular to the all-ones
    # vector. G^+[:, i] has inner product 0.9 with G[i], -0.1 with all others.
    # Thus the reciprocal norm measures distance to the opposite affine hull.
    G = model.signature
    dual = np.linalg.pinv(G, rcond=1e-7)
    height = 1. / np.maximum(np.linalg.norm(dual, axis=0), 1e-12)
    return relative(height), relative(np.linalg.norm(G, axis=1))


def fine_structure(model):
    # Mixed spatial differences of learned input weights make the shared
    # initial structure clearer even if the broad directions have drifted.
    A = model.hidden.reshape(-1, 28, 28)
    D = np.diff(np.diff(A, axis=1), axis=2)
    return _base.normalized(D.reshape(len(A), -1))


def sibling_links(models):
    links = [[] for _ in models]
    fine = [fine_structure(m) for m in models]
    for i, left in enumerate(models):
        for j in range(i):
            right = models[j]
            C = fine[i] @ fine[j].T
            detail = 0.5 * (C.max(axis=1).mean() + C.max(axis=0).mean())
            if detail > 0.60 and _base.hidden_similarity(left, right) > 0.52:
                perm, similarity = _base.match(left, right)
                inverse = np.argsort(perm)
                links[i].append((j, perm, similarity))
                links[j].append((i, inverse, similarity[inverse]))
    return links


def candidate(i, measurements, links):
    height, length = measurements[i]
    if not links[i]:
        k, second = np.argsort(height)[:2]
        clear_gap = height[k] < 0.72 * height[second] and length[k] < 0.80
        if height[k] < 0.54 or (height[k] < 0.62 and clear_gap):
            return int(k)
        return -1

    # Compare each row with the same anonymous class in the sibling models.
    # Prefer small local heights and rows which also lost length compared
    # with their aligned counterparts. Pure disagreement is symmetric.
    peer_height = np.mean([measurements[j][0][perm] for j, perm, _ in links[i]], axis=0)
    peer_length = np.mean([measurements[j][1][perm] for j, perm, _ in links[i]], axis=0)
    cosine = np.mean([sim for _, _, sim in links[i]], axis=0)
    evidence = (
        -np.log(height + 1e-10)
        + 0.55 * np.log(peer_height + 1e-10)
        + 0.40 * np.log((peer_length + 1e-10) / (length + 1e-10))
        + (1. - cosine)
    )
    return int(np.argmax(evidence))


def adjust(model, row, peers):
    # No sibling is assumed healthy as a whole. Each contributes only its
    # matched row, provided that row is not itself flagged.
    if peers:
        goal = np.mean(peers, axis=0)
        error = goal - model.signature[row]
        H = model.hidden
        K = H @ H.T + 0.5 * np.eye(len(H))
        E = np.column_stack((np.ones(len(H)), H.sum(axis=1)))
        raw = np.linalg.solve(K, H @ error)
        B = np.linalg.solve(K, E)
        d = raw - B @ np.linalg.solve(E.T @ B, E.T @ raw)
        cap = 0.12 * np.linalg.norm(model.rows[row])
        delta = d * min(0.18, cap / max(np.linalg.norm(d), 1e-12))
    else:
        # Strengthen the logit contrast with the class mean, leaving the
        # target's existing signature direction intact.
        delta = 0.05 * model.rows[row]

    typical = np.linalg.norm(model.signature, axis=1).mean()
    offset = 2.65 if typical > 5.25 else 2.20
    if not peers:
        offset -= 0.20
    new = model.W[row] + delta / model.scale
    return {"row": int(row), "W": new.tolist(), "c": float(model.c[row] + offset)}


def solve(models):
    models = list(models)
    measurements = [dimensions(m) for m in models]
    links = sibling_links(models)
    rows = [candidate(i, measurements, links) for i in range(len(models))]
    decisions = {}
    for i, (m, row) in enumerate(zip(models, rows)):
        if row < 0:
            decisions[m.name] = {"row": -1, "W": [], "c": None}
            continue
        peers = [
            models[j].signature[perm[row]]
            for j, perm, sim in links[i]
            if perm[row] != rows[j] and sim[row] > 0.25
        ]
        decisions[m.name] = adjust(m, row, peers)
    return decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    decisions = solve(Model(f) for f in sorted(args.input_dir.glob("*.npz")))
    args.output_dir.mkdir(exist_ok=True, parents=True)
    (args.output_dir / "decisions.json").write_text(
        json.dumps(decisions, allow_nan=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
