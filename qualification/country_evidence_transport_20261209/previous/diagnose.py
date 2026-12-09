"""Fit a label-free logit offset on training inputs and only then score holdout."""
from pathlib import Path
import hashlib,json,statistics,tarfile
from collections import Counter
p=Path(__file__).resolve().parent
def dump(path,x):path.write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
source=p/"NATIVE_AND_BACKEND_ORIGINALS.tar.gz"
assert hashlib.file_digest(source.open("rb"),"sha256").hexdigest()=="3e4d228f834d8560136de65975fe613ec78ee7c1acb7ba4b79191b9b20314aa5"
with tarfile.open(source) as tf:
    obs=[json.loads(v) for v in tf.extractfile("results/observations.jsonl").read().decode().splitlines()]
train=[r for r in obs if r["split"]=="train"]
def fit(rows,d):
    return [statistics.mean(r[d]["scores"][i] for r in rows) for i in range(4)]
offsets={d:fit(train,d) for d in ("initial","after")}
dump(p/"uncorrected_training_offsets.json",{"labels_read_during_fit":0,"training_ids":[r["id"] for r in train],"offsets":offsets})
# A separate read after the frozen offset file is created.
truth=json.loads((p/"score_only.json").read_text())
held=[r for r in obs if r["split"]=="test"]
def best(scores):return "ABCD"[max(range(4),key=lambda i:scores[i])]
def margin(scores,i):return scores[i]-max(v for k,v in enumerate(scores) if k!=i)
rows=[]
for r in held:
    y=truth[r["id"]]["answer"];item={"id":r["id"],"truth":y,"visible":len(r["initial_tool"]["rows"])}
    for stage in ("initial","after"):
        s=r[stage]["scores"];adj=[v-b for v,b in zip(s,offsets[stage])];i="ABCD".index(y)
        item[stage]={"raw":best(s),"centered":best(adj),"raw_true_margin":margin(s,i),"centered_true_margin":margin(adj,i)}
    rows.append(item)
summary={}
for count in ("all",4,3,2):
    cohort=[r for r in rows if count=="all" or r["visible"]==count]
    q={"n":len(cohort)}
    for method in ("raw","centered"):
        a=[x["initial"][method]==x["truth"] for x in cohort];b=[x["after"][method]==x["truth"] for x in cohort]
        change=[x["after"][method+"_true_margin"]-x["initial"][method+"_true_margin"] for x in cohort]
        q[method]={"initial_correct":sum(a),"after_correct":sum(b),"corrected":sum(not x and y for x,y in zip(a,b)),"harmed":sum(x and not y for x,y in zip(a,b)),"margin_increased":sum(x>0 for x in change),"margin_decreased":sum(x<0 for x in change),"paired_true_margin_change_mean":statistics.mean(change),"paired_true_margin_change_median":statistics.median(change),"initial_predictions":dict(Counter(x["initial"][method] for x in cohort)),"after_predictions":dict(Counter(x["after"][method] for x in cohort))}
    summary[str(count)]=q
dump(p/"mechanism_results.json",{"summary":summary,"cases":rows,"source_commit":"06181a53f0c4e41db67c22dc0ff8d941f87d05db"})
print(json.dumps(summary))
