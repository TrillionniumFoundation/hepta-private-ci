"""Apply the training-only exercise tables. Conditional distributions are used only for evaluation."""
import time
from pathlib import Path
import os

from optional_motion import (torch,np,HIGH,COST,ACTS,CLOCKS,RISKS,decode,first,Price,
                             delivery,market,read,require,dump,digest,check_sources)
from tree_exit_eval import samples,weights,NAMES
from tree_policy_eval import lookup

CONVENTIONS=[k+"-"+t for k in RISKS for t in CLOCKS]
METRICS=["ce","pay","pass","changed","fee","production","text","image","audio","video"]
PAIRS=[("optional",k) for k in ("send","static","buy","decline")]+[("suppress","decline"),("buy","send")]


def restore(tables,links):
    ku,kf=links
    m=len(HIGH)
    def expand(row,ids,missing):
        index=[-1 if x is None else x for x in ids]
        return np.column_stack((row,np.full(m,missing)))[:,index]
    allc=np.ones((m,len(ku)),bool)
    allf=np.ones((m,len(kf)),bool)
    def actions(item):
        static=decode(item["pay"]["static"],tables[0])
        require((static==static[:,0:1]).all(),"fixed rule")
        buy,opt=[expand(decode(item["pay"][k],tables[0]),ku,False)for k in ("buy","optional")]
        send=expand(decode(item["route"],tables[1]),kf,True)
        return dict(decline=(~allc,~allf),send=(allc,allf),suppress=(allc,~allf),
                    static=(allc&static[:,0:1],allf),buy=(buy,allf),optional=(opt,send))
    return actions


def summarize(x):
    return [float(x.mean()),float(x.min()),float(x.max()),
            int((x>1.e-12).sum()),int((x<-1.e-12).sum())]


def calculate(net,train,raw,ids,frozen,reference,key):
    s,y,e,c,q=delivery(net,train,raw)
    group,people=weights(ids)
    links,missing=lookup(frozen["codes"],s.codes)
    actions=restore(list(map(len,frozen["codes"])),links)
    unseen=[np.asarray([j is None for j in line])[g] for line,g in zip(links,(s.g[2],s.r[2]))]
    plans={a:{i:actions(frozen["tables"][a]["rows"][str(i)])for i in COST}for a in CONVENTIONS}
    change=(q[0]!=q[1]).any((2,3))
    prod=c.mean(2)@group
    original=np.asarray(reference["models"]["on"])[HIGH]
    err=max(abs(prod-original[:,-1]))
    result={a:{} for a in CONVENTIONS}
    indiv={}
    rows=np.array(people)
    for risk in RISKS:
        p=Price(s,y,group,risk)
        for i in COST:
            fee=i/256.
            offer=p.choices(fee)
            for name in CONVENTIONS:
                for k,(pay,send) in plans[name][i].items():
                    record=result[name].setdefault(str(i),{}).setdefault(k,dict(cross={}))
                    for clock in CLOCKS:
                        rule=risk+"-"+clock
                        v=p.reprice(clock,pay,send,offer)
                        record["cross"][rule]=float(v.mean())
                        if clock=="refined" and (k=="decline" or k=="send" and i==0):
                            ref=np.array(reference["models"]["blank" if k=="decline" else "on"])
                            err=max(err,max(abs(v-ref[HIGH,int(risk=="constant")])))
                        if name!=rule:
                            continue
                        if key=="train":
                            ref=frozen["tables"][name]["rows"][str(i)]["ce"][k]
                            err=max(err,max(abs(v-ref)))
                        bought=pay[:,s.g[2]]
                        passed=bought&send[:,s.r[2]]
                        cp=bought@group
                        delivered=np.where(passed[:,:,None],e[1].mean(2),e[0].mean(2))
                        costs=np.einsum("mij,i->mj",delivered,group)
                        m=np.column_stack((v,cp,passed@group,(passed&change)@group,cp*fee/2.,prod,costs))
                        record["mean"]=m.mean(0).tolist()
                        record["ce"]=v.tolist()
                        record["new"]=float((bought@np.where(unseen[1],group,0.)).mean())
                        indiv[name,i,k]=np.column_stack((np.zeros(len(rows)),rows@delivered.mean(0)))
    require(err<2.e-12,"frozen controls")
    for j,w in enumerate(people):
        for risk in RISKS:
            p=Price(s,y,w,risk)
            for i in COST:
                offer=p.choices(i/256.)
                for clock in CLOCKS:
                    name=risk+"-"+clock
                    for k,(pay,send) in plans[name][i].items():
                        indiv[name,i,k][j,0]=p.reprice(clock,pay,send,offer).mean()
    for name in CONVENTIONS:
        for i in COST:
            pairs={}
            for k,h in PAIRS:
                diff=(indiv[name,i,k]-indiv[name,i,h])*[1.,-1.,-1.,-1.,-1.]
                pairs[k+"-"+h]=[summarize(x)for x in diff.T]
            result[name][str(i)]["paired"]=pairs
    return dict(rows=result,missing=list(map(len,missing)),frequency=[float(group@a)for a in unseen],
                n=len(ids),groups=len(rows),error=float(err))


@torch.no_grad()
def run(root):
    start=time.monotonic()
    files=("optional-plans.json","motion-evaluation.json","optional_motion.py","optional_eval.py",
           "tree_exit_eval.py","tree_policy_eval.py","tree_reserve.py")
    hashes={k:digest(k) for k in files}
    frozen,ref=[read(k)for k in files[:2]]
    check_sources(frozen)
    check_sources(ref)
    net,train=market()
    panels=samples(root)
    require(np.array_equal(train,panels["train"][0]),"training")
    for key in NAMES:
        out=Path("optional-"+key+".json")
        require(not out.exists(),"new")
        r=calculate(net,train,*panels[key],frozen,ref["panels"][key],key)
        require(all(digest(k)==v for k,v in hashes.items()),"fixed")
        dump(out,dict(panel=key,metrics=METRICS,sources=hashes,**r))
        print(key,r["missing"],r["error"],time.monotonic()-start,flush=True)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
