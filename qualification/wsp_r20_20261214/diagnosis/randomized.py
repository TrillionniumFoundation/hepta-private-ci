"""Locked follow-up after the shear case. New chart draws, same historical adapters."""
import argparse
import json
from stabilize import HERE, Path, States, T, effective, metrics, np, stabilize


def rotation(x):
    a, b = np.cos(x), np.sin(x)
    return np.array([[a, -b], [b, a]])


def main(folder):
    data = States(folder)
    seed = 19776331
    rng = np.random.default_rng(seed)
    trials = []
    for j in range(80):
        src, dst = ("XY" if j % 2 else "YX")
        base = data.models[src]
        sv = 10 ** rng.uniform(0, 2)
        left, right = rng.uniform(-np.pi, np.pi, 2)
        t = rotation(left) @ np.diag([sv, 1 / sv]) @ rotation(right)
        r = rng.choice([-1, 1]) * 10 ** rng.uniform(-3, 3)
        obj = {"1.A": t @ base["1.A"], "1.B": np.linalg.solve(t.T, base["1.B"].T).T,
               "3.A": r * base["3.A"], "3.B": base["3.B"] / r}
        model, path = data.preview(obj)
        before = max(metrics(effective(model, i), effective(base, i))[0] for i in (1, 3))
        if before > T:
            trials.append(dict(index=j, cond=sv ** 2, before=before, status="invalid_source"))
            continue
        outcome = stabilize(data, model, src, dst)
        trials.append(dict(index=j, cond=sv ** 2, before=before,
                           direct=outcome["tests"][0]["product_error"],
                           exponent=outcome["tests"][-1]["exponent"],
                           final=outcome["tests"][-1]["product_error"],
                           status=outcome["status"]))
    valid = [r for r in trials if r["status"] != "invalid_source"]
    stats = dict(n=len(trials), valid=len(valid), direct_product_pass=sum(r["direct"] <= T for r in valid),
                 final_pass=sum(r["status"] == "candidate" for r in valid))
    result = dict(seed=seed, summary=stats, records=trials, scratch_restores=data.g.restored)
    (HERE / "randomized.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    main(p.parse_args().archive)
