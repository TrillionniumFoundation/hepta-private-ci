"""Independent source, likelihood-alignment and pairwise estimation checks."""
from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent
results, scores = map(Path,sys.argv[1:])
load=lambda p:json.loads(p.read_text())
with (ROOT/"source/gapminder-health-income.csv").open() as stream:
    values={r["country"]:Decimal(r["health"]) for r in csv.DictReader(stream)}
tasks=load(ROOT/"tasks.json")
assert len(tasks)==36
assert len({c for t in tasks for c in t["display_order"]})==72
raw=[json.loads(line) for line in (results/"observations.jsonl").read_text().splitlines()]
scored=load(scores/"per_case.json")
events=[json.loads(line) for line in (results/"operations.jsonl").read_text().splitlines()]
begun=[(e["id"],e["order"],e["state"]) for e in events if e["event"]=="begin"]
done=[(e["id"],e["order"],e["state"]) for e in events if e["event"]=="done"]
assert begun==done and len(done)==len(set(done))==288
completed=[e for e in events if e["event"]=="done"]
assert [e["calls"]["head"] for e in completed]==list(range(1,289))
assert [e["calls"]["model"] for e in completed]==list(range(1,289))
counts=Counter()
alignment=0.
for task,r,v in zip(tasks,raw,scored,strict=True):
    a,b=task["exact_country"],task["interval_country"]
    x,y=int(100*values[a]),int(100*values[b])
    lo,hi=y//500*500,y//500*500+500
    assert r["reads"]["initial"]["row"]==[a,x,b,lo,hi]
    assert r["reads"]["value"]["row"]==[b,y]
    assert r["reads"]["difference"]["row"]==[a,b,x-y]
    truth=a if (x>y)==(task["direction"]=="higher") else b
    assert x!=y and v["truth"]==truth
    for order,states in r["orders"].items():
        for stage,s in states.items():
            assert hashlib.sha256(s["prompt"].encode()).hexdigest()==s["context_sha256"]
            assert {a,b}==set(s["teacher_forced_scores"])
            lens=[]
            for nm,q in s["teacher_forced_scores"].items():
                m=statistics.mean(q["logp"])
                assert all(math.isfinite(w) and w<=0 for w in q["logp"])
                assert math.isclose(m,q["mean"],abs_tol=1e-12)
                assert math.isclose(sum(q["logp"]),q["sum"],abs_tol=1e-9)
                lens.append(len(q["ids"]))
            assert s["true_tokens"]==2*s["prefix_length"]+sum(lens)
            assert s["padded_tokens"]==2*(s["prefix_length"]+max(lens))
            counts.update(forwards=1,sequences=2,input_tokens=s["true_tokens"],
                          padded=s["padded_tokens"],scored_tokens=sum(lens))
        direct=v["decisions"][order]["raw"]
        adjusted=v["decisions"][order]["calibrated"]
        for condition in ("value","difference"):
            raw_change=direct[condition]["truth_margin"]-direct["initial"]["truth_margin"]
            adjusted_change=adjusted[condition]["truth_margin"]-adjusted["initial"]["truth_margin"]
            alignment=max(alignment,abs(raw_change-adjusted_change))
assert alignment<1e-12
total=load(results/"costs.json")
for k,name in [("forwards","model_calls"),("sequences","sequences"),("input_tokens","input_tokens"),("padded","padded_tensor_tokens"),("scored_tokens","scored_continuation_tokens")]:
    assert counts[k]==total[name]
out={"verified_cases":36,"verified_actuals":dict(counts),"max_calibrated_vs_raw_paired_margin_error":alignment}
(scores/"independent_audit.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out))
