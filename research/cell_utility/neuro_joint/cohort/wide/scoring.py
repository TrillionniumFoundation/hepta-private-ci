"""Predict first. Apply load-preserving routing interventions only for retrospective comparison."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..residual.records import K, SPLITS, adjust, load, profile
from ..residual.scoring import routing, weights
from ..samples import check
from ..support.fit import stamp
from .fit import EPS, FAMILIES, HERE, RESIDUAL, features, methods, program

DRAWS, SEED = 10000, 26122936
LAYERS = ("stable_known", "switch_known", "stable_novel", "switch_novel")
CONTRASTS = {
    "anonymous": ("x_pool", "x_anonymous"), "pooled": ("s_pool", "s_service"),
    "direct": ("s_direct", "s_service"), "permuted": ("matched_perm", "s_service"),
    "unrestricted": ("plain_perm", "s_service"), "method": ("s_method", "s_service"),
    "anonymous_cue": ("x_pool", "x_cue"), "method_anonymous": ("m_pool", "m_anonymous"),
    "method_only": ("m_pool", "m_method"), "visible_x": ("x_pool", "x_service"),
    "old_visible_x": ("x_old_pool", "x_old_service"), "phase_service": ("x_old_service", "x_service"),
    "phase_pool": ("x_old_pool", "x_pool"), "service_code": ("x_service", "s_service"),
    "identity_pool": ("m_pool", "s_pool"), "global": ("global", "s_service"),
}
PRIMARY = tuple(CONTRASTS)[:4]


def project(x, phase, base, model):
    """Phase -1 uses previous all-records training until phase eligibility is observed."""
    aligned = np.empty((len(x), model.shape[1]))
    for j in (-1, 0, 1):
        use = phase == j
        aligned[use] = x[use] @ model[j+1].T
    old = x @ model[0, :K+1].T
    direct = np.clip(aligned[:, K+1], 0., 1.)
    return np.clip(aligned+base[:, None], 0., 1.), direct, np.clip(old+base[:, None], 0., 1.)


def intervene(losses, service, phase, method):
    """Uniform permutation, including fixed points, within eligible known rows in each block."""
    ix = np.arange(len(service))
    chosen = np.minimum(service, K)
    risk = losses[ix, chosen].copy()
    unchanged = np.ones(len(ix))
    for j in (0, 1):
        for c in np.unique(method):
            mask = (phase == j) & (method == c) & (service < K)
            if mask.any():
                freq = np.bincount(service[mask], minlength=K)/mask.sum()
                risk[mask] = losses[mask, :K] @ freq
                unchanged[mask] = freq[service[mask]]
    return risk, unchanged


def replay(batch, codes, model):
    ix = np.arange(len(batch.x))
    known = np.minimum(batch.service, K)
    y = batch.real
    base = np.clip(batch.x @ model["global_head"], 0., 1.)
    p = adjust(base[:, None], y[:, None], batch.reset)[:, 0]
    score = profile(batch.x, batch.reset) @ model["router"]
    cue = score.argmax(axis=1)
    loss = dict(global_head=(base-y)**2, reset=(p-y)**2)
    loss["global"] = loss.pop("global_head")
    diagnostics = dict(cue_match=cue == batch.service)
    for k in FAMILIES:
        x = features(batch, codes, k)
        adjusted, direct, old = project(x, batch.phase, p, model[k])
        costs = (adjusted-y[:, None])**2
        loss[k+"_direct"] = (direct-y)**2
        loss[k+"_pool"] = costs[:, K]
        loss[k+"_service"] = costs[ix, known]
        loss[k+"_old_pool"] = (old[:, K]-y)**2
        loss[k+"_old_service"] = (old[ix, known]-y)**2
        if k != "x":
            loss[k+"_method"] = costs[ix, K+2+codes]
        if k != "s":
            choice = routing(score, costs[:, K:K+1]-costs[:, :K], batch.reset)
            loss[k+"_anonymous"] = costs[ix, choice]
            loss[k+"_cue"] = costs[ix, cue]
            diagnostics[k+"_match"] = choice == batch.service
        else:
            loss["matched_perm"], diagnostics["matched_same"] = intervene(
                costs, batch.service, batch.phase, codes)
            loss["plain_perm"], diagnostics["plain_same"] = intervene(
                costs, batch.service, batch.phase, np.zeros_like(codes))
    return loss, diagnostics


def measure(delta, counts):
    n = len(delta)
    q = float(np.quantile(counts @ delta / n, .05/16))
    return dict(gain=float(delta.mean()), by_source=delta.tolist(), wins=int((delta > 0).sum()),
                worst=float(delta.min()), lower=q,
                passed=bool(delta.mean() >= .001 and (delta > 0).sum() > n/2 and q > 0))


def summarize(batch, loss, checks, split, prior):
    result, errors, names = {}, [], {}
    for idx, layer in enumerate(LAYERS):
        mask = (batch.phase == idx % 2) & ((batch.service < K) == (idx < 2))
        take, bins, w, coverage = weights(batch, mask)
        n = coverage["sources"]
        check(coverage == prior[layer]["coverage"] and n > 0, "coverage")
        names[layer] = np.unique(batch.service[take])
        def mean(a):
            return np.bincount(bins, weights=w*a[take])
        rows = {k: mean(a) for k, a in loss.items()}
        metrics = {k: float(a.mean()) for k, a in rows.items()}
        diagnostics = {k: float(mean(a).mean()) for k, a in checks.items()}
        counts = np.random.default_rng([SEED, SPLITS.index(split), idx]).multinomial(n, np.full(n, 1/n), DRAWS)
        compared = {k: measure(rows[a]-rows[b], counts) for k, (a, b) in CONTRASTS.items()}
        old = prior[layer]["tasks"]["actual"]["brier"]
        errors += [abs(old[a]-metrics[b]) for a, b in (("wide_pooled", "x_old_pool"),
                   ("wide_visible", "x_old_service"), ("global", "global"), ("reset", "reset"))]
        result[layer] = dict(coverage=coverage, brier=metrics, diagnostics=diagnostics, comparisons=compared)
    shared, left, right = np.intersect1d(names[LAYERS[0]], names[LAYERS[1]], return_indices=True)
    check(len(shared) > 0, "common services")
    counts = np.random.default_rng([SEED, SPLITS.index(split), 9]).multinomial(
        len(shared), np.full(len(shared), 1/len(shared)), DRAWS)
    paired = {}
    for key in CONTRASTS:
        stable = np.array(result[LAYERS[0]]["comparisons"][key]["by_source"])[left]
        switch = np.array(result[LAYERS[1]]["comparisons"][key]["by_source"])[right]
        paired[key] = measure(switch-stable, counts)
    return dict(layers=result, common=len(shared), switch_minus_stable=paired), max(errors)


def score(repo, work):
    folder = Path(work)
    frozen = json.loads((HERE/"training.json").read_text())
    check(frozen["program"] == program(), "code")
    with np.load(folder/"model.npz", allow_pickle=False) as f:
        model = {k: f[k] for k in f.files}
    check(stamp(model) == frozen["archive"], "model")
    prior = json.loads((RESIDUAL/"results.json").read_text())["panels"]
    seen = set(model["keys"].tolist())
    reports, gates, errors = {}, {}, []
    times = dict(train=json.loads((folder/"prepare.json").read_text()))
    for split in SPLITS[1:]:
        start = perf_counter()
        batch = load(repo, split, seen, model["names"].tolist())
        check(batch.info == prior[split]["metadata"], "archive")
        codes = methods(repo, split, batch)
        ready = perf_counter()
        loss, diag = replay(batch, codes, model)
        report, drift = summarize(batch, loss, diag, split, prior[split]["tables"])
        reports[split] = report
        gates[split] = {layer: {k: report["layers"][layer]["comparisons"][k]["passed"]
                               for k in PRIMARY} for layer in LAYERS[:2]}
        errors.append(drift)
        times[split] = dict(load_s=ready-start, replay_s=perf_counter()-ready)
    check(max(errors) < EPS, "old scores")
    (folder/"timing.json").write_text(json.dumps(times, sort_keys=True, indent=1)+"\n")
    return dict(archive=frozen["archive"], panels=reports, gates=gates, draws=DRAWS,
                previous_error=max(errors))


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
