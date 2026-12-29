"""Paired conclusions summarized without treating repeated model sizes as distinct events."""
import argparse
import itertools
import json
import numpy as np
import compare_heads as c
from compare_heads import ROOT, WIDTH, need, hist


def analyze():
    metrics = json.loads((ROOT/"RESULTS.json").read_bytes())
    paths = metrics["results"]
    rec, rows, _ = c.sources()
    report = {}
    for tag in ("short","long"):
        cost, _, _, _ = rec[tag,"0.1B"]
        result = {"fp32":{}, "q24":{}}
        sides = c.experts(rows[tag],tag)
        values = {}
        for kind in c.DTYPES:
            models = paths[kind][tag]["models"]
            level = result[kind]
            base = {}
            projected = {}
            for size in WIDTH:
                old = rec[tag,size][3] if (tag,size) in rec else c.supplement(size)
                p = c.encode(old,kind)
                base[size] = hist.alerts(c.decode(p,kind),cost)
                projected[size] = {key:c.decode(score,kind) for key,score,raw
                                   in c.cases(p,sides,kind,cost) if not key.startswith("raw_")}
            values[kind] = projected
            level["parent_decision_disagreements_between_sizes"] = {
                a+"_vs_"+b:int((base[a]!=base[b]).sum()) for a,b in itertools.combinations(WIDTH,2)}
            level["strict_leave_one_out_improvements_all_sizes"] = []
            level["comparisons"] = {}
            for key in projected["0.1B"]:
                all_scores = np.stack([projected[name][key] for name in WIDTH])
                audits = [models[name]["methods"][key] for name in WIDTH]
                if all(r["loo_range"][1] < 0 and r["alarm_flips"] == 0 for r in audits):
                    level["strict_leave_one_out_improvements_all_sizes"].append(key)
                level["comparisons"][key] = dict(
                    differing_scores_across_parent_sizes=int((np.ptp(all_scores,axis=0)>0).sum()),
                    brier=[r["brier"] for r in audits],
                    delta_range=[min(r["delta"] for r in audits), max(r["delta"] for r in audits)],
                    delete_one_range=[min(r["loo_range"][0] for r in audits),max(r["loo_range"][1] for r in audits)],
                    event_brier=[r["event_brier"] for r in audits])
            # Excludes raw unprotected alternatives.
            level["lowest_by_size"] = {name:min(projected[name],key=lambda k:models[name]["methods"][k]["brier"])
                                        for name in WIDTH}
        result["maximum_score_change_across_formats"] = float(max(
            np.max(abs(p-values["q24"][size][key])) for size,item in values["fp32"].items()
            for key,p in item.items()))
        result["maximum_brier_change_across_formats"] = float(max(
            abs(paths["fp32"][tag]["models"][size]["methods"][key]["brier"]-
                paths["q24"][tag]["models"][size]["methods"][key]["brier"])
            for size,item in values["fp32"].items() for key in item))
        result["decision_flips_across_formats"] = int(sum(
            np.count_nonzero(hist.alerts(p,cost) != hist.alerts(values["q24"][size][key],cost))
            for size,item in values["fp32"].items() for key,p in item.items()))
        report[tag] = result
    kept = sorted(set.intersection(*(set(item[kind]["strict_leave_one_out_improvements_all_sizes"])
                                     for item in report.values() for kind in c.DTYPES)))
    return dict(results=report, robust_descriptive_only=kept, admitted=0,
                numeric_threshold_words={
                    str(k):dict(q24=list(c.bounds(k,"q24")),
                                fp32=[f"{v.view('u4'):08x}" for v in c.bounds(k,"fp32")])
                    for k in (1,5)})


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--create",action="store_true")
    args=ap.parse_args()
    output=analyze()
    dest=ROOT/"SUMMARY.json"
    if args.create:
        with dest.open("x") as f:
            print(json.dumps(output,indent=2,allow_nan=False),file=f)
    need(json.loads(dest.read_bytes())==output, "summary mismatch")
    print("descriptive", output["robust_descriptive_only"])
    for tag, row in output["results"].items():
        print(tag,row["fp32"]["lowest_by_size"],row["maximum_brier_change_across_formats"])
        for key,r in row["fp32"]["comparisons"].items():
            print(key,*(f"{v:.7f}" for v in r["brier"]),r["differing_scores_across_parent_sizes"],
                  [round(v,7) for v in r["delete_one_range"]])
