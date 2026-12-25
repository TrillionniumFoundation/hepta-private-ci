"""All initial providers, optional stop, and paid feedback under a fixed information partition."""
from itertools import product
from pathlib import Path
import hashlib
import json
import math
import time
import numpy as np

MODES=np.array([0,1,2,3]*4+[0,0])
PRICE=np.array([4,8,8,16])
RISK=("fixed","budget")
STRATEGY=("direct","fixed","second","both")
MENUS={
    "base":((0,),False),
    "F":((0,1),False),
    "B":((0,2),False),
    "R":((0,3),False),
    "neural":((0,1,2,3),False),
    "raw":((4,),False),
    "dictionary":((4,),True),
    "retention":((4,0,1,2,3),False),
    "complete":((4,0,1,2,3),True),
}


def check(g,label):
    if not g:
        raise ValueError(label)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def ce(x):
    return -math.log(math.fsum(math.exp(-v) for v in x)/len(x))


def gross(q):
    return q.sum(-1)/8.+q.min(-1)/2.


def act(menu):
    providers,lex=MENUS[menu]
    items=np.array(list(product(providers,repeat=4)))
    choices=[4*k+t for k in providers if k!=4 for t in range(4)]
    return items,choices+([16,17] if lex else [])


def thresholds(table):
    return dict(rate=float(np.median(table["rate"])),signal=np.median(table["signal"],axis=(0,2)).tolist())


def first_bit(table,cut):
    return table["rate"]>cut["rate"]


def bit(table,cut,a):
    return table["signal"][:,a]>cut["signal"][a]


def branch(table,q,choices,a):
    # [initial book, person, first innovation, second decision, second innovation]
    n=len(table["rate"])
    k=int(MODES[a])
    child=np.broadcast_to(q[:,:,None,:],(len(q),n,2,4)).copy()
    child[:,:,:,k]=table["first"][None,:,a,:]
    v=np.zeros((len(q),n,2,len(choices)+1,2))
    v[:,:,:,0,:]=gross(child)[...,None]-(41+PRICE[k])/256.
    for j,b in enumerate(choices):
        m=int(MODES[b])
        for u in (0,1):
            z=child.copy()
            z[:,:,:,m]=table["last"][None,:,a,:,b,u]
            v[:,:,:,1+j,u]=gross(z)-(40+PRICE[k]+PRICE[m])/256.
    return v


def fit(table,cut,menu):
    books,choices=act(menu)
    nonempty=np.ones_like(table["rate"],bool)
    flag=first_bit(table,cut)
    q=table["initial"][:,books,np.arange(4)].transpose(1,0,2)
    stop=np.exp(33./256.-gross(q))
    plans={}
    for criterion in RISK:
        plans[criterion]={}
        for stage in STRATEGY:
            cells=[~flag,flag] if stage=="both" else [nonempty]
            rows=[]
            for cell in cells:
                value=stop[:,cell].mean(1) if cell.any() else np.ones(len(books))
                j=int(value.argmin())
                rows.append(dict(book=books[j].tolist(),first=-1,second=[-1,-1],loss=float(value[j]),
                                 n=int(cell.sum())))
            plans[criterion][stage]=rows
    for a in choices:
        v=branch(table,q,choices,a)
        observed=bit(table,cut,a)
        for criterion in RISK:
            eta=1.+((8+PRICE[MODES[a]])/40. if criterion=="budget" else 0.)
            loss=np.exp(-eta*v).mean(-1)**(1./eta)
            for stage in STRATEGY[1:]:
                cells=[~flag,flag] if stage=="both" else [nonempty]
                for h,cell in enumerate(cells):
                    if not cell.any():
                        continue
                    eligible=np.broadcast_to(cell[:,None],observed.shape)
                    groups=[eligible] if stage=="fixed" else [eligible&~observed,eligible&observed]
                    total=np.zeros(len(books))
                    args=[]
                    for group in groups:
                        # An empty history has zero contribution and the tie goes to stop.
                        s=loss[:,group,:].sum(1)
                        args.append(s.argmin(1))
                        total+=s.min(1)
                    total/=eligible.sum()
                    j=int(total.argmin())
                    d=plans[criterion][stage][h]
                    if total[j]<d["loss"]:
                        action=[([-1]+choices)[int(r[j])] for r in args]
                        d.update(book=books[j].tolist(),first=a,second=action*2 if stage=="fixed" else action,
                                 loss=float(total[j]))
    for criterion in RISK:
        for stage,rows in plans[criterion].items():
            for row in rows:
                if not row["n"]:
                    row.update(first=-1,second=[-1,-1])
    return plans


def measure(table,cut,stage,policy):
    z=[]
    for i,high in enumerate(first_bit(table,cut)):
        p=policy[int(high and stage=="both")]
        a=p["first"]
        original=table["initial"][i,p["book"],np.arange(4)]
        rs=[]
        quality=[]
        price=[]
        count=[]
        for j in range(2):
            v=original.copy()
            fee=33
            b=-1
            if a>=0:
                v[MODES[a]]=table["first"][i,a,j]
                fee=41+PRICE[MODES[a]]
                b=p["second"][int(bit(table,cut,a)[i,j])]
                if b>=0:
                    fee+=PRICE[MODES[b]]-1
            r=[]
            for t in (0,1):
                u=v.copy()
                if b>=0:
                    u[MODES[b]]=table["last"][i,a,j,b,t]
                r.append(gross(u)-fee/256.)
                quality.append(u)
                price.append(fee/256.)
                count.append(int(a>=0)+int(b>=0))
            rs.append(r)
        eta=1. if a<0 else 1.+(8+PRICE[MODES[a]])/40.
        r=np.array(rs)
        z.append(dict(fixed=ce(r.ravel()),budget=ce([ce(eta*t)/eta for t in r]),mean=float(r.mean()),
                      fee=float(np.mean(price)),quality=np.mean(quality,0).tolist(),reads=float(np.mean(count))))
    return z


def summary(rows):
    out={k:ce([z[k] for z in rows]) for k in RISK}
    for k in ("mean","fee","quality","reads"):
        out[k]=np.mean([z[k] for z in rows],axis=0).tolist()
    return out


def compare(u,v):
    d={}
    for k in RISK:
        x,y=[np.array([r[k] for r in a]) for a in (u,v)]
        a=x-y
        omit=[ce(np.delete(x,j))-ce(np.delete(y,j)) for j in range(len(x))]
        d[k]=dict(delta=ce(x)-ce(y),wins=int((a>1.e-12).sum()),losses=int((a< -1.e-12).sum()),
                  omission=[min(omit),max(omit)],worst=float(a.min()),best=float(a.max()))
    return d


def baseline(a):
    return [dict(book=[4]*4,first=a,second=[-1,-1])]


def run(store,phase):
    started=time.monotonic()
    check(phase in ("training","evaluation"),"phase")
    fit_only=phase=="training"
    data=store/("offer-"+phase+".npz")
    record=store/("offer-data-"+phase+".json")
    out=store/("offer-"+phase+".json")
    check(not out.exists(),"new")
    def read(p):
        return json.loads(p.read_bytes())
    files=["offer.py","offer_words.py","OFFER.md",record.name,"governed.json","offer_data.py"]
    rec=read(record)
    check(rec["phase"]==phase and rec["ledger"]==digest(data) and
          all(digest(store/k)==v for k,v in rec["sources"].items()),"original offers")
    with np.load(data,allow_pickle=False) as z:
        table={k:z[k] for k in z.files}
    check({k:list(v.shape) for k,v in table.items()}==rec["shapes"],"frozen prices")
    if fit_only:
        cut=thresholds(table)
        plans={k:fit(table,cut,k) for k in MENUS}
    else:
        files.append("offer-training.json")
        r=read(store/files[-1])
        check(r["phase"]=="training" and all(digest(store/k)==v for k,v in r["sources"].items()),"decisions")
        cut,plans=r["thresholds"],r["plans"]
    ref=read(store/"governed.json")["train" if fit_only else "evaluation"]["policies"]
    results={}
    records={}
    for k,i in [("copy",-1),("char",16),("word",17)]:
        records[k]=measure(table,cut,"fixed",baseline(i))
        a=summary(records[k])
        old=ref[k]
        check(all(abs(a[t]-old["pooled"])<1.e-12 for t in RISK) and abs(a["fee"]-old["fee"])<1.e-12
              and all(abs(a["quality"][j]-old[m])<1.e-12 for j,m in enumerate(("text","image","audio","video"))),
              "retention")
        results[k]=a
    contrasts={}
    for menu,data in plans.items():
        for risk in RISK:
            for stage,decisions in data[risk].items():
                key=menu+"/"+risk+"/"+stage
                records[key]=cases=measure(table,cut,stage,decisions)
                results[key]=s=summary(cases)
                if fit_only:
                    check(abs(math.exp(-s[risk])-sum(x["loss"]*x["n"] for x in decisions)/8.)<1.e-12,"law")
                if risk=="budget" and stage=="both":
                    contrasts[key+" - word"]=compare(cases,records["word"])
    def add(a,b):
        contrasts[a+" - "+b]=compare(records[a],records[b])
    for menu in MENUS:
        prefix=menu+"/budget/"
        for a,b in zip(STRATEGY[1:],STRATEGY):
            add(prefix+a,prefix+b)
        add(prefix+"both",menu+"/fixed/both")
    for m,n in (("complete","dictionary"),("retention","raw"),("neural","base"),("complete","retention"),
                ("F","base"),("R","base"),("B","base")):
        for stage in ("direct","both"):
            add(m+"/budget/"+stage,n+"/budget/"+stage)
    payload=dict(sources={k:digest(store/k) for k in files},phase=phase,thresholds=cut,plans=plans,
                 scores=results,contrasts=contrasts,seconds=time.monotonic()-started)
    with out.open("x") as f:
        print(json.dumps(payload,allow_nan=False,sort_keys=True,separators=(",",":")),file=f)
    print("menu replay",phase,len(results),len(contrasts),time.monotonic()-started,flush=True)


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]),sys.argv[2])
