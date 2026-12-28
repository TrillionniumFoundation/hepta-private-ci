"""Read back public aggregates only, including all fitted arms and the inverse-link invariants."""
import hashlib
import json
from pathlib import Path
import math


def read(name):
    return json.loads(Path(name).read_bytes())


def check(ok):
    if not ok:
        raise ValueError("English experiment")


def sha(k):
    return hashlib.sha256(Path(k).read_bytes()).hexdigest()


def verify():
    data = read("ewt-data.json")
    check(data["prompts"] == 14 and data["parser"] == sha("ewt_data.py") and data["plan"] == sha("EWT.md"))
    for k, n in zip(("train", "dev", "test"), (751373, 1594, 1587)):
        x = data["corpora"][k]
        check(x["windows"] == n and x["excluded"] == 0 and
              x["sentences"]+x["short"]+x["repeated"] == x["total"])
    fit, ref, score = (read("ewt-"+key+".json") for key in ("fits", "count", "eval"))
    for r in (fit, ref, score):
        check(all(sha(k) == v for k, v in r["sources"].items()))
    check(len(fit["models"]) == 12 and fit["steps"] == 1024 and fit["batch"] == 256)
    for seed in (6101, 6102, 6103):
        a = [row for name, row in fit["models"].items() if name.endswith(str(seed))]
        check(len(a) == 4 and all(len({r[k] for r in a}) == 1 for k in ("order", "initial")))
        for r in a:
            check(r["size"] == 34552 and r["initial"] != r["final"] and r["trace"][-1]["step"] == 1024)
    for split, n, docs in (("all", 1587, 315), ("novel", 1418, 307)):
        check(score["doc_overlap"] == 0 and score[split]["docs"] == docs)
        for name, row in score["means"].items():
            main = row[split]
            check(main["n"] == n)
            if name in ("prior", "count"):
                arms = [ref["marginal"]["test"][name]]
            else:
                b, kind = name.split("_")
                tag = "linked" if kind == "linked" else "action"
                k = "risk" if tag == "linked" else kind
                arms = [fit["models"][f"{b}_{k}_{i}"]["test"][tag] for i in (6101, 6102, 6103)]
            for label, v in main["means"].items():
                val = sum(r[split]["means"][label] for r in arms)/len(arms)
                check(abs(val-v) < 1.e-12 and math.isfinite(v) and v >= 0.)
                check(abs(sum(main["dates"][label])/4.-v) < 1.e-11)
        for b in ("centered", "leak"):
            raw, inv = [score["means"][b+"_"+tag][split]["means"] for tag in ("risk", "linked")]
            check(raw["accuracy"] == inv["accuracy"] and raw["exact"] == inv["exact"])
        for pair, r in score[split]["log"].items():
            a, b = pair.split("-vs-")
            x, y = [score["means"][k][split]["means"]["log"] for k in (a, b)]
            check(abs(x-y-r["delta"]) < 1.e-12 and r["interval"][0] <= r["interval"][1])
    print("English score replay passed")


if __name__ == "__main__":
    verify()
