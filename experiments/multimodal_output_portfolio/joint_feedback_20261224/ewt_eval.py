"""Aggregate held-out risk forecasts, paired by test document. No model selection."""
from pathlib import Path
import json
import os
import numpy as np
from av_data import digest, dump
from ewt_data import BLOBS, exclusions, normalize, matrix
from ewt_fit import jobs
from ewt_score import corpus, undo, rows, summary
from resource_opt import require


def clusters(data, root):
    prompts = {k[:16] for k in exclusions(os.environ["CREMA"])}
    seen, groups, earlier = set(), [], set()
    keep = []
    for split in BLOBS:
        doc = None
        for s in (root/f"en_ewt-ud-{split}.conllu").read_text().splitlines():
            if s.startswith("# newdoc id = "):
                doc = s.partition(" = ")[2]
                if split != "test":
                    earlier.add(doc)
            if s.startswith("# text = "):
                v = normalize(s.partition(" = ")[2])
                if len(v) >= 16 and not any(k in v for k in prompts) and v not in seen:
                    seen.add(v)
                    if split == "test":
                        require(doc, "document ID")
                        groups.append(doc)
                        keep.append(v[:16])
    require(np.array_equal(matrix(keep).reshape(-1, 16), data["test"]), "test alignment")
    labels, inverse = np.unique(groups, return_inverse=True)
    return inverse, len(earlier & set(labels))


def paired(group, series, select):
    uniq, labels = np.unique(group[select], return_inverse=True)
    rng = np.random.default_rng(62061)
    n = len(uniq)
    counts = np.bincount(labels)
    mass = rng.multinomial(n, np.ones(n)/n, 4096)
    total = mass @ counts
    def interval(diff):
        v = diff[select].mean(1)
        sums = np.bincount(labels, v)
        means = mass @ sums/total
        return dict(delta=float(v.mean()), interval=np.quantile(means, [.025, .975]).tolist(),
                    lower_docs=int((sums < 0).sum()), higher_docs=int((sums > 0).sum()))
    pairs = [("count", "prior")]
    for body in ("centered", "leak"):
        prefix = body+"_"
        pairs.extend((prefix+x, prefix+y if y != "count" else y)
                     for x, y in (("log", "count"), ("linked", "risk"), ("linked", "log")))
    pairs.extend(("centered_"+k, "leak_"+k) for k in ("log", "risk", "linked"))
    return dict(docs=n, log={a+"-vs-"+b: interval(series[a]["log"]-series[b]["log"]) for a, b in pairs})


def run(root):
    data = corpus()
    group, shared = clusters(data, root)
    files = ["ewt-fits.json", "ewt-count.json"]
    neural, count = [json.loads(Path(k).read_bytes()) for k in files]
    require(all(digest(k) == v for source in (neural, count) for k, v in source["sources"].items()), "source")
    pred = {}
    def add(key, q, expected):
        r = rows(q, data["test"][:, 8:])
        s = summary(r, data["test_novel"])
        require(all(abs(y-expected["all"]["means"][k]) < 1.e-12 for k, y in s["all"]["means"].items()),
                "test replay")
        pred.setdefault(key, []).append(r)
    prior = np.array(count["prior"])
    add("prior", np.broadcast_to(prior, (len(group), 4, 8, 27)), count["marginal"]["test"]["prior"])
    require(digest(root/"count.npz") == count["predictions"], "count forecasts")
    with np.load(root/"count.npz", allow_pickle=False) as d:
        add("count", d["test"], count["marginal"]["test"]["count"])
    for body, objective, seed in jobs():
        name = f"{body}_{objective}_{seed}"
        rec = neural["models"][name]
        file = root/(name+".npz")
        require(digest(file) == rec["predictions"], "neural forecasts")
        with np.load(file, allow_pickle=False) as d:
            q = d["test"]
            add(body+"_"+objective, q, rec["test"]["action"])
            if objective == "risk":
                z = undo(q)
                require(np.array_equal(q.argmax(-1), z.argmax(-1)), "decision")
                add(body+"_linked", z, rec["test"]["linked"])
    avg = {k: {tag: np.mean([r[tag] for r in rows_], 0) for tag in rows_[0]} for k, rows_ in pred.items()}
    out = dict(doc_overlap=shared, means={k: summary(r, data["test_novel"]) for k, r in avg.items()},
               all=paired(group, avg, np.ones(len(group), bool)), novel=paired(group, avg, data["test_novel"]),
               sources={k: digest(k) for k in files+["ewt_eval.py"]})
    for key in ("all", "novel"):
        print(key, out[key]["docs"], shared)
        for k, record in out["means"].items():
            print(k, [round(x, 7) for x in record[key]["means"].values()])
        for k, r in out[key]["log"].items():
            print(k, [round(x, 7) for x in (r["delta"], *r["interval"])])
    dump(Path("ewt-eval.json"), out)


if __name__ == "__main__":
    run(Path(os.environ["EWT_ROOT"]))
