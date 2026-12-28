"""Natural-window drift and exact cached invisibility of sections of a real readout."""
import argparse
import json
from transport import HERE, Path, States, effective, metrics, np
from experiment import center, gelu


def natural(data):
    g = data.g
    first = np.unique(g.day)[0]
    base_days = g.day == first
    results = []
    for day in np.unique(g.day)[1:]:
        current = g.day == day
        for signal in ("logits", "q", "adv"):
            X, Y = [data.paths[k][signal] for k in "XY"]
            if signal == "logits":
                X, Y = center(X), center(Y)
            drift = np.linalg.norm(Y[current].mean(0) - Y[base_days].mean(0))
            movement = np.linalg.norm(Y[current].mean(0) - X[current].mean(0))
            distances = {}
            errors = 0
            for true, arr in zip("XY", (X, Y)):
                distances[true] = []
                for ref in (X, Y):
                    distances[true].append(float(np.linalg.norm(arr[current].mean(0) -
                                                                ref[base_days].mean(0))))
                errors += "XY"[int(np.argmin(distances[true]))] != true
            results.append(dict(day_index=int(np.unique(g.day).tolist().index(day)),
                                signal=signal, n=int(current.sum()),
                                natural_drift_to_same_day_revision=float(drift / movement),
                                nearest_origin_misses=errors))
    totals = {}
    for s in ("logits", "q", "adv"):
        part = [r for r in results if r["signal"] == s]
        totals[s] = dict(n_days=len(part),
                         larger_than_revision=sum(r["natural_drift_to_same_day_revision"] > 1
                                                  for r in part),
                         median_ratio=float(np.median([r["natural_drift_to_same_day_revision"]
                                                       for r in part])),
                         unpaired_accuracy=1 - sum(r["nearest_origin_misses"] for r in part)/16)
    return {"summary": totals, "pairs": results}


def invisible(data):
    g = data.g
    h = g.h.copy()
    h[:, :, :4] = gelu(g.s + g.z @ (effective(g.ref, 1) - g.base).T)
    dead = (h == 0).all(axis=(0, 1))
    assert dead.sum() > 0
    out = []
    for tag in ("X", "Y"):
        model = data.models[tag]
        modified = {key: arr.copy() for key, arr in model.items()}
        active = int(np.flatnonzero(dead)[0])
        modified["3.A"][0, active] += 1.
        reloaded, path = data.preview(modified)
        truth = data.paths[tag]
        d = effective(reloaded, 3) - effective(model, 3)
        assert np.count_nonzero(d) == 1 and np.count_nonzero(h @ d.T) == 0
        assert np.array_equal(path["logits"], truth["logits"])
        assert np.array_equal(path["q"], truth["q"])
        assert np.array_equal(path["adv"], truth["adv"])
        synth = np.random.default_rng(171831).standard_normal((257, 7, 768))
        artificial = center(synth @ d[0])
        assert np.max(abs(artificial)) > 0
        out.append(dict(reference=tag, active_edits=int(np.count_nonzero(d)), historical_n=len(h),
                        historical_max_logit_drift=float(np.max(abs(path["logits"] - truth["logits"]))),
                        synthetic_n=len(synth), synthetic_nonzero=int(np.sum(np.any(
                            artificial != 0, axis=1))), effective_relative=metrics(
                                effective(reloaded, 3), effective(model, 3))[0]))
    return dict(exact_zero_channels=int(dead.sum()), readout_features=h.shape[2],
                cases=out)


def singular(data):
    # First four coordinates excluded so the map is independent of the hidden adapter.
    h = data.g.h[:, :, 4:]
    x = (h[:, 1:] - h[:, :1]).reshape(len(h), -1, h.shape[2])
    results = []
    days = np.unique(data.g.day)
    for n in [1, 2, 3, 4, 6, 9]:
        t = data.g.day < days[n] if n < len(days) else np.ones(len(h), dtype=bool)
        a, b = [x[ix].reshape(-1, h.shape[2]) for ix in (t, ~t)]
        _, values, vt = np.linalg.svd(a, full_matrices=True)
        for cutoff in (1e-10, 1e-6):
            rank = int((values > cutoff).sum())
            null = vt[rank:].T
            results.append(dict(days=n, n=len(a), tol=cutoff, rank=rank, residual_dim=null.shape[1],
                                probe_norm=float(np.linalg.norm(a @ null, 2)),
                                later_norm=float(np.linalg.norm(b @ null, 2)) if len(b) else None))
    return results


def main(folder):
    data = States(folder)
    result = dict(drift=natural(data), dormant=invisible(data),
                  relative_rank=singular(data), scratch_restores=data.g.restored)
    (HERE / "observable.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["drift"]["summary"], result["dormant"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    main(p.parse_args().archive)
