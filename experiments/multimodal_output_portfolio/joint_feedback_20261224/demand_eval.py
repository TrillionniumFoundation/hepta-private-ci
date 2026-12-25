"""Deploy each trained model with its frozen menu and pool prices at the common root."""
from pathlib import Path
import os
import time

from demand_plans import (np,torch,FITS,RECUR,ACTS,PRICES,require,read,check_sources,digest,
                          dump,prepare,outcomes,Price,U,V,BASE,encode)
from grid_stream import panels
from tree_exit_eval import NAMES,weights
from tree_policy_eval import lookup

FIELDS=["ce","exercise","used","traded","acquisition","production","text","image","audio","video"]
M=len(FITS)


def unpack(code,n):
    x=np.unpackbits(np.frombuffer(bytes.fromhex(code),np.uint8).reshape(M,-1),axis=1,count=n).astype(bool)
    require(encode(x)==code,"encoding")
    return x


def apply(frozen,s):
    links,lost=lookup(frozen["codes"],s.codes)
    def transfer(text,j,default):
        source=unpack(text,len(frozen["codes"][j]))
        return np.column_stack((source,np.full(M,default)))[:,[-1 if i is None else i for i in links[j]]]
    yes=np.ones((M,len(links[0])),bool)
    use=np.ones((M,len(links[1])),bool)
    controls=[]
    for fee in PRICES:
        r=frozen["plans"][str(fee)]
        static=unpack(r["static"]["pay"],len(frozen["codes"][0]))
        require(np.array_equal(static,static[:,:1]&np.ones_like(static)),"date zero decision")
        active=transfer(r["optional"]["pay"],0,False)
        direct=transfer(r["buy"]["pay"],0,False)
        send=transfer(r["optional"]["send"],1,True)
        controls.append(dict(decline=(~yes,~use),send=(yes,use),static=(static[:,:1]&yes,use),
                             buy=(direct,use),optional=(active,send)))
    return controls,list(map(len,lost))


def root(a):
    return V(U(a,BASE).mean(0),BASE)


def reduce_prices(x):
    # The outer price draw precedes date 0. All other fields are ordinary means.
    out=x.mean(0)
    out[:,0]=root(x[:,:,0])
    return out


def contrasts():
    v=np.eye(M)
    joint=v[:24].reshape(3,2,2,2,M)
    ref=v[24:].reshape(3,2,2,M)
    b=joint[:,:,0]
    a=joint[:,:,1]
    pair=a-b
    def avg(x):
        return x.reshape(-1,M).mean(0)
    return dict(optimal_balanced=avg(pair),optimal_always=avg(a-ref),balanced_always=avg(b-ref),
                risk_optimal=avg(a[:,:,1]-a[:,:,0]),risk_balanced=avg(b[:,:,1]-b[:,:,0]),
                risk_always=avg(ref[:,:,1]-ref[:,:,0]),risk_interaction=avg(pair[:,:,1]-pair[:,:,0]),
                paired_optimal=avg(a[:,1]-a[:,0]),paired_balanced=avg(b[:,1]-b[:,0]),
                paired_always=avg(ref[:,1]-ref[:,0]),cell_interaction=avg(pair[:,1]-pair[:,0]),
                optimal_balanced_leak=avg(pair[:,0]),optimal_balanced_paired=avg(pair[:,1]))


def person(d):
    return [float(d.mean()),float(d.min()),float(d.max()),int((d>1.e-12).sum()),int((d<-1.e-12).sum())]


def scores(p,controls):
    values={k:[] for k in ACTS}
    for fee,row in zip(PRICES,controls,strict=True):
        offers=p.choices(fee/256.)
        for k,(buy,send) in row.items():
            values[k].append(p.reprice("gate",buy,send,offers))
    return {k:np.asarray(v)for k,v in values.items()}


def panel(code,train,states,raw,ids,frozen,key):
    w,individual=weights(ids)
    s,y,e,c,d=outcomes(code,train,states,raw)
    controls,missing=apply(frozen,s)
    ref=read("optional-"+key+".json")
    require(missing==ref["missing"] and ref["n"]==len(raw),"mapped")
    values=scores(Price(s,y,w,"recursive"),controls)
    summary={k:[]for k in ACTS}
    err=0.
    prod=c@w
    for j,(fee,row) in enumerate(zip(PRICES,controls,strict=True)):
        for k,(buy,send) in row.items():
            pay=buy[:,s.g[2]]
            use=pay&send[:,s.r[2]]
            price=values[k][j]
            losses=np.einsum("mij,i->mj",np.where(use[:,:,None],e[1],e[0]),w)
            due=pay@w
            report=np.column_stack((price,due,use@w,(use&d)@w,due*fee/512.,prod,losses))
            summary[k].append(report)
            if key=="train":
                target=np.array(frozen["plans"][str(fee)][k]["ce"])
                err=max(err,max(abs(price[RECUR]-target[RECUR])))
            for i in range(12):
                risk=("constant","recursive")[i%2]
                z=ref["rows"][risk+"-gate"][str(fee)][k]
                if i%2 or k in ("decline","send"):
                    check=z if i%2 else ref["rows"]["recursive-gate"][str(fee)][k]
                    err=max(err,abs(price[24+i]-check["ce"][i]))
    require(err<2.e-12,"policy reproduction")
    group={k:np.stack(v)for k,v in summary.items()}
    pooled={k:reduce_prices(x)for k,x in group.items()}
    contrasts_map=contrasts()
    reports={k:{name:(v@x).tolist()for name,v in contrasts_map.items()}for k,x in pooled.items()}
    paths=[scores(Price(s,y,l,"recursive"),controls)for l in individual]
    people={k:np.stack([root(x[k]) for x in paths]) for k in ACTS}
    gain={k:{name:person(x@v)for name,v in contrasts_map.items()}for k,x in people.items()}
    diff={}
    for label,method in (("balanced",0),("optimal",1),("always",2)):
        pick=[i for i,x in enumerate(FITS)if x[2]==label]
        require(len(pick)==12,"cells")
        diff[label]={k:person((people["optional"]-people[k])[:,pick].mean(1))for k in ACTS[:-1]}
        avg=np.mean(pooled["optional"][pick,0])
        print(key,label,round(avg,8),[round(avg-np.mean(pooled[k][pick,0]),7)for k in ACTS[:-1]],flush=True)
    return dict(sources=None,fields=FIELDS,n=len(raw),groups=len(individual),missing=missing,check=err,
                values={k:x.tolist()for k,x in group.items()},pooled={k:x.tolist()for k,x in pooled.items()},
                contrasts=reports,individual=gain,menus=diff)


def run(root):
    t=time.monotonic()
    files=("demand-plans.json","demand_eval.py","demand_plans.py","grid_stream.py","tree_policy_eval.py",
           "tree_exit_eval.py","pooled_data.py","spoken_panel.py","syntax_data.py",
           *["optional-"+k+".json"for k in NAMES])
    hashes={k:digest(k)for k in files}
    frozen=read(files[0])
    check_sources(frozen)
    require(frozen["fits"]==[list(x)for x in FITS],"order")
    code,train,states=prepare()
    split=panels(root)
    require(np.array_equal(train,split["train"][0]),"training records")
    for key in NAMES:
        out=Path("demand-"+key+".json")
        require(not out.exists(),"new")
        r=panel(code,train,states,*split[key],frozen,key)
        require(all(digest(k)==v for k,v in hashes.items()),"stable")
        r.update(sources=hashes,panel=key)
        dump(out,r)
        print(key,r["check"],time.monotonic()-t,flush=True)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
