"""Read all completed 275 units and freeze predictions before the owner scores them."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys
import time

from room_data import check,digest,encode
from site_data import HERE,read,write
from site_native import Q,SIZES,keep
from linear_native import D,U,Linear
from readout_model import design,fit_arm,reference
from bikes_native import ARMS,SEEDS,checked_batch,frame,load,model,pin
from bikes_unit import manifest
from bikes_deps import ready


def custody(path,report):
    files = {p.relative_to(path).as_posix():digest(p.read_bytes()) for p in sorted(path.rglob("*"))
             if p.is_file() and p!=path/"terminal.json"}
    size = sum((path/k).stat().st_size for k in files)
    check(len(files)==report["files"] and pin(files)==report["custody"] and
          report["payload_bytes"]==size and size+len(encode(report))<=2**29,"unit custody")
    costs = report["scope"]
    check(costs["period"]==costs["quota"] and costs["peak"]<=costs["max_memory"]==2**31
          and 0<report["elapsed_ns"]<1200*10**9,"unit budget")
    expected = Counter()
    for h in report["history"]:
        expected.update(h["train"])
    check(dict(expected)==report["native_counts"],"training costs")
    calls = read(path/"native/calls.json")
    check(pin(calls)==report["native_calls"] and len(calls)==sum(expected[k] for k in SIZES),
          "native population")
    names = Counter()
    for i,(kind,arg,answer,code) in enumerate(calls):
        slot = path/"native"/f"native-{i:04d}-{kind}"
        x = (slot/"begin").read_bytes()
        buf = (slot/"result").read_bytes()
        n,m = SIZES[kind]
        check(len(x)==n and len(buf)==4+n+m+192 and digest(x)==arg and
              buf[36:36+n]==x and digest(buf[100+n:100+n+m])==answer and
              int.from_bytes(buf[:4],"little")==m==code,"recorded numerical transport")
        names[kind] += 1
    check(all(names[k]==expected[k] for k in SIZES),"call budget")
    return size+len(encode(report))


def stage(path,roster,rows):
    receipt = read(path/"receipt.json")
    request,reply = read(path/"request"),read(path/"return")
    check(request["models"]==roster and request["samples"]==rows and
          receipt["request"]==reply["request"]==pin(request) and
          receipt["result"]==digest((path/"return").read_bytes()) and
          receipt["heads"]==reply["heads"] and reply["authority"]=="DENY_ALL" and
          receipt["rows"]==reply["forwards"]==len(rows) and
          [r["row"] for r in reply["records"]]==[r["row"] for r in rows],"stage evidence")
    scores = [r["scores"] for r in reply["records"]]
    check(pin(scores)==receipt["pred"] and receipt["scores"]==len(rows)*len(roster),"stage scores")
    return receipt,list(map(list,zip(*scores,strict=True)))


def loss(p,y):
    return sum((a-Q*b)**2 for a,b in zip(p,y,strict=True))


def eligible(unit,path,src,schedule,views):
    arm,seed = ARMS[unit//8],SEEDS[unit%8]
    report = read(path/"terminal.json")
    check(report["unit"]==unit and report["arm"]==arm and report["seed"]==seed and
          pin(src)==report["source"] and report["schedule"]==pin(schedule)==pin(read(path/"schedule.json"))
          and len(report["history"])==2,"roster or schedule")
    retained = custody(path,report)
    first = schedule["initial"]
    q,k = first["query_q24"],first["key_q24"]
    models = [model(arm,seed,"start",first["theta_q24"])]
    closed,heads = [],[]
    for g,h in enumerate(report["history"],1):
        d = path/f"g{g}"
        e = read(d/"entrants.json")
        p,c = e["parent"],e["candidate"]
        check(h==read(d/"closed.json") and h["g"]==e["generation"]==g and
              h["entry"]==pin(e) and p==models[-1] and pin(p)==h["parent"] and pin(c)==h["candidate"]
              and (q,k,seed,arm,src["exe"])==(e["q"],e["k"],e["seed"],e["arm"],e["exe"])
              and e["train"]==pin(views[f"train{g}"]) and e["train_labels"]==pin(views[f"train{g}_labels"])
              and e["charge"]==h["train"] and h["method"]==e["method"],"generation link")
        roster = [p] if c is None or c==p else [p,c]
        selected,scores = stage(d/"selection",roster,views[f"select{g}"])
        val = [loss(v,views[f"select{g}_labels"]) for v in scores]
        chosen = int(len(val)>1 and val[1]<val[0])
        verdict = "FailedNoCandidate" if c is None else ("Adopt" if chosen else "NoUpdate")
        check(selected["entry"]==pin(e) and selected["loss_q48"]==h["losses"]==val and
              h["receipt"]==pin(selected) and selected["chosen"]==chosen and
              selected["decision"]==h["verdict"]==verdict and selected["selected"]==roster[chosen]
              and h["head"]==selected["selected_head"]==selected["heads"][chosen] and
              h["version"]==pin(roster[chosen]),"strict decision")
        if g==1:
            heads.append(selected["heads"][0])
        check(heads[-1]==selected["heads"][0],"physical parent")
        models.append(roster[chosen])
        heads.append(h["head"])
        hot,hot_scores = stage(d/"use",[models[-1]],views[f"use{g}"])
        cold,cold_scores = stage(d/"cold",[models[-1]],views[f"use{g}"])
        check(hot==cold and hot_scores==cold_scores and h["use"]==pin(hot) and
              hot["entry"]==pin(selected) and hot["heads"]==[heads[-1]] and
              h["future_of_validation"]==hot["pred"] and hot["rows"]==16,"selected reads")
        totals = [sum(col) for col in scores]
        closed.append(dict(decision=verdict,method=h["method"],losses=val,receipt=pin(selected),
                           validation_sums=totals,theta_changed=(c is not None and p["theta"]!=c["theta"]),
                           readback=pin(hot),candidate=pin(c),selected=pin(models[-1])))
    retention,scores = stage(path/"retention",[models[-1]],views["select1"])
    check(retention["entry"]==pin(selected) and retention["heads"]==[heads[-1]] and
          retention["loss_q48"]==report["retention_q48"]==loss(scores[0],views["select1_labels"]),
          "retention link")
    return dict(unit=unit,arm=arm,seed=seed,q=q,k=k,models=models,heads=heads,events=closed,
                retention=report["retention_q48"],training=report["native_counts"],
                elapsed_ns=report["elapsed_ns"],scope=report["scope"],files=report["files"]+1,
                retained=retained,terminal=pin(report),custody=report["custody"])


def forecast(record,rows,exe,oracle,dst):
    dst.mkdir()
    distinct,heads,idx = [],[],[]
    for m,h in zip(record["models"],record["heads"],strict=True):
        if m not in distinct:
            distinct.append(m)
            heads.append(h)
        i = distinct.index(m)
        check(h==heads[i],"identity")
        idx.append(i)
    streams = [[] for _ in distinct]
    records = []
    for start in (0,175):
        part = rows[start:start+175]
        q,k = record["q"],record["k"]
        data,reply,batch,events = checked_batch(exe,part,distinct,q,k)
        check(batch["heads"]==heads,"physical transfer heads")
        keep(dst/f"in{start}",data)
        keep(dst/f"out{start}",reply)
        records.append([digest(data),digest(reply)])
        for r,ev in zip(part,events,strict=True):
            for j,(m,t) in enumerate(zip(distinct,ev["scores"],strict=True)):
                check(oracle.forward_and_eligibility(frame(r,m,q,k))["score"]==t,"future score")
                streams[j].append(t)
    record.update(forecasts=[streams[i] for i in idx],unique_heads=len(distinct),transport=records)


def controls(views,oracle,libs):
    t = views["train1"]+views["train2"]
    y = views["train1_labels"]+views["train2_labels"]
    test = views["future"]
    ridge = fit_arm(6,design(t,oracle)[6],y)
    kernel = Linear(libs)
    p = [kernel.score(ridge["weights"],r,D)*(Q//U) for r in design(test,oracle)[6]]
    freq = round(Fraction((sum(y)+1)*Q,len(y)+2))
    return dict(model=ridge,native=kernel.audit(),n=len(t),positive=sum(y),
                scores=dict(half=[Q//2]*len(test),frequency=[freq]*len(test),trend=p))


def run(exe,abi,ref,wheel,folder,units,libs,out):
    start = time.monotonic_ns()
    dst = Path(out)
    dst.mkdir()
    src = manifest(exe)
    check(encode(src)==encode(read(HERE/"bikes_frozen.json")),
          "frozen source")
    views = {Path(f).stem:load(folder,Path(f).stem) for f in read(HERE/"bikes_views.json")["pins"]}
    check(len(views["future"])==350 and len(views)==11,"population")
    deps = ready(ref,wheel)
    oracle = reference(abi)
    rows = []
    for unit in range(56):
        path = Path(units)/f"unit{unit:02d}"
        schedule = deps.schedule.schedule(SEEDS[unit%8])
        rows.append(eligible(unit,path,src,schedule,views))
    check(len({r["terminal"] for r in rows})==56,"terminal roster")
    print("verified all terminal units",flush=True)
    baselines = controls(views,oracle,libs)
    files = {}
    for i in range(14):
        part = rows[4*i:4*i+4]
        for r in part:
            forecast(r,views["future"],exe,oracle,dst/f"unit{r['unit']:02d}")
        file = f"bikes_stream{i:02d}.json"
        write(dst/file,part)
        files[file] = pin(part)
        print(file,len(encode(part)),flush=True)
    check(pin(manifest(exe))==pin(src),"post-read identity")
    program = {k:digest((HERE/k).read_bytes()) for k in
               ("bikes_transfer.py","bikes_assess.py","linear_build.json")}
    report = dict(source=pin(src),program=program,files=files,controls=baselines,
                  inputs=pin(views["future"]),heads=sum(r["unique_heads"] for r in rows),
                  elapsed_ns=time.monotonic_ns()-start,units=len(rows))
    write(dst/"bikes_transfer.json",report)
    print("ready",pin(report),flush=True)


if __name__=="__main__":
    run(*sys.argv[1:])
