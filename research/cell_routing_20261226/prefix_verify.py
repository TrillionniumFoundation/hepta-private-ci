"""Audit prior vectors, score summaries, causal bounds and full test coverage."""
import json
from pathlib import Path
import math

from chapter_replication import SEEDS,HERE,digest,check
from chapter_score import PANELS,LOCALES
from prefix_experiment import PLAN,SCORE,TRAIN,TEST,EXPERTS
from prefix_evaluate import REFS,PROPOSAL,KEYS,ALL,GROUPS,METHODS

STREAMS = "ccf1198d3abd3eabea792fa83ad2e261c6d894d230b26e6d627c12fbf633a163"
RESULT = "e899cfb593afade13519447b422d3e84b4a49860106034521ac4fd242cf681db"


def read(name,h):
    path = HERE/name
    check(digest(path)==h,"id "+name)
    return json.loads(path.read_bytes())


def verify():
    raw = read("prefix_streams.json",STREAMS)
    trial = read("prefix_results.json",RESULT)
    old = read("chapter_scores.json",SCORE)
    check(raw["plan"]==trial["plan"]==PLAN and trial["streams"]==STREAMS and
          raw["scores"]==SCORE and raw["train"]==TRAIN and trial["refs"]==list(REFS)
          and trial["names"]==list(ALL) and trial["proposal"]==PROPOSAL and
          raw["experts"]==list(EXPERTS) and trial["share"]==1/64,"binding")
    for f,h in {**trial["script"],"prefix_experiment.py":raw["script"]}.items():
        check(digest(HERE/f)==h,f)
    for k in PANELS:
        check({f:raw["groups"][k][f] for f in old["panels"][k]}==old["panels"][k],"inputs")
    n = raw["paired"]
    check(n["total"]-n["remove_ids"]-n["remove_texts"]-n["remove_short"]==n["retained"]==2631,
          "pair denominator")
    check(len(trial["timings_ns"])==4*len(KEYS)*len(GROUPS),"times")
    max_error = 0.
    slack = 1.e6
    y = {}
    obs = {s:{} for s in SEEDS}
    requests = targets = matched = 0
    for a,r,(seed,k) in zip(raw["rows"],trial["rows"],
                            [(s,k) for s in SEEDS for k in KEYS],strict=True):
        check((r["seed"],r["key"])==(a["seed"],a["key"])==(seed,k),"case")
        check(raw["groups"][k]["targets"]==a["targets"] and
              (k not in TEST or raw["groups"][k]["rows"]==n["retained"]),"coverage")
        targets += a["targets"]
        requests += raw["groups"][k]["rows"]
        vals = dict(zip(ALL,r["nll"],strict=True))
        check(all(v>0 and math.isfinite(v) for v in vals.values()),"loss")
        if k in PANELS:
            ref = old["rows"][SEEDS.index(seed)]
            base = ref["static"][k]["scores"]+[ref["arms"][x]["results"][k]["nll"]
                                                for x in EXPERTS[3:]]
            base += [ref["arms"]["default"]["results"][k]["mixed"]]
            for name,b in zip((*EXPERTS,"pair8_equal"),base,strict=True):
                check(abs(vals[name]-b)<1.e-11,"old score")
                matched += 1
        for group,m in GROUPS.items():
            best,one,exact,err,regret,gap = r["proof"][group]
            check(0<one<=best+1.e-9 and best<=min(vals[EXPERTS[i]] for i in m)+1.e-9,"oracle")
            check(err<=2.e-7 and abs(exact-vals[group+"_posterior"])<2.e-10 and
                  regret<math.log(len(m))+2.e-7 and gap>=-2.e-7,"code length")
            max_error = max(max_error,err)
            slack = min(slack,gap)
        check([vals[PROPOSAL]<vals[x] for x in REFS]==r["wins"],"directions")
        obs[seed][k] = vals
        y[seed,k] = r["wins"]
    paired = {}
    for name in REFS:
        p = trial["paired"][name]
        loss = sum((obs[s][k][name]-obs[s][k][PROPOSAL])*raw["groups"][k]["targets"]
                   for s in SEEDS[1:] for k in TEST)
        check(p["n"]==n["retained"]==p["wins"]+p["ties"]+p["losses"] and
              abs(loss-p["total"])<1.e-6 and abs(loss/p["n"]-p["mean"])<1.e-8 and
              p["deleted"][0]<=p["mean"]<=p["deleted"][1],"source sum")
        paired[name] = round(loss/sum(raw["groups"][k]["targets"]*3 for k in TEST),9)
    groups = {}
    for name,keys in (("primary",("reset",*LOCALES)),("extra",TEST),("carry",("carry",))):
        cells = [(s,k) for s in SEEDS[1:] for k in keys]
        scores = [y[c] for c in cells]
        groups[name] = dict(n=len(cells),all=sum(map(all,scores)),
            each=dict(zip(REFS,map(sum,zip(*scores)),strict=True)),
            original=sum(all(y[SEEDS[0],k]) for k in keys),
            other_all={g+"_"+m:sum(all(obs[s][k][g+"_"+m]<obs[s][k][v] for v in REFS)
                       for s,k in cells) for g in GROUPS for m in METHODS})
    avgs = {k:[round(sum(obs[s][k][v] for s in SEEDS[1:])/3,7) for v in ALL] for k in KEYS}
    timing = [sum(p[i] for p in trial["timings_ns"][3::4]) for i in (0,1)]
    model = {k:sum(t[k] for t in raw["predict_ns"]) for k in raw["predict_ns"][0]}
    return dict(plan=PLAN,source=STREAMS,result=RESULT,groups=groups,
           vector_checks=matched,requests=requests,targets=targets,expert_scores=targets*7,
           per_source=paired,average_by_seed=avgs,names=ALL,minimum_slack=slack,
           maximum_marginal_error=max_error,full_aggregate_ns=timing,expert_ns=model,
           authorized_live_use=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,separators=(",",":"),allow_nan=False))
