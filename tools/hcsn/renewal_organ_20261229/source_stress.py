"""Same external source, different official partitions. No write from labels."""
import argparse
import json
from pathlib import Path
from scipy.stats import binomtest

import feedback_cells as fc
import feedback_bound as split
import directional as dr
import transfer_seal as ts
import terminal_cpu
import home_field

R=Path(__file__).resolve().parent
check=fc.check


def pin():
    table=ts.identity()
    for name in ["source_stress.py","directional.py","feedback_bound.py",
                 "weights/directional.json","weights/feedback_split_weights.json"]:
        table[name]=fc.sha(R/name)
    return table


def documents(folder):
    # These partitions were physically in the prior combined file. They played
    # no part in feedback collection and are used here solely as probes.
    data=json.loads(ts.source(folder/"data_full.json",ts.CLINC))
    return {k:data[k] for k in ("val","train")}


def write(path,s):
    with path.open("x") as f:
        json.dump(s,f,sort_keys=True,separators=(",",":"))
        f.write("\n")


def predict(folder,output):
    engine=fc.h.CarryNative()
    fields=json.loads((R/"weights/directional.json").read_text())
    guards=json.loads((R/"weights/feedback_split_weights.json").read_text())
    active=json.loads((R/"weights/feedback_cells.json").read_text())["fields"]
    receipt={"pins":pin(),"partitions":{},"authority":False}
    for key,items in documents(folder).items():
        texts=[s for s,_ in items]
        original,_=ts.inference(texts,engine,True)
        result={}
        for w in (7,64):
            prior=original["home" if w==64 else "v2"]
            heads=dr.predict(texts,prior,fields[str(w)],w,engine)
            check(heads["unconditional"]==original["adapted" if w==64 else "v3"],"base")
            fields_split=split.load_splits(guards,w)
            views=[frozenset(fc.cues(fc.canonical(s))) for s in texts]
            ids=split.predict(w,views,prior,active[str(w)],fields_split,engine)[0]
            if w==7:
                check(ids==heads["unconditional"],"unexpected seven-way split")
            else:
                heads["split"]=ids
            heads["prior"]=prior
            result[str(w)]={k:bytes(a).hex() for k,a in heads.items()}
        receipt["partitions"][key]=result
    for part,heads in receipt.pop("partitions").items():
        for w,v in heads.items():
            # Keep individual files below the size of a large monolithic prediction.
            name="stress_"+part+"_"+w+".json"
            write(output/name,v)
            receipt[name]=fc.sha(output/name)
    receipt["calls"]=engine.calls
    write(output/"stress_index.json",receipt)


def scores(corpus,known,second,more,output):
    ix=output/"stress_index.json"
    stamp=json.loads(ix.read_text())
    check(stamp["pins"]==pin() and not stamp["authority"],"sealed program")
    exclude={fc.address(fc.canonical(s)) for batches in
             (fc.batches7(known,second),fc.batches64(more)) for _,rows in batches for s,_,_ in rows}
    exclude.update(fc.address(fc.canonical(s)) for s in ts.source(
                   corpus/"seq.in",ts.SNIPS[0]).splitlines())
    exclude.update(fc.address(fc.canonical(s)) for s,_ in ts.clinc(corpus/"data_full.json"))
    result={}
    joint={w:{} for w in (7,64)}
    for part,docs in documents(corpus).items():
        before=len(exclude)
        keep=[]
        for i,(s,label) in enumerate(docs):
            key=fc.address(fc.canonical(s))
            if key not in exclude:
                keep.append(i)
                exclude.add(key)
        result[part]=dict(total=len(docs),unique=len(keep),seen_before=before)
        for width,names,mapping in [(7,terminal_cpu.NAMES,ts.M7),(64,home_field.build()[0],ts.M64)]:
            k="stress_"+part+"_"+str(width)+".json"
            check(stamp[k]==fc.sha(output/k),"predictions")
            heads={n:bytes.fromhex(v) for n,v in json.loads((output/k).read_text()).items()}
            check(all(len(v)==len(docs) for v in heads.values()),"lengths")
            ids=[i for i in keep if docs[i][1] in mapping]
            y=[names.index(mapping[docs[i][1]]) for i in ids]
            values={a:[r[i] for i in ids] for a,r in heads.items()}
            result[part][str(width)]=dr.assess(y,values["prior"],values)
            for arm,rows in {**values,"gold":y}.items():
                joint[width].setdefault(arm,[]).extend(rows)
    total={}
    for width,d in joint.items():
        y=d.pop("gold")
        tests=dr.assess(y,d["prior"],d)
        for t in tests.values():
            rec=t["vs_base"]
            n=rec["wins"]+rec["losses"]
            rec["paired_p"]=binomtest(rec["wins"],n).pvalue if n else 1.
            rec["passes"]=bool(not rec["losses"] and rec["net"]>0 and rec["paired_p"]<.025)
        total[width]=tests
    return dict(index=fc.sha(ix),total=total,partitions=result,
                primary_accepted=all(total[k]["match"]["vs_base"]["passes"] for k in (7,64)),
                same_external_source_as_previous=True,production_admission=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("corpus",type=Path)
    p.add_argument("output",type=Path)
    modes=p.add_subparsers(dest="phase",required=True)
    modes.add_parser("predict")
    s=modes.add_parser("score")
    for name in ("known","second","more"):
        s.add_argument(name,type=Path)
    args=p.parse_args()
    if args.phase=="predict":
        predict(args.corpus,args.output)
    else:
        print(json.dumps(scores(args.corpus,args.known,args.second,args.more,args.output),
                         indent=2,sort_keys=True))
