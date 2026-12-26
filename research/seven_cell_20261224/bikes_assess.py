"""Score locked predictions, retain the paired table, and decompose validation errors."""
from collections import Counter
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import read,HERE
from site_native import Q
from bikes_native import ARMS,SEEDS,pin
from bikes_data import raw,bit

N = 350


def predictions(folder,freeze):
    meta = read(folder/"bikes_transfer.json")
    check(pin(meta)==freeze,"wrong prediction freeze")
    src = read(HERE/"bikes_frozen.json")
    check(pin(src)==meta["source"] and all(digest((HERE/k).read_bytes())==v for k,v in
          {**src["source"],**meta["program"]}.items()),"program binding")
    views = read(HERE/"bikes_views.json")
    check(views["pins"]["future.json"]==meta["inputs"],"future view")
    rows = []
    for k,v in sorted(meta["files"].items()):
        block = read(folder/k)
        check(pin(block)==v,"forecast block")
        rows.extend(block)
    check(meta["units"]==len(rows)==56 and len(set(r["terminal"] for r in rows))==56,"roster")
    for i,r in enumerate(rows):
        check((r["unit"],r["seed"],r["arm"])==(i,SEEDS[i%8],ARMS[i//8]) and
              len(r["forecasts"])==len(r["heads"])==len(r["models"])==3 and
              len(r["events"])==2 and r["unique_heads"]==len(set(r["heads"])),"population")
        check(r["forecasts"][0]==rows[i%8]["forecasts"][0],"common parent scores")
        for g,e in enumerate(r["events"]):
            val = e["losses"]
            accept = len(val)==2 and val[1]<val[0]
            check((e["decision"]=="Adopt")==accept and e["selected"]==pin(r["models"][g+1]),
                  "validation verdict")
            if not accept:
                check(all(r[k][g]==r[k][g+1] for k in ("forecasts","heads","models")),
                      "unchanged physical streams")
    return meta,rows,views


def score(x,y):
    check(len(x)==len(y)==N and all(type(p)==int and 0<=p<=Q for p in x),"probability")
    bins = [[0,0,0] for _ in range(10)]
    sq = 0
    for p,t in zip(x,y,strict=True):
        sq += (p-Q*t)**2
        z = bins[min(9,10*p//Q)]
        z[0] += 1
        z[1] += p
        z[2] += t
    return dict(q48=sq,brier=sq/(N*Q**2),mean=sum(x)/(N*Q),
                ece=sum(abs(a-b*Q) for n,a,b in bins)/(N*Q))


def audit(rows,views):
    reports = {}
    for arm in ARMS:
        batch = [r for r in rows if r["arm"]==arm]
        cases = []
        for g in range(2):
            events = [r["events"][g] for r in batch]
            positives = views["spans"][f"select{g+1}"]["positive"]
            valid = [e for e in events if len(e["losses"])==2]
            n = len(valid)
            res = dict(g=g+1,positive=positives,paired=n,
                       verdicts=dict(Counter(e["decision"] for e in events)),
                       changed=sum(e["theta_changed"] for e in events))
            if n:
                # Multiply every raw sum of squares by 64 to compare without division.
                mean_change = [(b-positives*Q)**2-(a-positives*Q)**2
                               for a,b in (e["validation_sums"] for e in valid)]
                change = [64*(e["losses"][1]-e["losses"][0]) for e in valid]
                centered = [d-m for d,m in zip(change,mean_change,strict=True)]
                den = n*(64*Q)**2
                res.update(parent=sum(e["validation_sums"][0] for e in valid)/(64*n*Q),
                           candidate=sum(e["validation_sums"][1] for e in valid)/(64*n*Q),
                           delta=sum(change)/den,level=sum(mean_change)/den,shape=sum(centered)/den,
                           level_worse=sum(v>0 for v in mean_change),
                           centered_better=sum(v<0 for v in centered))
            cases.append(res)
        reports[arm] = cases
    cost = Counter()
    methods = {}
    for r in rows:
        cost.update(r["training"])
        cost.update(seconds_ns=r["elapsed_ns"],cpu_usec=r["scope"]["cpu_usec"],
                    retained=r["retained"],files=r["files"],validation=sum(
                    64*len(e["losses"]) for e in r["events"]),next_use=32,cold=32,retention=64,
                    transfer_scores=len(set(r["heads"]))*N,transfer_forwards=N)
        act = methods.setdefault(r["arm"],Counter())
        act.update(seconds_ns=r["elapsed_ns"],cpu_usec=r["scope"]["cpu_usec"],
                   retained=r["retained"],**r["training"])
    return dict(validation=reports,totals=dict(cost),by_method=methods,
                peak=max(r["scope"]["peak"] for r in rows),max_ns=max(r["elapsed_ns"] for r in rows),
                max_storage=max(r["retained"] for r in rows))


def assess(meta,rows,views,y):
    check(len(y)==N and set(y)<={0,1},"outcomes")
    controls = {k:score(x,y) for k,x in meta["controls"]["scores"].items()}
    check(set(controls)=={"half","frequency","trend"},"controls")
    result = audit(rows,views)
    table = []
    for r in rows:
        raw = [score(x,y) for x in r["forecasts"]]
        table.append(dict(unit=r["unit"],seed=r["seed"],arm=r["arm"],
                          q48=[a["q48"] for a in raw],ece=[a["ece"] for a in raw],
                          mean=[a["mean"] for a in raw],
                          retention_q48=r["retention"]-min(r["events"][0]["losses"])))
    methods = {}
    for a in ARMS:
        batch = [r for r in table if r["arm"]==a]
        totals = [sum(r["q48"][j] for r in batch) for j in range(3)]
        intervals = [[r["q48"][j+1]-r["q48"][j] for r in batch] for j in range(2)]
        methods[a] = dict(sums=totals,brier=[v/(8*N*Q**2) for v in totals],
                          ece=[sum(r["ece"][j] for r in batch)/8 for j in range(3)],
                          mean=[sum(r["mean"][j] for r in batch)/8 for j in range(3)],
                          improvements=[sum(z<0 for z in b) for b in intervals],
                          reversals=[sum(z>0 for z in b) for b in intervals],
                          retention_delta=sum(r["retention_q48"] for r in batch)/(8*64*Q**2))
    final = methods["hia_local"]["sums"][2]
    targets = {k:r["sums"][2] for k,r in methods.items() if k!="hia_local"}
    targets.update({k:r["q48"]*8 for k,r in controls.items()})
    targets["own_first"] = methods["hia_local"]["sums"][1]
    check(len(targets)==10,"primary comparisons")
    return dict(freeze=pin(meta),outcomes=y,positives=sum(y),n=N,controls=controls,paired=table,
                methods=methods,primary_margin_q48={k:v-final for k,v in targets.items()},
                passed=all(final<v for v in targets.values()),**result)


if __name__=="__main__":
    folder = Path(sys.argv[1])
    locked = predictions(folder,sys.argv[2])
    if len(sys.argv)==4:
        data = raw(sys.argv[3])
        y = [bit(data,i) for i in range(672,1022)]
    else:
        y = read(HERE/"bikes_results.json")["outcomes"]
    sys.stdout.buffer.write(encode(assess(*locked,y)))
