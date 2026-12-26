"""Exploratory active-pair design and guarded terminal margin edit."""

import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.linalg import null_space
from threadpoolctl import threadpool_limits

import flow
import trajectory_edit as te
from experiment import load_data


def margins(wire):
    return te.D + (wire - te.RHO * te.previous(wire)) / te.ALPHA


def active_design(X, Y, valid, labels):
    """Compare identical dictionaries with and without a train crossing floor."""
    win, w, _ = te.synthesize(X, Y)
    n, width = len(X), len(w)
    pairs = width // 2
    start = flow.init("hx", X.shape[-1], width, Y.shape[-1], np.random.default_rng(13))
    candidates = []
    for offset in [(0, 0), (-0.3, 0), (0, -0.3)]:
        shift = np.tile(offset, pairs)
        force = shift + 0.8 * (flow.forces(te.D + shift)[0] - flow.C0)
        b = np.arctanh(force / 0.45) - 4 * shift @ w
        for phase in [0, 0.25, 1, 1.25]:
            rotation = np.array([np.cos(np.pi * phase), np.sin(np.pi * phase)])
            basis = np.repeat(win[:, ::2], 2, axis=1) * np.tile(rotation, pairs)
            for s in [0.02, 0.25, 0.5, 1, 2, 4, 8]:
                p = dict(start, b=b, win=s*basis, w=w)
                _, F, _, stats = flow.run("hx", p, X)
                features = ((F-F.mean(0))/(F.std(0)+1e-10)).reshape(n, 2, pairs, 2)
                x = margins(stats["wire"]).reshape(n, X.shape[1], pairs, 2)
                rate = (x <= 0).any((1, 3)).mean(0)
                silence = margins(te.wire_of(p, np.zeros_like(X[:1])))
                spontaneous = (silence.reshape(1, X.shape[1], pairs, 2) <= 0).any((0, 1, 3))
                candidates.append((features, rate, p, dict(offset=offset, phase_pi=phase, scale=s), spontaneous))
    result = {}
    for name, floor in [("free", 0), ("active", 0.05), ("selective", 0.05)]:
        p = dict(start, win=np.empty_like(win), b=np.empty(width), w=w)
        chosen = []
        B = np.empty((n, 0))
        for j in range(pairs):
            best = np.inf
            selected = None
            for F, rate, cand, spec, silent in candidates:
                if name == "selective" and (rate[j] > 0.95 or silent[j]):
                    continue
                if rate[j] < floor:
                    continue
                Z = np.column_stack((B, F[:, :, j, :].reshape(n, 4)))
                gram = Z.T @ Z + 0.001 * n * np.eye(Z.shape[-1])
                cross = Z.T @ (Y - Y.mean(0))
                score = -np.sum(cross * np.linalg.solve(gram, cross))
                if score < best:
                    best = score
                    selected = (Z, cand, dict(spec, train_rate=float(rate[j]), zero_cross=bool(silent[j])))
            if selected is None:
                raise RuntimeError(f"No eligible mode for pair {j}")
            B, cand, record = selected
            idx = slice(j*2, j*2+2)
            p["win"][:, idx], p["b"][idx] = cand["win"][:, idx], cand["b"][idx]
            chosen.append(record)
        _, features, _, st = flow.run("hx", p, X)
        actual = (margins(st["wire"]).reshape(n, X.shape[1], pairs, 2) <= 0).any((1, 3)).mean(0)
        if not np.array_equal(actual, [m["train_rate"] for m in chosen]):
            raise AssertionError("Pair assembly changed training events")
        V = flow.run("hx", p, valid)[1]
        out, bias, metric = te.calibrate(features, Y, V, labels)
        result[name] = (dict(p, out=out, bias=bias), dict(pairs=chosen, valid=metric))
    return result


def fingerprint(p):
    return sha256(b"".join(p[k].tobytes() for k in sorted(p))).hexdigest()


def guarded(p, X, V, labels):
    """Protect one trajectory and the entire edit prefix under a rank-one change."""
    source = fingerprint(p)
    baseline = te.scores(p, V)
    metric = te.evaluate(baseline, labels)
    train_wire = te.wire_of(p, X)
    x = margins(train_wire)
    K = te.keys(X, train_wire).reshape(len(X), X.shape[1], -1)
    hidden = te.stacked(p)
    H = K[1:201].reshape(-1, K.shape[2])
    # Pick a train terminal value currently above zero that can be moved
    # below zero by at least 0.03 without saturating the new drive.
    last = K[:, -1] @ hidden
    q = np.tanh(last)
    admissible = ((x[:, -1] > 0) & (x[:, -2] > 0) &
                  (q - (x[:, -1] + 0.03)/te.GAIN > -0.98))
    admissible[:201] = False
    i, unit = np.unravel_index(np.argmin(np.where(admissible, x[:, -1], np.inf)), q.shape)
    if not admissible[i, unit]:
        raise RuntimeError("No reachable terminal edit")
    protected = np.vstack([K[0], K[i, :-1]])
    U = null_space(protected, rcond=1e-11)
    M = H @ U
    d = U @ np.linalg.solve(M.T @ M/len(H) + 1e-5*np.eye(U.shape[1]), K[i, -1] @ U)
    d /= K[i, -1] @ d
    attempts = []
    selected = p
    for margin in [-0.03, -0.003, -0.0003, -0.00003]:
        drive = q[i, unit] + (margin-x[i, -1, unit])/te.GAIN
        delta = np.arctanh(drive) - last[i, unit]
        update = hidden.copy()
        update[:, unit] += d*delta
        candidate = te.replace_hidden(p, update)
        check = te.wire_of(candidate, X[[0, i]])
        protected_error = float(abs(check[0]-train_wire[0]).max())
        prefix_error = float(abs(check[1, :-1]-train_wire[i, :-1]).max())
        achieved = float(margins(check)[1, -1, unit])
        scores = te.scores(candidate, V)
        discrepancy = float(np.mean(baseline.argmax(1) != scores.argmax(1)))
        logit_rms = te.rms(baseline-scores)
        ce_change = te.evaluate(scores, labels)["ce"] - metric["ce"]
        accept = (max(protected_error, prefix_error, abs(achieved-margin)) <= 1e-8
                  and discrepancy <= 0.01 and logit_rms <= 0.05 and ce_change <= 0.01)
        selected = candidate if accept else p
        if not accept and fingerprint(selected) != source:
            raise AssertionError("Rollback failure")
        attempts.append(dict(target=margin, achieved=achieved, protected_max=protected_error,
                             prefix_max=prefix_error, rms_logits=logit_rms, changed=discrepancy,
                             validation_ce_change=ce_change, accepted=accept,
                             candidate_sha256=fingerprint(candidate), retained_sha256=fingerprint(selected)))
        if accept:
            break
    if source != fingerprint(p):
        raise AssertionError("Source model modified")
    return selected, dict(source_sha256=source, retained_sha256=fingerprint(selected),
                          sample=int(i), unit=int(unit), old_margin=float(x[i, -1, unit]),
                          previous_margin=float(x[i, -2, unit]), attempts=attempts)


def diagnostics(p, data):
    (X, y, _), (V, labels, _), (T, test, _) = data
    Y = np.eye(10)[y]
    result = te.test_once(p, T, test)
    for kernel in ["linear", "no_panic", "events"]:
        features = []
        for batch in (X, V, T):
            if kernel == "events":
                x = margins(te.wire_of(p, batch))
                hits = ((x <= 0) & (np.concatenate([
                    np.full_like(x[:, :1], te.D), x[:, :-1]], axis=1) > 0))
                features.append(np.concatenate([hits.mean(1), hits[:, -1]], axis=1))
                if batch is T:
                    result.update(any_cross=float(hits.any((1, 2)).mean()),
                                  multiple_cell_rate=float((hits.sum(1) >= 2).mean()),
                                  test_pair_rate=hits.reshape(len(T), T.shape[1], 8, 2).any((1, 3)).mean(0).tolist())
            else:
                features.append(flow.run(kernel, p, batch)[1])
        out, bias, _ = te.calibrate(features[0], Y, features[1], labels)
        result[kernel + "_refit"] = te.evaluate(features[2] @ out + bias, test)
    return result


def run():
    data = load_data("digits")
    (X, y, _), (V, labels, _), (T, test, _) = data
    start = perf_counter()
    models = active_design(X, np.eye(10)[y], V, labels)
    for p, _ in models.values():
        te.scores(p, V)
        te.scores(p, T)
    elapsed = perf_counter() - start
    report = dict(joint_single_pass_seconds=elapsed)
    for name, (p, record) in models.items():
        output = dict(record, test=diagnostics(p, data))
        if name in ("active", "selective"):
            start = perf_counter()
            retained, guard = guarded(p, X, V, labels)
            guard["seconds"] = perf_counter() - start
            after, before = te.scores(retained, T), te.scores(p, T)
            guard["test"] = dict(te.evaluate(after, test), logit_rms=te.rms(after-before),
                                 changed=int(np.sum(after.argmax(1) != before.argmax(1))))
            output["guard"] = guard
            if name == "selective":
                output["weights"] = {k: v.tolist() for k, v in p.items()}
                output["guard"]["delta"] = (te.stacked(retained) - te.stacked(p)).tolist()
                # Adding a rounded delta to a binary64 checkpoint can lose
                # one ulp. Store the actual modified column for exact replay.
                output["guard"]["exact_column"] = te.stacked(retained)[:, guard["unit"]].tolist()
        report[name] = output
    return report


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        metrics = run()
    path = Path(__file__).with_name("crossing_results.json")
    path.write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8")
