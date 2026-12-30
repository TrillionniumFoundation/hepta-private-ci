"""Directly written lexical field patch on the four-event 0.1B stem.

The host writes the supplied coefficients, measures retention and can choose
between the two states. It never fits a weight or executes a proposed action.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha1,sha256
import json
from pathlib import Path
import shutil
import tempfile
import numpy as np
from scipy.stats import binomtest
import cell_workbench as cell

HERE=Path(__file__).resolve().parent
SOURCE=HERE/"weights/intent_overlay.json"
PINS=dict(known=("2ab04b8803900b6d9f8a92fd3ebb8a5803d2a78d","b86c4e060ff09fc8a44441a7895194bef577b415"),
          next=("73a30322be9f41b5b1ed02d58a13f67f5590d141","4b7e9b39a727534438021418adda4f78e4244d9d"))
check=cell.tc.check
names=cell.tc.NAMES


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def corpus(directory,split,column):
    b=(directory/("seq.in","label")[column]).read_bytes()
    check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==PINS[split][column],"corpus")
    return b.decode("utf8").splitlines()


def create(root,dest):
    patch=json.loads(SOURCE.read_text())
    check(sha(root/"intent.npz")==patch["source"]==cell.PINS["intent.npz"],"parent vocabulary")
    with np.load(root/"intent.npz",allow_pickle=False) as old:
        bank={k:old[k] for k in old.files}
    rows={str(tok):row.copy() for tok,row in zip(bank["tokens"],bank["weights"],strict=True)}
    start=len(rows)
    changed=set()
    for role,value,words in patch["rows"]:
        check(type(value) is int and 0<value<=31,"alphabet")
        for phrase in words.split():
            key=phrase.replace("_"," ")
            j=names.index(role)+7*int("_" in phrase)
            row=rows.setdefault(key,np.zeros(14,dtype="u1"))
            if row[j]<value:
                row[j]=value
                changed.add((key,j))
    bank["tokens"]=np.array(sorted(rows))
    bank["weights"]=np.stack([rows[t] for t in bank["tokens"]])
    with dest.open("xb") as fp:
        np.savez(fp,**bank)
    return dict(previous=start,features=len(rows),changed_positions=len(changed),
                changed_by_intent=dict(Counter(names[k%7] for _,k in changed)),
                payload=sha256(bank["weights"].tobytes()).hexdigest(),manifest=sha(SOURCE))


@contextmanager
def candidate(root):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        for name in ("0.1B.npz","stable_clock.npz"):
            shutil.copyfile(root/name,path/name)
        info=create(root,path/"intent.npz")
        yield path,info


def forward(path,controls,requests,native):
    engine=cell.h.CarryNative() if native else cell.h.CarryAssembly()
    params,last,order,raw=cell.encode(requests,path,controls)
    state=cell.execute(engine,params,last,controls)
    recovered=cell.decode(state,controls)
    truth=np.rint(32*raw).astype("i8")
    check(np.array_equal(recovered,truth),"message lost")
    labels=cell.route(engine,recovered,order,path).reshape(-1)
    direct=truth.reshape(-1,2,2,7).sum(axis=(1,2))
    check(np.array_equal(labels,order[direct[:,order].argmax(axis=1)]),"direct disagreement")
    rec=dict(labels=labels.tolist(),engine=engine.backend,calls=engine.calls,
             terminal=sha256(state.tobytes()).hexdigest(),direct_disagreement=0,
             stored=truth.size,recovery_errors=0)
    return truth.reshape(-1,28),rec


def seal(root,folder,split,dest,native,previous):
    stem=cell.load(root)
    lines=corpus(folder,split,0)
    old,baseline=forward(root,stem,lines,native)
    with candidate(root) as (path,change):
        new,edited=forward(path,stem,lines,native)
    support=(old!=new).any(1)
    flipped=np.array(baseline["labels"])!=np.array(edited["labels"])
    check(not (flipped&~support).any(),"change outside response support")
    if split=="known":
        check(sha256(bytes(baseline["labels"])).hexdigest()==
              "a8626a142780ed9d50884063c299de38907eb46eca988b53c77b53cce79755b1","baseline")
    overlap=[]
    if split=="next":
        known={" ".join(s.lower().split()) for s in corpus(previous,"known",0)}
        overlap=[i for i,s in enumerate(lines) if " ".join(s.lower().split()) in known]
    report=dict(code=sha(Path(__file__)),split=split,patch=change,pins=cell.PINS,
                baseline=baseline,candidate=edited,overlap=overlap,n=len(lines),
                changed_symbols=int((old!=new).sum()),affected_requests=int(support.sum()),
                changed_predictions=int(flipped.sum()),authority=False)
    with dest.open("x") as f:
        json.dump(report,f,sort_keys=True,separators=(",",":"))
        f.write("\n")


def inspect(path,folder):
    r=json.loads(path.read_text())
    check(r["code"]==sha(Path(__file__)) and r["patch"]["manifest"]==sha(SOURCE)
          and r["pins"]==cell.PINS,"seal identity")
    labels=corpus(folder,r["split"],1)
    truth=np.array([names.index(t) for t in labels])
    first,last=(np.array(r[k]["labels"]) for k in ("baseline","candidate"))
    check(len(truth)==len(first)==len(last)==r["n"],"alignment")
    def compare(a,b):
        win=int((~a&b).sum())
        loss=int((a&~b).sum())
        return dict(n=a.size,original=int(a.sum()),edited=int(b.sum()),wins=win,losses=loss,
                    discordant_two_sided=float(binomtest(win,win+loss).pvalue) if win+loss else 1.)
    a,b=first==truth,last==truth
    keep=np.ones(len(labels),bool)
    keep[r["overlap"]]=False
    pair=a.reshape(-1,2).all(1)
    other=b.reshape(-1,2).all(1)
    def metric(ids):
        m=np.zeros((7,7),int)
        np.add.at(m,(truth,ids),1)
        return dict(matrix=m.tolist(),macro_f1=float(np.mean(2*m.diagonal()/np.maximum(
            1,m.sum(1)+m.sum(0)))))
    results=dict(single=compare(a,b),pairs=compare(pair,other),
                 excluding_known_rows=compare(a[keep],b[keep]),baseline=metric(first),
                 candidate=metric(last),sealed_sha256=sha(path),split=r["split"],actions=0)
    results["meets_gate"]=bool(int(b.sum())-int(a.sum())>=14 and
                               int((a&~b).sum())<=7 and other.sum()>=pair.sum())
    return results


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--native",action="store_true")
    mode=p.add_subparsers(dest="operation",required=True)
    a=mode.add_parser("seal")
    a.add_argument("split",choices=list(PINS))
    a.add_argument("corpus",type=Path)
    a.add_argument("out",type=Path)
    a.add_argument("--previous",type=Path)
    b=mode.add_parser("score")
    b.add_argument("seal",type=Path)
    b.add_argument("corpus",type=Path)
    c=mode.add_parser("pair")
    c.add_argument("requests",nargs=2)
    d=mode.add_parser("write")
    d.add_argument("dest",type=Path)
    args=p.parse_args()
    if args.operation=="seal":
        seal(args.root,args.corpus,args.split,args.out,args.native,args.previous)
    elif args.operation=="score":
        print(json.dumps(inspect(args.seal,args.corpus),indent=2,sort_keys=True))
    elif args.operation=="write":
        cell.load(args.root)
        print(json.dumps(create(args.root,args.dest),indent=2))
    else:
        p=cell.load(args.root)
        with candidate(args.root) as (folder,info):
            _,r=forward(folder,p,args.requests,args.native)
            print(json.dumps(dict(proposals=[names[i] for i in r["labels"]],
                                  calls=r["calls"],permission=False,device_actions=0),indent=2))


if __name__=="__main__":
    main()
