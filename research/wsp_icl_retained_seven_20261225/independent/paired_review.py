"""Paired descriptive aggregation of the independently rescored text records."""
import json
from pathlib import Path
from review import sha, CLOUD, REPLAY, OUT

def main():
    review=json.loads((OUT/"REVIEW.json").read_text())
    assert review["qualified"] and review["input_hashes"]["GENERATIONS.json"]==sha(CLOUD/"GENERATIONS.json")
    assert review["input_hashes"]["RESULT.json"]==sha(CLOUD/"RESULT.json")
    result=json.loads((CLOUD/"RESULT.json").read_text())
    generations={g["label"]:g for g in json.loads((CLOUD/"GENERATIONS.json").read_text())}
    rows=[]
    task_keys={r["run"]:(r["task"],r["seed"]) for r in result["runs"]}
    for entry in result["runs"]+result["ablations"]:
        key=task_keys[entry["run"]]
        for c in entry["conditions"]:
            label=c["label"];wording=label.rsplit("/",1)[1]
            current=generations[label];baseline=generations["base/"+str(key)+"/"+wording]
            row={"run":entry["run"],"mode":entry.get("mode","full"),"wording":wording,"n":c["n"]}
            for rule in ["author","strict"]:
                a=baseline[rule+"_correct"];b=current[rule+"_correct"]
                gained=sum(y and not x for x,y in zip(a,b));lost=sum(x and not y for x,y in zip(a,b))
                row[rule]={"base_correct":sum(a),"edited_correct":sum(b),"gained":gained,"lost":lost,
                           "gain_pp":100*(gained-lost)/len(a)}
            rows.append(row)
    rewritten=[r for r in rows if r["mode"]=="full" and r["wording"]!="train"]
    observations={"strict_positive_rewritten_conditions":sum(r["strict"]["gain_pp"]>0 for r in rewritten),
                  "strict_zero_rewritten_conditions":sum(r["strict"]["gain_pp"]==0 for r in rewritten),
                  "author_positive_rewritten_conditions":sum(r["author"]["gain_pp"]>0 for r in rewritten),
                  "rewritten_conditions":len(rewritten),
                  "conditions_with_strict_original_correct_loss":[r for r in rows if r["strict"]["lost"]>0]}
    report={"schema":"hepta-icl-independent-paired-review-v1","review_sha256":sha(OUT/"REVIEW.json"),
            "source_sha256":sha(Path(__file__)),"rows":rows,"observations":observations,
            "new_model_calls":0,"new_parameter_edits":0,"new_optimizer_updates":0,
            "scope":"Fixed paired generation conditions; no new candidate selection or generalization beyond these retained inputs/templates."}
    (OUT/"PAIRED_REVIEW.json").open("x").write(json.dumps(report,indent=2)+"\n")
    print(json.dumps(observations,indent=2))
if __name__=="__main__":main()

