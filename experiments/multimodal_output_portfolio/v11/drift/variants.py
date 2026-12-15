"""Independent interval audit of the prefix and personal policies."""
from certify_mix import np, Path, json, sys, observed, scales, inspect, summarize
import prefix
import personal


def audit(bags,both,prefix_law,personal_law):
    tr = bags[0]
    exact = scales(tr[2])
    actor = np.concatenate([b[0] for b in bags[2:]])
    y = [np.concatenate(g) for g in zip(bags[2][2],bags[3][2],strict=True)]
    _, first, ix = np.unique(actor,return_index=True,return_inverse=True)
    def check(laws,rec):
        count = np.array(rec["counts"])
        rows = [inspect([t[j] for t in laws],[t[i] for t in y],exact,count)
                for i,j in enumerate(ix)]
        return dict(all=summarize(rows,actor),reference=summarize(rows[:133],actor[:133]),
                    additional=summarize(rows[133:],actor[133:]))
    result = {}
    if prefix_law:
        x = np.concatenate([b[1] for b in bags[2:]])
        frames,sound = [np.concatenate(g) for g in zip(bags[2][3],bags[3][3],strict=True)]
        for z in (x[:,2:],frames,sound):
            np.testing.assert_array_equal(z[first[ix]],z)
        model = prefix.learn(tr)
        # Prefix policy ignores the first two text-count columns.
        laws = prefix.generation(tr,model,x[first],frames[first],sound[first])
        for key,rec in prefix_law.items():
            if rec["feasible"]:
                result[key] = check(laws,rec)
    for name in ("original","archive"):
        if name not in both:
            continue
        seen = both[name]
        model = personal.models(tr,seen[0])
        context = seen[2]+seen[3]
        laws = personal.output(model,[context[i] for i in first])
        for key,rec in personal_law["rules"].items():
            if key.startswith(name+"_") and rec["feasible"]:
                result[key] = check(laws,rec)
    return result


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("cache",type=Path)
    cli.add_argument("extra",type=Path)
    cli.add_argument("personal",type=Path)
    cli.add_argument("--prefix",type=Path)
    cli.add_argument("--history",type=Path)
    args = cli.parse_args()
    prefix_lock = json.loads(args.prefix.read_text()) if args.prefix else None
    lock = json.loads(args.personal.read_text())
    bags,both,_,digest = observed(args.cache,args.extra,args.history,lock["history"])
    assert digest == lock["history"]
    print(json.dumps(audit(bags,both,prefix_lock,lock),allow_nan=False))
