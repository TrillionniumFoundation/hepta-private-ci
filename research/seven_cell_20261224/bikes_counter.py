"""Fold each selected parent and all 96 rejected proposals; compare only after locking."""
from fractions import Fraction as F
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import Q,keep
from site_compact import Fold
from bikes_native import ARMS,load,pin
from bikes_assess import N,predictions


def freeze(folder,libs,output):
    doc = read(HERE/"bikes_shadow.json")
    check(doc["source"]==digest((HERE/"bikes_shadow.py").read_bytes()),"source")
    meta,rows,views = predictions(HERE,doc["parent"])
    shadow = []
    for f,s in sorted(doc["files"].items()):
        items = read(HERE/f)
        check(pin(items)==s and len(items)==24,"24 pairs")
        shadow.extend(items)
    data = load(folder,"future")
    check(pin(data)==meta["inputs"],"grid")
    engine = Fold(libs)
    parents = []
    pairs = []
    def run(r,m):
        t = m["theta"]
        v = [engine.coefficients(a) for a in (r["q"],r["k"],t[:12],t[12:24])]
        return [engine.score(x["values"],(v,t[24])) for x in data]
    for r in rows[:8]:
        v = run(r,r["models"][0])
        check(v==r["forecasts"][0],"folded parent")
        parents.append(v)
    for r,s in zip(rows[8:],shadow,strict=True):
        i = r["unit"]
        check(s["unit"]==i and len(s["models"])==2 and
              r["forecasts"]==[parents[i%8]]*3,"pair identity")
        rejected = []
        for m,e in zip(s["models"],r["events"],strict=True):
            check(pin(m)==e["candidate"] and e["decision"]=="NoUpdate","original candidate")
            rejected.append(run(r,m))
        check(pin(list(zip(*rejected,strict=True)))==s["scores"],"folded rejected scores")
        pairs.append(rejected)
    keep(Path(output),encode(pairs))
    return dict(pairs=pin(pairs),shadow=pin(doc),predictions=doc["parent"],parents=pin(parents),
                coefficients=engine.calls,macs=engine.macs,scores=N*(len(parents)+2*len(pairs)))


def offsets(total,positives):
    return round(F(positives*Q-total,64))


def loss(p,y,shift=0):
    return sum((min(Q,max(0,v+shift))-t*Q)**2 for v,t in zip(p,y,strict=True))


def evaluate(saved):
    lock = read(HERE/"bikes_fold.json")
    outcome = read(HERE/"bikes_results.json")
    meta,rows,views = predictions(HERE,lock["predictions"])
    check(pin(saved)==lock["pairs"] and lock["shadow"]==pin(read(HERE/"bikes_shadow.json")) and
          outcome["freeze"]==pin(meta),"comparison binding")
    y = outcome["outcomes"]
    table = []
    for r,streams in zip(rows[8:],saved,strict=True):
        control = r["forecasts"][0]
        for g,(proposal,event) in enumerate(zip(streams,r["events"],strict=True),1):
            positives = views["spans"][f"select{g}"]["positive"]
            a,b = [offsets(z,positives) for z in event["validation_sums"]]
            base = loss(control,y)
            check(base==outcome["paired"][r["unit"]]["q48"][0],"same loss")
            table.append(dict(unit=r["unit"],arm=r["arm"],g=g,offset=[a,b],parent=base,
                              proposed=loss(proposal,y),corrected_parent=loss(control,y,a),
                              corrected_proposed=loss(proposal,y,b),
                              validation_frequency=loss([positives*(Q//64)]*N,y)))
    return dict(outcome=pin(outcome),evidence=pin(lock),pairs=table,summary=summarize(table))


def summarize(table):
    def group(batch):
        a = [u["proposed"]-u["parent"] for u in batch]
        b = [u["corrected_proposed"]-u["corrected_parent"] for u in batch]
        means = {k:sum(u[k] for u in batch)/(len(batch)*N*Q**2) for k in
                 ("parent","proposed","corrected_parent","corrected_proposed","validation_frequency")}
        return dict(n=len(batch),protection=sum(v>0 for v in a),missed=sum(v<0 for v in a),
                    corrected_better=sum(v<0 for v in b),corrected_worse=sum(v>0 for v in b),
                    means=means)
    return {str(g):{a:group([r for r in table if r["g"]==g and (a=="all" or r["arm"]==a)])
                    for a in ("all",*ARMS[1:])} for g in (1,2)}


if __name__=="__main__":
    if len(sys.argv)==4:
        result = freeze(*sys.argv[1:])
    else:
        result = evaluate(read(sys.argv[1]))
    sys.stdout.buffer.write(encode(result))
