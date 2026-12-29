"""Score the already committed predictions against a separately issued trial seed."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from issuer import N, Q, S, canonical, digest, feature, geometry, issue, need, prior_row, save, secret_row, test_dates
from hia import pack, sse

MODELS = ("prior", "linear", "uniform", "ridge", "positive")
REGIONS = {"early": (0,32), "inside": (32,160), "late": (160,192), "all": (0,192)}
GROUPS = {"smooth": range(12), "rough": range(12,24), "all": range(24)}


def integer_result(q, x):
    # Separate quotient and remainder reference.
    raw = sum(i*j for i,j in zip(q, x, strict=True))
    d, r = divmod(raw, Q)
    return d + int(2*r > Q or (2*r == Q and d % 2 == 1))


def stats(raw, indices, region):
    table = {}
    for arm in MODELS:
        v = [raw[j]["sse_q122"][region][arm] for j in indices]
        pos = [raw[j]["sse_q122"][region]["positive"] for j in indices]
        need(all(z > 0 for z in v), "zero comparison SSE")
        table[arm] = dict(sse=sum(v)/S**2, positive_over_arm=sum(pos)/sum(v),
                          wins=sum(x<y for x,y in zip(pos,v)), ties=sum(x==y for x,y in zip(pos,v)),
                          losses=sum(x>y for x,y in zip(pos,v)), worst=max(x/y for x,y in zip(pos,v)))
    return table


def score(g, feed, pred, audit, seed):
    need(issue(g, seed) == feed, "observation reconstruction")
    need(audit["observation_sha256"] == pred["observation_sha256"] == digest(canonical(feed))
         and audit["prediction_sha256"] == digest(canonical(pred)), "locked bytes")
    hidden = [secret_row(g, seed, i) for i in range(24)]
    dates = test_dates(feed["rows_sha256"])
    need(pred["dates"] == dates and len(pred["rows"]) == len(audit["rows"]) == 24,
         "prediction schema")
    prior = prior_row(g)
    x = [feature(g["rates"], t) for t in dates]
    train = [feature(g["rates"], t) for t in g["train_dates"]]
    keep = [feature(g["rates"], t) for t in g["retained_dates"]]
    output = []
    for i, q in enumerate(hidden):
        item = pred["rows"][i]
        predictions = {name: item[name]["predictions"] for name in MODELS if name != "prior"}
        predictions["prior"] = pred["prior"]["predictions"]
        truth = [integer_result(q, h) for h in x]
        y = feed["responses"][i]
        need(y == [integer_result(q, h) for h in train], "visible readouts")
        need(all(len(v) == 192 for v in predictions.values()), "all dates")
        diag = {}
        for name in ("prior", "positive", "uniform", "ridge"):
            w = prior if name == "prior" else item[name]["weights"]
            need(sum(w) == Q and predictions[name] == [integer_result(w, h) for h in x],
                 "independent output reconstruction")
            fits = [integer_result(w, h) for h in train]
            drift = max(abs(integer_result(w,h)-integer_result(prior,h)) for h in keep)
            diag[name] = dict(l1_to_true=sum(abs(a-b) for a,b in zip(w,q))/Q, min_weight=min(w),
                              negative=sum(a < 0 for a in w), max_anchor_shift_q61=drift,
                              train_sse_q122=sse(fits, y), l2_squared_q96=sse(w,prior))
        a = audit["rows"][i]
        w = item["positive"]["weights"]
        d = diag["positive"]
        need(digest(pack(w)) == a["row_sha256"] and a["max_anchor_shift_q61"] == d["max_anchor_shift_q61"]
             and d["train_sse_q122"] == a["train_sse_q122"]
             and d["l2_squared_q96"] == a["update_squared_q96"]
             and a["prior_train_sse_q122"] == diag["prior"]["train_sse_q122"], "native audit")
        errors = {region: {name: sse(values[start:end], truth[start:end])
                  for name, values in predictions.items()} for region, (start,end) in REGIONS.items()}
        output.append(dict(index=i, diagnostics=diag, sse_q122=errors))
    groups = {name: {region:stats(output, ix, region) for region in REGIONS} for name,ix in GROUPS.items()}
    better = {name: all(groups[k]["all"][name]["positive_over_arm"] < 1 for k in ("smooth","rough"))
              for name in MODELS if name != "positive"}
    return dict(rows=output, by_group=groups, two_group_advantages=better,
                predict_sha256=digest(canonical(pred)), observations_sha256=digest(canonical(feed)),
                hia_sha256=digest(canonical(audit)), seed_sha256=digest(seed),
                finite_gate=(all(a["passed"] for a in audit["rows"]) and audit["all_passed"]
                             and groups["all"]["all"]["prior"]["wins"] == 24))


if __name__ == "__main__":
    docs = Path(sys.argv[1])
    load = lambda name: json.loads((docs / name).read_bytes())
    g = geometry(docs / "GEOMETRY.json")
    seed = bytes.fromhex((docs / "REVEAL.txt").read_text().strip())
    result = score(g, load("OBSERVATIONS.json"), load("PREDICTIONS.json"), load("NATIVE.json"), seed)
    save(sys.argv[2], canonical(result))
    print("score SHA256", digest(canonical(result)), result["finite_gate"])
