"""Independent exact replay of the released AER selections. No learning code or NumPy."""
import csv
from fractions import Fraction
from hashlib import sha256
import io
import itertools
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
SCALE=16777216
TIMES=(1,4)
DIRECT=("last","slope","season","ridge")


def check(value):
    if not value:
        raise ValueError("external replication failed")


def fraction(n,d):
    return int(Fraction(n,d))


def predict(values,model):
    (a,b,c,d),heads=model
    memories=[values[0],values[0]]
    for value in values:
        gaps=[x-value for x in memories]
        memories=[fraction(value*1024+u*gaps[0]+v*gaps[1],1024) for u,v in ((a,b),(c,d))]
        yield [value+fraction((m-value)*w,4096) for m,w in zip(memories,heads,strict=True)]


def compare(truth,pred,start,end):
    errors=[Fraction(0),Fraction(0)]
    for t,row in enumerate(pred):
        if t<start:
            continue
        if t>=end:
            break
        for idx,h in enumerate(TIMES):
            if t+h<end:
                delta=Fraction(row[idx],SCALE)-truth[t+h]
                errors[idx]+=delta*delta
    return [value/(2*(end-start-h)) for value,h in zip(errors,TIMES,strict=True)]


def basic(seq,period,controls):
    history=[seq[0]]*max(5,period)
    for x in seq:
        history.append(x)
        obs=[SCALE,*history[-1:-5:-1]]
        inc=[fraction(sum(a*b for a,b in zip(obs,row,strict=True)),SCALE) for row in controls]
        yield dict(last=[x,x],slope=[x+h*(x-history[-2]) for h in TIMES],
                   season=[history[-1-period+h] for h in TIMES],ridge=[x+v for v in inc])


def mean(values):
    seq=list(values)
    return sum(seq)/len(seq)


def one(root,k,meta,lock,observed):
    data=(root/(k+".csv")).read_bytes()
    check(sha256(data).hexdigest()==meta["raw_sha256"])
    col=[Fraction(r[meta["column"]]) for r in csv.DictReader(io.StringIO(data.decode()))]
    n=len(col)
    a,b=(n*40)//100,(n*70)//100
    check(lock["split"]==dict(n=n,a=a,b=b))
    bottom,top=min(col[:a]),max(col[:a])
    truth=[(x-bottom)/(top-bottom) for x in col]
    values=[(x*SCALE+Fraction(1,2))//1 for x in truth]
    limit=lambda v:sorted((-4*SCALE,v,4*SCALE))[1]
    clipped=list(map(limit,values))
    check(len([x for x in values[b:] if abs(x)>4*SCALE])==observed["clipped_C"])
    check(observed["forecasts"]==[n-b-1,n-b-4])
    check(max(map(abs,values))<=12*SCALE)
    refs=list(basic(values,meta["season"],lock["ridge"]))
    b_scores,c_scores={},{}
    for control in DIRECT:
        series=[q[control] for q in refs]
        b_scores[control]=mean(compare(truth,series,a,b))
        check(str(b_scores[control])==lock["B"][control])
        c_scores[control]=mean(compare(truth,series,b,n))
        check(float(c_scores[control])==observed["controls"][control])
    check(min(DIRECT,key=b_scores.get)==lock["control"])
    c_scores["selected"]=c_scores[lock["control"]]
    check(float(c_scores["selected"])==observed["controls"]["selected"])
    rows=[]
    c_scores["oracle"]=min(c_scores.values())
    for i,programs in enumerate(lock["slots"]):
        costs=dict(c_scores)
        for code,item in programs.items():
            for method,field,seq in (("original","original",clipped),("widened","original",values),
                                     ("reselected","reselected",values)):
                data=item[field]
                forecasts=list(predict(seq,data["model"]))
                if method!="widened":
                    check(str(mean(compare(truth,forecasts,a,b)))==data["B"])
                heads=compare(truth,forecasts,b,n)
                loss=mean(heads)
                check(float(loss)==observed["starts"][i][code][method])
                costs[code+method]=loss
                if code=="0" and method=="widened":
                    costs.update(step1=heads[0],step4=heads[1])
        rows.append(costs)
    return rows


def characterize(delta):
    signs=list(itertools.product((-1,1),repeat=len(delta)))
    as_good=sum(sum(a*v for a,v in zip(s,delta,strict=True))<=sum(delta) for s in signs)
    return dict(delta=float(mean(delta)),wins=sum(x<0 for x in delta),ties=delta.count(0),
                sign_flips_leq=as_good,out_of=len(signs),omit_one_max=float(max(
                    mean(delta[:i]+delta[i+1:]) for i in range(len(delta)))))


def main(root):
    read=lambda f:json.loads((ROOT/f).read_bytes())
    lock=read("wide_external_lock.json")
    report=read("wide_external_runs.json")
    check(sha256((ROOT/"wide_external_lock.json").read_bytes()).hexdigest()==report["lock"])
    rows={k:one(root,k,v,lock["sources"][k],report["sources"][k])
          for k,v in read("wide_inputs.json").items()}
    summaries=[]
    for i in range(2):
        items=[v[i] for v in rows.values()]
        metrics={k:float(mean(v[k] for v in items)) for k in sorted(items[0])}
        audit={k:characterize([v["0widened"]-v[k] for v in items])
               for k in (*DIRECT,"selected","oracle","3widened","0original")}
        for k in (*DIRECT,"selected"):
            check(audit[k]["delta"]==report["comparison"]["0"][i]["direct"][k]["mean_delta"])
        check(audit["0original"]["delta"]==report["comparison"]["0"][i]["fixed"]["mean_delta"])
        summaries.append(dict(average=metrics,contrasts=audit,
            excluding_saturated_vs_last=float(mean(v[i]["0widened"]-v[i]["last"] for k,v in rows.items()
                if not report["sources"][k]["clipped_C"]))))
    return dict(sources=len(rows),check_C=len(rows)*(5+2*2*3),check_B=len(rows)*(4+2*2*2),
                starts=summaries,code=sha256(Path(__file__).read_bytes()).hexdigest(),
                input_report=sha256((ROOT/"wide_external_runs.json").read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),indent=2,sort_keys=True))
