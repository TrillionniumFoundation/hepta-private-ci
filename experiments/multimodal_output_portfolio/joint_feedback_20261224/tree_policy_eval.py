"""Transfer of the training-only lookup tables. The empirical valuation law changes here."""
from tree_policy import (Path, time, read, torch, digest, dump, check_sources, initialize, require, codebook,
                         np, Law, Book, score, parity, DESIGN)


def lookup(frozen, observed):
    by_date = []
    missed = []
    for known, present in zip(frozen, observed, strict=True):
        assoc = {v:k for k, v in enumerate(known)}
        by_date.append([assoc.get(x) for x in present])
        missed.append([x for x in present if x not in assoc])
        require(len(assoc) == len(known), "ambiguous")
    return by_date, missed


def translate(plan, links):
    policy = {}
    for key, z in plan.items():
        actions = [[q[i] for i in group] for q, group in zip(z["choices"], links, strict=True)]
        policy[key] = dict(calendar=z["calendar"], fixed=z["fixed"], choices=actions)
    return policy


@torch.no_grad()
def evaluate():
    start = time.monotonic()
    file = "tree-policy-plans.json"
    seal = digest(file)
    old = read(file)
    check_sources(old)
    net, panel, ref = initialize(True)
    codes = codebook(panel)
    groups, missing = lookup(old["codes"], codes)
    reports = []
    law = Law(panel.tree)
    if not any(missing):
        book = Book(net, panel, law)
        require(len(old["plans"]) == len(DESIGN), "one per fit")
        for i, item in enumerate(old["plans"]):
            book.select(i)
            plan = translate(item, groups)
            rows = score(book, plan)
            reports.append(dict(rows=rows, endpoints=parity(i, rows, ref)))
    require(digest(file) == seal, "fixed")
    dest = Path("tree-policy-evaluation.json")
    require(not dest.exists(), "immutable")
    names = ("tree_policy_eval.py", "tree_policy.py", file, "tree-cpu.json")
    dump(dest, dict(sources={k:digest(k) for k in names}, codes=codes, missing=missing,
                    n=law.n, seconds=time.monotonic()-start, reports=reports))
    print("models", len(reports), "missing", list(map(len, missing)))


if __name__ == "__main__":
    evaluate()
