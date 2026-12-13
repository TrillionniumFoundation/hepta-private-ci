"""Exploratory, after unblinding. Decompose feasible intervention sets; no new statistical claims."""
from experiment import *
from collections import Counter


def widening(inc, intent, menu, stage1, stage2):
    """
    The incumbent author's slate stays fixed. The other three authors may independently
    choose any three distinct workers, including replicating the incumbent slate.
    """
    won = max([inc]+intent[0].tolist(), key=stage1.__getitem__)
    offer = stage1[menu]
    good = (offer > stage1[inc]) & ((offer[None] <= offer[:, None]).sum(1) >= 3)
    possible = menu[good]
    retained = won if stage2[won] > stage2[inc] else inc
    replacers = possible[stage2[possible] > max(stage2[inc], stage2[won])]
    c1 = np.unique(np.r_[retained, replacers])
    c2 = np.r_[inc, possible]
    c3 = np.r_[inc, menu]
    return [c1, c2, c3, np.arange(rule.P)]


def brute(inc, intent, menu, x, y):
    from itertools import permutations
    first = max([inc]+intent[0].tolist(), key=x.__getitem__)
    results = set()
    for proposal in permutations(menu, 3):
        nominee = max([inc, *proposal], key=x.__getitem__)
        j = max([first, nominee], key=y.__getitem__)
        results.add(j if y[j] > y[inc] else inc)
    return results


def sets(states, fits, n, audit, gate, c):
    tickets = np.random.default_rng(SEED).random((G, 2, N, rule.P))
    out = []
    names = ["author", "worker_proposals", "admission", "shortlist", "all_rules"]
    for gen in LAST:
        k = gen-1
        v = effects(audit, rule.predict(rule.features(gate,n), fits[2*gen]).argmax(-1))
        for panel, chunks in pool(n).items():
            b = np.zeros((len(names), 4))
            for branch, keep in chunks.items():
                logs, rewards, supports = states[branch]
                r = rewards[2*k:2*k+2]
                weights = c.mean(0)*keep
                payoff = v@weights
                parent = logs["self"]["worker"][k]
                menus = rule.shortlist(parent, tickets[k, 1])[:, 1:]
                for i, inc in enumerate(parent):
                    ref = logs["swap_frozen"]["new_worker"][k, i]
                    intent = logs["self"]["intent"][k, i]
                    classes = [supports[k][0][i], *widening(inc, intent, menus[i], *r)]
                    if i < 2:
                        assert brute(inc, intent, menus[i], *r) == set(classes[1])
                    for j, s in enumerate(classes):
                        if j:
                            assert set(classes[j-1]) <= set(s)
                        b[j] += [weights.sum()*len(s), weights.sum()*(len(s)==1),
                                 payoff[s].max()-payoff[ref], (v[s].max(0)-v[ref])@weights]
            for key, row in zip(names, b/N):
                out.append([panel, gen, key, *row])
    save(HOME/"interventions.csv", "variant generation layer support fixed upper per_project_upper".split(), out)


def sensitive():
    old = {t["cluster"] for t in read(HOME/"history-index.csv")}
    index = read(HOME/"index.csv")
    scores = {(v["variant"], v["method"], v["project"]): float(v["accuracy"])
              for v in read(HOME/"projects.csv.gz") if int(v["generation"]) == 10}
    regions = {
        "new_R_packages": [i for i in index if i["panel"]=="data" and i["cluster"] not in old],
        "repeated_R_packages": [i for i in index if i["panel"]=="data" and i["cluster"] in old],
        "arff": [i for i in index if i["panel"]=="arff"],
        "class": [i for i in index if i["kind"]=="class"],
        "median": [i for i in index if i["kind"]=="median"]}
    out = []
    for name, subset in regions.items():
        c = rollups(subset)
        for panel in LEVELS:
            for method in ("self", "swap_frozen", "swap_external", "v8", "best", "tree", "shrink", "raw"):
                s = np.array([scores[panel,method,p["project"]] for p in subset])
                out.append([name, panel, method, len(subset), len(c), (c@s).mean()])
    save(HOME/"sensitivity.csv", "sample variant method projects clusters macro".split(), out)


if __name__ == "__main__":
    index, gate, audit, n = load(False)
    states, fits, _ = pretrain()
    sets(states, fits, n, audit, gate, rollups(index))
    sensitive()
