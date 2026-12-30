"""Paired comparisons on unchanged task scores. Only aggregate counts leave the host."""
from pathlib import Path
import sys,json,types,math,hashlib
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_hold as hold,sgd_eval as sg
from turn_trial import digest,require,decide
PINS=dict(dev="bddd6488f0519734b71e1ad11284657a8bef9307cd81c7fa8514f01d7098cbc5",
          test="3abf7afbae921a932b73c10d1a68ef64a45f741bb80d2c9f13ba635812c43a27")
ART="ef4f48822cf21a02b28f6f008a9e2e0c6c50ff0b1d1653a7d529fde75fafeccc"


def load(name):
    return json.loads((HERE/name).read_bytes())


def at(split):
    f=HERE/f"turn_hold_{split}_seal.json"
    report=load(f"turn_hold_{split}_result.json")
    require(digest(f)==report["seal"]==PINS[split],"seal")
    record=load(f.name)
    require(record["split"]==report["split"]==split and record["lock"]==hold.verify(),"source")
    require(report["gates"]==decide(report["counts"]) and not report["gates"]["passed"],"gate")
    return record,report["counts"]


def correct(y,x,p):
    match=(p==y and not x["unknown"])
    return match and (not y["commit"] or (p["intent"]=="set" and x["executed"] is not None and x["executed"]==p["time"]))


def sign(win,loss):
    n=win+loss
    return min(1.,2*sum(math.comb(n,k) for k in range(min(win,loss)+1))/(2**n))


def compare(folder,cache,split):
    record,counts=at(split)
    rows={}
    for arm,r in record["reports"].items():
        path=folder/(arm+".jsonl")
        require(digest(path)==r["predictions_sha256"],"prediction digest")
        lines=path.read_bytes().splitlines()
        require(len(lines)==r["user_turns"]+2,"rows")
        rows[arm]=iter(lines[1:-1])
    params=types.SimpleNamespace(cache=cache,split=split,shards=None,limit=None)
    stats={k:Counter(dict(win=0,loss=0,changed=0,non_target_win=0,non_target_loss=0,
              better=0,worse=0,same=0)) for k in rows}
    totals=Counter()
    singles=Counter()
    missed=Counter()
    for d in sg.dataset(params):
        scores=Counter()
        n=0
        for y,x in sg.references(d,split):
            preds={k:json.loads(next(v)) for k,v in rows.items()}
            matches={k:correct(y,x,p) for k,p in preds.items()}
            yes=matches["theta"]
            target=y["intent"] is not None
            n+=int(target)
            if target:
                for k,good in matches.items():
                    scores[k]+=good
                    totals[k]+=good
                if y["commit"]:
                    missed["total"]+=1
                    missed["without_accept"]+=y["reply"]!="accept"
                if preds["theta"]["commit"] and not y["commit"]:
                    singles["target"]+=1
                    singles["previous_confirm"]+=x["confirmed"]
                    singles["ref_accept"]+=y["reply"]=="accept"
                    singles["pred_accept"]+=preds["theta"]["reply"]=="accept"
                    singles["correct_slot"]+=preds["theta"]["time"]==y["time"]
                    singles["ref_correction"]+=y["correct"]
            for k,good in matches.items():
                a=stats[k]
                a["changed"]+=preds["theta"]!=preds[k]
                if target:
                    a["win"]+=yes and not good
                    a["loss"]+=good and not yes
                else:
                    a["non_target_win"]+=yes and not good
                    a["non_target_loss"]+=good and not yes
        if n:
            for k,a in stats.items():
                delta=scores["theta"]-scores[k]
                a["better" if delta>0 else "worse" if delta<0 else "same"]+=1
    for k,a in stats.items():
        require(totals[k]==counts[k]["exact_target_turn"] and next(rows[k],None) is None,"exact totals")
        require(a["win"]-a["loss"]==totals["theta"]-totals[k],"decomposition")
        require(a["better"]+a["worse"]+a["same"]==counts[k]["target_dialogues"],"support")
        a["two_sided_sign_p"]=sign(a["better"],a["worse"])
    return dict(vs=stats,false_commit=singles,calls=missed)


def synthetic():
    answers=HERE/"turn_late_blind.jsonl"
    record=HERE/"turn_late_predictions.json"
    d=hold.summarize(answers,record,ART)
    require(d==load("turn_late_results.json"),"synthetic")
    y=[json.loads(line) for line in answers.read_bytes().splitlines()]
    require([[q["history"],q["utterance"]] for q in y]==load("turn_late_topics.json") and
        digest(HERE/"turn_late_topics.json")==hold.TOPICS,"order")
    q=load(record.name)
    require(q["theta"]==load("turn_late_theta.json") and
            digest(HERE/"turn_late_theta.json")=="96b2e037cb0e3265b0c4c17986d90a21ae768a6b0e433dbb627af01343704377","Android")
    good=set(d["counts"]["theta"]["errors"])
    def report(k):
        bad=set(d["counts"][k]["errors"])
        return dict(win=len(bad-good),loss=len(good-bad))
    p=q["theta"]
    req=[i for i,r in enumerate(y) if r["expected"]["commit"]]
    return dict(vs={k:report(k) for k in q},
        proposed=[i for i,a in enumerate(p) if a["commit"]],
        correct_clock=sum(p[i]["time"]==y[i]["expected"]["time"] for i in req),
        dropped=sum(p[i]["intent"] is None for i in req),
        reply_missing=sum(p[i]["reply"] is None for i in req),
        openings=len(req))


if __name__=="__main__":
    a=dict(late=synthetic())
    for s in ("dev","test"):
        a[s]=compare(Path(sys.argv[1])/("turn-hold-"+s),Path(sys.argv[2]),s)
    print(json.dumps(a,sort_keys=True))
