"""Training-label corrections on fixed supports of the 1,024-site controller."""
import argparse
from fractions import Fraction as Q
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve, hadamard

from distributed.fit import N, LAMBDA
from entropy.study import features
from flow.paired import load
from onset.margin import RATE, ERR, rounded
from graded.refine import decimal


ROOT = Path(__file__).resolve().parent
FILE = ROOT/"sparse_edit.json"
TASKS = ("av", "har", "digits")
DIMS = (101, 169, 65)
MODES = ("full", "tight", "square", "half")
SEED = 13
CHARGE_ERR = Q(json.loads((ROOT/"restart_bound.json").read_text())["quantized"]["charge_error"])
SEAM = Q("1e-5")


def layout(d):
    """Construct prespecified support matrices and check exact dyadic identities."""
    m = 1 << (d-1).bit_length()
    k = m//2
    assert k < d < m <= N and N == 1024 and LAMBDA == .001
    h = hadamard(N, dtype=float)[:d]/32
    np.testing.assert_array_equal(h@h.T, np.eye(d))
    np.testing.assert_array_equal(h[:, :m]@h[:, :m].T, (m/N)*np.eye(d))
    np.testing.assert_array_equal(h[k:, :k], h[:d-k, :k])
    np.testing.assert_array_equal(h, np.tile(h[:, :m], (1, N//m)))
    indices = np.arange(d, dtype=np.int64)
    np.testing.assert_array_equal(np.unique(indices[:,None] ^ indices), np.arange(m))
    a = h[:, :d]
    # Exact block recurrence for the principal Sylvester matrix before scaling.
    dims = []
    j = d
    while j & (j-1):
        p = 1 << (j.bit_length()-1)
        t = j-p
        np.testing.assert_array_equal(h[p:j, p:j], -h[:t, :t])
        np.testing.assert_array_equal(h[:p, p:j], h[:p, :t])
        np.testing.assert_array_equal(h[p:j, :p], h[:t, :p])
        dims.append([j, p, t])
        j = t
    np.testing.assert_array_equal(h[:j, :j]@h[:j, :j].T, (j/N)*np.eye(j))
    singular = np.linalg.svd(a, compute_uv=False)
    assert singular[-1] > 0
    half = np.linalg.svd(h[:, :k], compute_uv=False)
    return h, dict(d=d, m=m, k=k, schur=dims,
                   square_condition=float(singular[0]/singular[-1]),
                   square_max_gain=float(1/singular[-1]),
                   half_nonzero_condition=float(half[0]/half[-1]))


def write(h, m, db):
    """Minimum-norm exact updates or minimum-norm projected control for half."""
    d, k = h.shape[0], m//2
    tight = (N/m)*(h[:, :m].T@db)
    square = np.linalg.solve(h[:, :d], db)
    # In the first k columns the last d-k rows repeat the first d-k rows.
    # Average the repeated constraints before taking the inverse Walsh transform.
    target = db[:k].copy()
    target[:d-k] = (target[:d-k]+db[k:])/2
    half = (N/k)*(h[:k, :k].T@target)
    np.testing.assert_allclose(h[:, :k].T@(h[:, :k]@half-db), 0., rtol=0., atol=1.e-13)
    return dict(full=h.T@db, tight=tight, square=square, half=half)


def alpha(w):
    return float(.05/np.sqrt(1+25*np.linalg.norm(w, axis=0).max()**2))


def norm2(z):
    return float(np.sum(z*z))


def measure_grid(x_units, w_units, grid_gap, scale, previous):
    """Fresh sufficient test on the actual stored arrays for an edited controller."""
    assert 0 < 2*x_units*w_units < 2**63
    x, w = Q(x_units, RATE)+ERR, Q(w_units, RATE)+ERR
    assert x <= 5
    radius = Q(scale)*5*w
    old_radius = Q(previous)*5*w
    assert 0 < radius < Q(".05")
    gap = Q(grid_gap, RATE**2)-2*((x_units+w_units)*ERR/RATE+ERR**2)
    remaining = gap-2*CHARGE_ERR/Q(scale)
    return dict(w_units=w_units, grid_gap=grid_gap,
                old_scale_pass=old_radius <= Q(".05"),
                edited_drive_budget=decimal(radius),
                remaining_gap=float(remaining), passes19=bool(remaining > SEAM))


def certify_grid(grid, w, pred, scale, previous):
    p, u = grid
    q, v = rounded(w.T)
    assert 2*u*v < 2**63
    scores = p@q.T
    assert np.array_equal(scores.argmax(1), pred)
    ordered = np.sort(scores, axis=1)
    margin = int(np.min(ordered[:, -1]-ordered[:, -2]))
    return measure_grid(u, v, margin, scale, previous)


def evaluate(mode, du, x, h, w0, clean, baseline, labels, n, t, db, grid):
    p = len(du)
    w = w0.copy()
    w[:p] += du
    assert np.array_equal(w[p:], w0[p:])
    projected = h[:, :p]@du
    residual = projected-db
    z = x@w
    err = z-baseline
    changed = z.argmax(1) != baseline.argmax(1)
    fit_gap = (norm2(z[:n]-labels[:n])-norm2(baseline[:n]-labels[:n]))/n
    penalty = LAMBDA*(norm2(w)-norm2(clean))
    objective = fit_gap+penalty
    # Exact quadratic gap identity at the unrestricted ridge optimum.
    check = norm2(err[:n])/n + LAMBDA*norm2(w-clean)
    assert abs(objective-check) < 1.e-12
    if mode != "half":
        assert np.max(abs(residual)) < 1.e-12 and np.max(abs(err)) < 1.e-11
        assert not np.any(changed)
        assert abs(objective-LAMBDA*(norm2(du)-norm2(db))) < 1.e-12
    else:
        assert np.linalg.norm(residual) > 1.e-7 and np.max(abs(err)) > 1.e-7
    if mode == "tight":
        assert abs(norm2(du)-(N/p)*norm2(db)) < 1.e-12
    scale = alpha(w)
    data = dict(rows=p, coefficients=int(np.count_nonzero(du)),
                actual_changed_rows=int(np.any(w != w0, axis=1).sum()),
                update_norm=float(np.linalg.norm(du)),
                norm_multiplier=float(np.linalg.norm(du)/np.linalg.norm(db)),
                relative_residual=float(np.linalg.norm(residual)/np.linalg.norm(db)),
                all_score_max=float(np.max(abs(err))),
                test_score_max=float(np.max(abs(err[t:]))),
                all_changed=int(changed.sum()), test_changed=int(changed[t:].sum()),
                regularizer_delta=penalty, objective_gap=objective, alpha=scale)
    if mode in ("tight", "square"):
        data["grid"] = certify_grid(grid, w, z[t:].argmax(1), scale, alpha(w0))
    return data


def trial(data, task):
    raw, y, _, n, t = load(data, task, SEED)
    f = features(raw, n, task)
    a = f[:n]
    h, meta = layout(a.shape[1])
    x = f@h
    gram = a.T@a/n + LAMBDA*np.eye(a.shape[1])
    chol = cho_factor(gram, lower=True)
    # Independent full clean fit and independent corrupted fit for every index.
    b = np.linalg.solve(gram, a.T@y[:n]/n)
    clean = h.T@b
    baseline = x@clean
    np.testing.assert_allclose(baseline, f@b, atol=1.e-12, rtol=0.)
    grid = rounded(x[t:])
    experiments = []
    for i in (0, n//2, n-1):
        dirty = y[:n].copy()
        correct = int(y[i].argmax())
        wrong = (correct+1) % y.shape[1]
        dirty[i, [correct, wrong]] = dirty[i, [wrong, correct]]
        delta = y[i]-dirty[i]
        assert np.count_nonzero(delta) == 2 and delta.sum() == 0
        before = np.linalg.solve(gram, a.T@dirty/n)
        w0 = h.T@before
        # The editor uses the one corrected feature row and the cached Gram factor.
        direction = cho_solve(chol, a[i]/n)
        db = direction[:, None]*delta[None, :]
        np.testing.assert_allclose(before+db, b, rtol=0., atol=1.e-12)
        updates = write(h, meta["m"], db)
        rows = {mode:evaluate(mode, updates[mode], x, h, w0, clean, baseline, y,
                              n, t, db, grid) for mode in MODES}
        score0 = x@w0
        experiments.append(dict(index=i, alpha_before=alpha(w0),
                                corrupted_score_max=float(np.max(abs(score0-baseline))),
                                corrupted_test_changed=int(np.sum(
                                    score0[t:].argmax(1) != baseline[t:].argmax(1))),
                                correction_norm=float(np.linalg.norm(db)),
                                methods=rows))
    result = dict(task=task, train=n, validation=t-n, test=len(f)-t, all_samples=len(f),
                  classes=y.shape[1], test_x_units=grid[1], layout=meta,
                  alpha_clean=alpha(clean),
                  clean_correct=int((baseline[t:].argmax(1) == y[t:].argmax(1)).sum()),
                  edits=experiments)
    return result


def verify(result):
    assert result["seed"] == SEED and result["lambda"] == LAMBDA and result["sites"] == N
    assert result["charge_error"] == str(CHARGE_ERR)
    assert [row["task"] for row in result["tasks"]] == list(TASKS)
    assert [row["clean_correct"] for row in result["tasks"]] == [328, 2713, 327]
    assert sum(row["test"] for row in result["tasks"]) == 3847
    for task, d in zip(result["tasks"], DIMS, strict=True):
        _, meta = layout(d)
        close(task["layout"], meta)
        n, k, m = task["train"], meta["k"], meta["m"]
        assert task["all_samples"] == n+task["validation"]+task["test"]
        assert [r["index"] for r in task["edits"]] == [0, n//2, n-1]
        for record in task["edits"]:
            db = record["correction_norm"]
            assert db > 0 and record["corrupted_score_max"] > 1.e-7
            for key, p in zip(MODES, (N, m, d, k), strict=True):
                a = record["methods"][key]
                assert a["rows"] == p and 0 < a["actual_changed_rows"] <= p
                assert 0 < a["coefficients"] <= 2*p and a["objective_gap"] >= -1.e-12
                assert np.isclose(a["norm_multiplier"], a["update_norm"]/db)
                if key == "half":
                    assert a["relative_residual"] > 1.e-7 and a["all_score_max"] > 1.e-7
                    continue
                assert a["relative_residual"] < 1.e-11 and a["all_score_max"] < 1.e-11
                assert a["all_changed"] == a["test_changed"] == 0
                assert abs(a["objective_gap"]-LAMBDA*(a["update_norm"]**2-db**2)) < 1.e-12
                if key in ("full", "tight"):
                    assert abs(a["norm_multiplier"]-np.sqrt(N/p)) < 1.e-10
                if key in ("tight", "square"):
                    b = a["grid"]
                    close(b, measure_grid(task["test_x_units"], b["w_units"], b["grid_gap"],
                                          a["alpha"], record["alpha_before"]))
            assert (record["methods"]["square"]["norm_multiplier"]+1.e-10 >=
                    record["methods"]["tight"]["norm_multiplier"])
            for key in ("tight", "square"):
                b = record["methods"][key]["grid"]
                assert b["passes19"] and b["remaining_gap"] > 2.35e-5
                assert b["old_scale_pass"] == (task["task"] != "av")


def close(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            close(a[k], b[k])
    elif isinstance(a, list):
        for v, w in zip(a, b, strict=True):
            close(v, w)
    elif isinstance(a, float):
        assert np.isclose(a, b, rtol=1.e-9, atol=1.e-12), (a, b)
    else:
        assert a == b, (a, b)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("data", nargs="?")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.data:
        generated = dict(seed=SEED, sites=N, **{"lambda":LAMBDA}, charge_error=str(CHARGE_ERR),
                         tasks=[trial(args.data, task) for task in TASKS])
        verify(generated)
        if args.write:
            FILE.write_text(json.dumps(generated, indent=2, allow_nan=False)+"\n")
    elif args.write:
        parser.error("--write requires HCSN10 data")
    saved = json.loads(FILE.read_text())
    verify(saved)
    if args.data:
        close(generated, saved)
    print("Verified 9 independent corrections, 36 update comparisons, 18 new grid checks.")
