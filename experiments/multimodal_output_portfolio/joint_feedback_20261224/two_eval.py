"""Transfer the two pair controls under a public signal filtration, with identical margins."""
import json
import os

from fluid import (torch,np,time,Law,Book,read,require,check_sources,initialize,digest,codebook,Path,DESIGN,DEN,dump)
from fluid_eval import measure,translated
from tree_policy_eval import lookup
from tree_exit_eval import panel_for,samples,weights,individual,NAMES
from two_pair import Pairs

LABELS=("constant","recursive")
NEW=(*LABELS,*(k+"_integer" for k in LABELS))
PLANS=("on",*NEW,*("diagonal_"+k for k in NEW))
COMPARISONS=[(k,other) for k in NEW for other in ("on","diagonal_"+k,
             k.replace("constant","recursive") if "constant" in k else k.replace("recursive","constant"))]
COMPARISONS.extend((k+"_integer",k) for k in LABELS)


def convert(xs,ids,cut):
    return np.concatenate([translated(v,ids,cut) for v in np.split(np.asarray(xs),2)])


def evaluate(net,base,data,groups,lock,diagonal,ref,key):
    panel=panel_for(base,data)
    law=Law(panel.tree)
    book=Book(net,panel,law)
    ids,missing=lookup(lock["codes"],codebook(panel))
    require(not any(missing),"complete observation")
    cut=np.r_[0,np.cumsum(lock["dates"][:3])]
    w,paid=weights(groups)
    persons={k:np.zeros((len(paid),2)) for k in PLANS}
    records=[]
    gap=0.
    for i,row in enumerate(lock["reports"]):
        p=Pairs(book,i)
        caps={"on":book.on[i]}
        for k in LABELS:
            for src,policy,translate,prefix in (
                    (row,p,convert,""),(diagonal["reports"][i],p.diagonal,translated,"diagonal_")):
                z=src["controls"][k]
                x=translate(z["x"],ids,cut)
                j=translate(z["settled"],ids,cut)
                words,prorated=policy.settle(x)
                require(np.array_equal(words,j),"matching settlement")
                caps[prefix+k]=policy.real(x)
                caps[prefix+k+"_integer"]=prorated
        record={}
        for name in PLANS:
            s,h=measure(p,caps[name],w,paid)
            persons[name]+=h/len(DESIGN)
            record[name]=s
            old=None
            if name not in NEW:
                old=ref["models"][i][name.removeprefix("diagonal_")]
            elif key=="train":
                old=row["scores"][name]
            if old is not None:
                require(set(old)==set(s),"columns")
                for a,t in s.items():
                    gap=max(gap,float(np.max(abs(np.asarray(t)-old[a]))))
            require(abs(s["fee"]-record["on"]["fee"])<2.e-12 and
                    max(abs(np.asarray(s["instruments"])-record["on"]["instruments"]))<2.e-12,"same expenses")
        records.append(record)
    require(gap<2.e-12,"replay of the frozen results")
    differences={a+"-"+b:persons[a]-persons[b] for a,b in COMPARISONS}
    return dict(n=law.n,groups=len(paid),missing=[len(k) for k in missing],gap=gap,models=records,
                people={k:individual({u:v[:,j] for u,v in differences.items()})
                        for j,k in enumerate(("recursive","constant"))})


@torch.no_grad()
def run(root):
    start=time.monotonic()
    out=Path("two-evaluation.json")
    require(not out.exists(),"new")
    files=("two-training.json","fluid-training.json","fluid-evaluation.json","two_eval.py","two_pair.py",
           "TWO_PAIR.md","fluid.py","fluid_eval.py","tree_exit.py","tree_exit_eval.py","tree_policy_eval.py")
    hashes={k:digest(k) for k in files}
    fit,old,ref=[read(k) for k in files[:3]]
    for r in (fit,old,ref):
        check_sources(r)
    net,train,_=initialize(False)
    require(fit["codes"]==old["codes"]==codebook(train) and fit["dates"]==old["dates"] and
            fit["denominator"]==old["denominator"]==DEN,"same domain")
    data=samples(root)
    panels={}
    for key in NAMES:
        panels[key]=r=evaluate(net,data["train"][0],*data[key],fit,old,ref["panels"][key],key)
        print(key,r["n"],r["gap"],time.monotonic()-start,flush=True)
    require(all(digest(k)==v for k,v in hashes.items()),"unchanged inputs")
    dump(out,dict(panels=panels,seconds=time.monotonic()-start,sources=hashes))


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
