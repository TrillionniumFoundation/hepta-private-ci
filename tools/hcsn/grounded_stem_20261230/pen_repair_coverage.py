"""After-score diagnostics. No edits, hyperparameter sweeps, or model selection."""
import argparse
import json
from pathlib import Path

import numpy as np

if __package__:
    from . import pen_repair_eval as frozen
else:
    import pen_repair_eval as frozen

m = frozen.model


def coverage(feat, minima, centers, mode, expected, pins, overlap):
    costs = m.dist_to(feat, [r.center for r in centers], mode)
    scores = -(minima @ m.WEIGHT[mode])
    current = scores.copy()
    before = m.decide(scores)
    out = []
    for j in range(m.GENERATIONS+1):
        if j:
            for i in range((j-1)*m.LIMIT, j*m.LIMIT):
                m.apply(current, scores, centers[i], costs[:, i])
        labels = m.decide(current).astype("i1")
        if m.digest(labels.tobytes()) != pins[mode+str(j)]:
            raise ValueError("frozen predictions not reproduced")
        modified = (scores != current).any(axis=1)
        change = labels != before
        out.append(dict(generation=j, changed_scores=int(modified.sum()),
                        changed_choice=int(change.sum()), active_wrong_before=int((modified & (before!=expected)).sum()),
                        active_right_before=int((modified & (before==expected)).sum()),
                        correct_outside_exercise=int(((labels==expected) & ~overlap).sum()),
                        exact_exercise_overlap=int(overlap.sum())))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    frozen.verify()
    report = json.loads((frozen.HERE / "pen_repair_results.json").read_bytes())
    raw = args.archive.read_bytes()
    if m.digest(raw) != report["identity"]["zip_sha256"]:
        raise ValueError("archive pin")
    written = json.loads((frozen.HERE / "pen_repair_weights.json").read_bytes())
    centers = {k: m.decode(b"".join(bytes.fromhex(row["added_hex"]) for row in log))
               for k, log in written["lineages"].items()}
    episodes = sum([m.render(g, 211237) for g in range(m.GENERATIONS)], [])
    if len(set(x for _,x in episodes)) == 0:
        raise ValueError("empty commands")
    practice_inputs = {x for _,x in episodes}
    synth = sum([m.render(g, 873991) for g in range(m.GENERATIONS)], [])
    samples, _, _ = frozen.corpus(raw)
    uji = [(int(y), p) for y,_,_,p in samples]
    results = {}
    for name, rows in (("uji",uji), ("synthetic",synth)):
        expected = np.array([c for c,_ in rows])
        overlap = np.array([p in practice_inputs for _,p in rows])
        f = m.features([p for _,p in rows])
        minima = m.nearest(f)
        results[name] = {k: coverage(f, minima, values, k, expected, report["prediction_hashes"][name],
                                     overlap) for k, values in centers.items()}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
