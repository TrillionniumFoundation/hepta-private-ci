"""Replay diagnostic Plasticity metrics using only the standard library and published aggregates."""
from pathlib import Path
from hashlib import sha256
import json, re
if __package__:
    from . import verify_order as base
else:
    import verify_order as base

HERE=Path(__file__).resolve().parent
need=base.need


def digest(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def verify(rep=None):
    archive=json.loads((HERE/"order_results.json").read_bytes())
    base.verify(archive)
    h=[dict(context=r["context"],loss=[p[0] for p in r["replay"][:8]],seal=r["seal"]) for r in archive["rows"]]
    if rep is None:
        rep=json.loads((HERE/"plastic_results.json").read_bytes())
    need(rep["source"]=="cd79f5edd17f6e50c24c00702c6d1b12644d28ad" and
         rep["history"]==digest(h) and rep["admission"] is False and
         rep["independent_observer"] is False and rep["device_actions"]==0,"scope")
    need(rep["base"]=="09e412f5df0b6fd3966f20b2134d96221b313e810995edd7b866deb9ff0a2157","parent")
    need(rep["editor"]==digest([sha256((HERE/k).read_bytes()).hexdigest() for k in (
              "plastic_port.py","plastic_port.rs","ORDER_FROZEN.sha256")]+[rep["base"]]),"editor")
    v=rep["native"]
    need(len(rep["rows"])==32 and v["authority"]=="DENY_ALL","number of stages")
    for k in ("calls","cold_replayed","committed","cross_case_rejections","stale_evidence_rejections",
              "structural_checks","vm_only_rejections"):
        need(v[k]==32,k)
    need(v["missing_metric_rejections"]==160 and all(v[k] is True for k in
            ("ece_fixture_rejected","far_fixture_rejected","wrong_family_rejected",
             "wrong_journal_frontier_rejected")),"negative controls")
    weights=[[0]*8 for _ in range(4)]
    gains=[]
    totals=[0]*5
    state=rep["warm14"]
    for i,r in enumerate(h[:-1]):
        low=min(r["loss"])
        child=[[a+(1+3*(k==r["context"]))*(b-low) for a,b in zip(line,r["loss"])]
               for k,line in enumerate(weights)]
        def gain(row):
            k=row["context"]
            return row["loss"][base.choose(weights[k])]-row["loss"][base.choose(child[k])]
        gains.append(gain(h[i+1]))
        if i>=14:
            y=rep["rows"][i-14]
            loss=sum(gain(p)<0 for p in h[:i+1])
            ppm=loss*1000000//(i+1)
            size=4*sum(x!=z for a,b in zip(weights,child) for x,z in zip(a,b))
            metric=[1000000*int(gains[-1]>0),1000000-ppm,ppm,1000000,size<<32]
            need(y==dict(case=i,choice=base.choose(child[r["context"]]),before=state,after=y["after"],
                  metric=metric,next_gain=gains[-1],past=i+1,lost=loss,bytes=size),"row "+str(i))
            need(re.fullmatch("[0-9a-f]{64}",state) and y["after"]!=state and
                 re.fullmatch("[0-9a-f]{64}",y["after"]),"transition")
            state=y["after"]
            totals=[a+b for a,b in zip(totals,metric)]
        weights=child
    neg=[x<=0 for x in gains[:14]]
    need(rep["historical_calibration"]==dict(calibration=digest([h[:15],gains[:14]]),
         rejection=digest(neg),ece=sum(neg)*1000000//14,far=1000000) and sum(neg)>0,"calibration")
    need(totals==v["metric_sums"],"aggregate")
    elapsed=rep["run_specific"]["observations"]
    need(len(elapsed)==32 and all(obs["elapsed_us"]>=obs["latency"]>0 and obs["rss"]>0 and
         obs["confidence"]==1000000 for obs in elapsed),"timing")
    latencies=sorted(obs["latency"] for obs in elapsed)
    a=gains[14:]
    return dict(cheaper=sum(x>0 for x in a),tied=a.count(0),dearer=sum(x<0 for x in a),
                saved=sum(a),write_bytes=totals[-1]>>32,p95_us=latencies[30],p99_us=latencies[31],
                p95_pass=latencies[30]<=1000000,p99_pass=latencies[31]<=5000000)


if __name__=="__main__":
    print(verify())
