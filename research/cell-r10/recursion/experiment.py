"""Deterministic prequential selection and fresh-project tests. See PLAN.zh-CN.md before running."""
from evolve import *
from ceiling import all_stages
from direct import decisions
from scipy.stats import t
import argparse
import hashlib
from pathlib import Path
import json

LEVELS = ("single", "split")
BRANCHES = ("all", "small", "large")
TESTS = ["frozen", "external", "uniform", "cold", "swap_frozen", "swap_external",
         "same_worker", "root", "best", "raw", "fixed", "v8", "shrink", "tree", "initial", "mid"]
DELTA = .001
LAST = (8, 9, 10)


def branches(reward, n, mode):
    if mode == "all":
        return reward.mean(2).round(12)
    flags = (n[M*INIT::M] < 100).reshape(-1, HALF)[:len(reward)]
    if mode == "large":
        flags = ~flags
    assert flags.any(axis=1).all()
    return ((reward * flags[:, None]).sum(2)/flags.sum(1)[:, None]).round(12)


def pretrain(gens=G, archive=False):
    ids, _, _, n = load()
    full, R, fits = prequential(gens, 0.)
    states = {}
    for branch in BRANCHES:
        scores = branches(R, n, branch)
        if branch == "all":
            assert np.array_equal(scores, full)
        logs = rollout(scores, variant="code", envelope=True)
        support = list(all_stages(logs, scores))
        states[branch] = (logs, scores, support)
    if archive:
        rows = []
        for branch, (logs, scores, support) in states.items():
            for style, log in logs.items():
                for g in range(gens):
                    for i in range(N):
                        rows.append([branch, style, g+1, i, log["worker"][g, i], log["author"][g, i],
                                     *log["authors"][g, i], *log["offers"][g, i], *log["finalists"][g, i],
                                     log["new_worker"][g, i], log["new_author"][g, i]])
        keys = ["branch", "method", "gen", "path", "worker", "writer"]
        for tag, count in (("writer", 4), ("offer", 13), ("winner", 4)):
            keys.extend([tag+str(k) for k in range(count)])
        save(HOME/"paths.csv.gz", keys+["child", "writer_child"], rows)
        save(HOME/"credits.csv.gz", ["branch", "batch"]+list(range(256)),
             [(b, k, *r) for b, (_, scores, _) in states.items() for k, r in enumerate(scores)])
    return states, fits, R


def pool(n):
    assert np.all(n.reshape(-1, M) == n[::M, None])
    small = n[::M] < 100
    return {"single": {"all": np.ones(len(small), dtype=bool)},
            "split": {"small": small, "large": ~small}}


def rollups(meta):
    names = [a["panel"] + "/" + a["cluster"] for a in meta]
    clusters = list(dict.fromkeys(names))
    c = (np.array(clusters)[:, None] == np.array(names)[None]).astype(float)
    return c/c.sum(1, keepdims=True)


def selections(log, k, best):
    out = {style: l["new_worker"][k] for style, l in log.items()}
    out["same_worker"] = log["self"]["worker"][k]
    out["root"] = np.full(N, rule.ROOT)
    out["best"] = np.full(N, best)
    return out


def route(states, fit, R, gate, n, gen):
    """No audit arguments. Return one worker choice per path, not a vote."""
    k = gen-1
    preds = rule.predict(rule.features(gate, n), fit[2*gen]).argmax(-1)
    best = R[:2*gen].mean((0, 2)).round(12).argmax()
    ids = {}
    for method, chunks in pool(n).items():
        for branch, rows in chunks.items():
            log = states[branch][0]
            for style, code in selections(log, k, best).items():
                key = (method, style)
                if key not in ids:
                    ids[key] = np.full((N, len(gate)), -1, dtype=int)
                keep = np.repeat(rows, M)
                ids[key][:, keep] = preds[code][:, keep]
    assert all((x >= 0).all() for x in ids.values())
    return ids, preds


def effects(audit, ix):
    return audit[np.arange(len(audit)), ix].reshape(-1, len(audit)//M, M).mean(2)


def bounds(states, values, n, gen, c):
    """Equal cluster weights; one precommitted branch per sample-size regime."""
    q = c.mean(0)
    k = gen-1
    for panel, chunks in pool(n).items():
        for ref in ("swap_frozen", "swap_external", "self"):
            entries = []
            for b, rows in chunks.items():
                log, _, supported = states[b]
                base = log[ref]["new_worker"][k]
                available = supported[k][0]
                mean, low, hindsight = [], [], []
                for reach, code in zip(available, base, strict=True):
                    d = values[reach][:, rows]-values[code][rows]
                    m = d@q[rows]
                    mean.append(m.max())
                    low.append(m.min())
                    hindsight.append(d.max(0)@q[rows])
                sizes = np.array(list(map(len, available)))
                entries.append([q[rows].sum()*sizes.mean(), q[rows].sum()*(sizes == 1).mean(),
                                np.mean(low), np.mean(mean), np.mean(hindsight)])
            yield [panel, gen, ref, *np.sum(entries, 0)]


def compare(samples):
    """One-sided tests at an accuracy margin of .001. Holm and simultaneous Bonferroni bounds."""
    m = len(samples)
    out = []
    for key, d, disagreement in samples:
        n = len(d)
        v, se = d.mean(), d.std(ddof=1)/np.sqrt(n)
        if se > 1e-15:
            p = float(t.sf((v-DELTA)/se, n-1))
        else:
            p = float(v <= DELTA)
        lower = v-t.ppf(1-.05/m, n-1)*se
        out.append([*key, n, v, se, lower, p, None, disagreement,
                    int((d>1e-12).sum()), int((d < -1e-12).sum())])
    assert len(out) == 2*len(LAST)*len(TESTS)
    running = 0.
    for j, row in enumerate(sorted(out, key=lambda z: z[7])):
        running = min(1., max(running, row[7]*(m-j)))
        row[8] = running
    return out


def results(dev=False):
    train_ids, hx, hy, hn = load()
    if dev:
        a = 137*M
        ids, gate, audit, n = train_ids[137:], hx[a:], hy[a:], hn[a:]
        hx, hy, hn = hx[:a], hy[:a], hn[:a]
        gens = 6
    else:
        ids, gate, audit, n = load(False)
        gens = G
    states, fits, R = pretrain(gens, archive=not dev)
    c = rollups(ids)
    base = decisions((hx, hy, hn), (gate, n))
    # Evidence that the frozen R9 coefficient replay agrees with the 32-table panel.
    if not dev:
        from direct import old
        choice = old(hx, hy, hx[-128:])
        score = hy[-128:][np.arange(128), choice].mean()
        assert abs(score-.7684029455517926) < 1e-13
    metrics, envelope, tests, per_task, trace = [], [], [], [], []
    init_ids = rule.predict(rule.features(gate, n), fits[0][[rule.ROOT]]).argmax(-1)
    packet_rows = {}
    mid = {}
    for g in range(1, gens+1):
        chosen, rules = route(states, fits, R, gate, n, g)
        if g in LAST:
            packet_rows[g] = rules
        v = effects(audit, rules)
        envelope.extend(bounds(states, v, n, g, c))
        for panel in LEVELS:
            codes = {label: a for (kind, label), a in chosen.items() if kind == panel}
            codes.update({label: a[None] for label,a in base.items()})
            codes["initial"] = init_ids
            if g == gens//2:
                mid[panel] = codes["self"]
            if g >= gens//2:
                codes["mid"] = mid[panel]
            scores = {label: effects(audit, a).mean(0) for label,a in codes.items()}
            for label, z in scores.items():
                metrics.append([panel, g, label, (c@z).mean(), z.mean()])
                if g in LAST or (dev and g == gens):
                    if label != "self":
                        agree = (codes["self"] != codes[label]).reshape(N, -1, M).mean((0, 2))
                        tests.append([[panel, g, label], c@(scores["self"]-z), (c@agree).mean()])
                    for item, number in zip(ids, z, strict=True):
                        per_task.append([panel, g, label, item["project"], number])
            if g == gens:
                print(panel, "accuracy", round((c@scores["self"]).mean(), 7))
                print("paired difference (pp)", {key: round(float(100*(c@(scores["self"]-z)).mean()), 4)
                      for key,z in scores.items() if key != "self"})
                print("reachable", [list(np.round(e[3:], 6)) for e in envelope if e[0] == panel and e[1] == g])
        for b, (log, _, _) in states.items():
            self_g = log["self"]
            k = g-1
            for ref in ONE_STEP:
                other = log["swap_"+ref]
                trace.append([b, g, ref, *(np.mean(np.any((self_g[f][k] != other[f][k]).reshape(N, -1), 1))
                             for f in ("authors", "offers", "finalists", "new_author", "new_worker"))])
    f = "dev-" if dev else ""
    save(HOME/(f+"curves.csv"), "variant generation method macro unweighted".split(), metrics)
    save(HOME/(f+"ceiling.csv"), "variant generation vs support fixed lower upper per_project_upper".split(), envelope)
    save(HOME/(f+"trace.csv"), "branch generation vs author_slate proposal_slate finalists writer worker".split(), trace)
    if dev:
        return
    save(HOME/"projects.csv.gz", "variant generation method project accuracy".split(), per_task)
    save(HOME/"tests.csv", "variant generation vs clusters delta se simultaneous_lower p holm disagreement wins losses".split(), compare(tests))
    from packet import export
    export(states, packet_rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dev", action="store_true")
    args = p.parse_args()
    results(args.dev)
