"""A nested, precompiled 9-level refinement of the 4-level frozen bank."""
from memory import (ROOT_B,BASE,R,templates,worlds,pressure,CTX,F,action,np,math,
                    evidence,weight,descendants,request,possible,TEST,HERE,context,sys,json,
                    sha256,codec,OWN,likelihoods,Counter,time,itertools)
from compact import Compact,compile_payload,BINDING
from assessment import cvar,hash_file
from experiment import E6

PIN="7a3905a0903c269e81b0f9436c34f55abf45b109dbda7238bad97ae159da0363"
NAMES=("e6","decoder","four","nine")
SEED=5741120041


def shell(n):
    cap=n+1
    def units(i):
        return cap if i==n else i
    out=set()
    for a,b,c in itertools.product(range(n+1),repeat=3):
        if units(a)+units(b)+units(c)!=cap:
            continue
        for sign in [-1,1]:
            out.update([(a,b,0,sign*c),(a,0,b,sign*c)])
    return sorted(out)


class Nested(Compact):
    def __init__(self,n):
        assert n in (4,9)
        self.keys=templates(False) if n==4 else shell(n)
        table={}
        numbers=[]
        ids=[]
        for t in self.keys:
            refs=[]
            for j,k in enumerate(t):
                if k==0:
                    refs.append(j)
                    continue
                if (j,k) not in table:
                    table[j,k]=4+len(numbers)
                    step=R*math.sqrt(1. if abs(k)==n else abs(k)/(n+1))
                    numbers.append(ROOT_B[j]+(step if j==3 and k>0 else -step))
                refs.append(table[j,k])
            ids.append(refs)
        assert len(numbers)==5*n
        raw=np.asarray(numbers,dtype="<f8").tobytes()
        refs=np.asarray(ids,dtype="u1").tobytes()
        self.payload=(b"PB01" if n==4 else b"PB02")+BINDING+raw+refs
        self.words=np.frombuffer(ROOT_B.astype("<f8").tobytes()+raw,dtype="<f8")
        self.reuse=np.frombuffer(refs,dtype="u1").reshape(-1,4)
        for row in self.words[self.reuse]:
            assert sum((F(x)-F(y))**2 for x,y in zip(row,ROOT_B))<=F(25,64)
            assert np.count_nonzero(row!=ROOT_B)<=3
        self.audit=dict(words=len(numbers),heads=len(ids),bytes=len(self.payload),
                        sha=sha256(self.payload).hexdigest())


def check_nested(small,big):
    assert small.payload==compile_payload()
    a=small.words[small.reuse]
    b=big.words[big.reuse]
    for i,levels in enumerate(small.keys):
        mapped=tuple(int(math.copysign(9 if abs(q)==4 else 2*abs(q),q)) for q in levels)
        j=big.keys.index(mapped)
        assert np.array_equal(a[i].view("u8"),b[j].view("u8"))


def plan(p,a,b):
    stats=Counter()
    stop={}
    witnesses=[]
    def visit(prefix,state,pred,leaves):
        q,_=request(p,pred,leaves,state)
        if q is None:
            return
        stats["allowed"]+=1
        old=a.pick(p,state,pred,q)
        new=b.pick(p,state,pred,q)
        assert not old or new
        stats["add"]+=int(bool(new) and not old)
        stats["lost"]+=int(bool(old) and not new)
        stats["still_blocked"]+=int(not new)
        if not old:
            witnesses.append(dict(id=p["id"],prefix=prefix,chosen=new,
                             q=str(q),old_logits=pred["q"]))
        stop[prefix]=(state["charges"],float(q),old,new)
    leaves=[]
    descendants(p,CTX.initial(p),(),visit,leaves)
    rows=[]
    keys=[]
    for path,state,y in leaves:
        outcomes={}
        for end in range(len(path)):
            entry=stop.get(path[:end])
            if entry:
                fee,q,old,new=entry
                for name,passed in (("decoder",True),("four",old),("nine",new)):
                    if passed:
                        outcomes.setdefault(name,(end+1,fee,q))
        full=(len(path)+1,state["charges"],y)
        res=[outcomes.get(k,full) for k in NAMES]
        assert res[1][0]<=res[3][0]<=res[2][0]<=res[0][0]
        keys.append(evidence(state))
        rows.append([weight(p,path),*sum(map(list,res),[])])
    seal=sha256(context.canonical([p,keys,rows]).encode()).hexdigest()
    return dict(p=p,keys=keys,rows=rows,seal=seal,counts=stats,witnesses=witnesses)


def score(data,law):
    n=len(data)
    combined=[]
    for i,d in enumerate(data):
        table=likelihoods(law,d["p"],d["keys"])
        r=np.asarray(d["rows"])
        m=table[:,0]*r[:,0]
        assert abs(m.sum()-1)<1.e-11
        combined.append(np.column_stack((np.full(len(m),i),m/m.sum(),table[:,1],r[:,1:])))
    rows=np.vstack(combined)
    ids=rows[:,0].astype(int)
    p,y=rows[:,1:3].T
    w=p/n
    choices=rows[:,3:].reshape(len(ids),len(NAMES),3)
    out={}
    for j,k in enumerate(NAMES):
        count,fee,q=choices[:,j].T
        acc=y*q+(1-y)*(1-q)
        means=np.bincount(ids,p*(2*acc-1-fee),minlength=n)
        calls=np.bincount(ids,p*count,minlength=n)
        tail=cvar(np.r_[1+fee,-1+fee],np.r_[w*(1-acc),w*acc])
        metrics=dict(mean=float(means.mean()),CVaR95=tail,calls=float(calls.mean()),
                  J=float(means.mean()-.25*tail-.01*calls.mean()),accuracy=float(w@acc),
                  fee=float(w@fee),submit=1.)
        if j==0:
            old=means
            oldcalls=calls
            ref=metrics
        delta={a:v-ref[a] for a,v in metrics.items()}
        assert np.min(means-old)>-1.e-11 and max(calls-oldcalls)<1.e-11 and delta["CVaR95"]<=1.e-11
        miss=(choices[:,j]!=choices[:,1]).any(axis=1)
        out[k]=dict(metrics=metrics,delta=delta,missed_leaves=int(miss.sum()),miss_mass=float(w@miss),
                  mean_gains=int(sum(means>old+1.e-11)))
    return out


def run():
    pins={f:hash_file(HERE/f) for f in ("REFINE.md","memory.py","compact.py","refinement.py")}
    assert pins["REFINE.md"]==PIN
    a,b=Nested(4),Nested(9)
    check_nested(a,b)
    timing=time.process_time()
    fresh=worlds.sample(SEED,1536,"pm_refinement")
    groups={"prior_stress":(worlds.sample(TEST,1024,"policy_memory_eval"),"stress"),
            "new_stress":(fresh,"stress"),"new_iid":(fresh[:512],"iid")}
    rows={k:[plan(pressure(p,name),a,b) for p in samples]
          for k,(samples,name) in groups.items()}
    seals={k:sha256(codec.canonical([r["seal"] for r in values])).hexdigest()
           for k,values in rows.items()}
    frozen=sha256(codec.canonical([pins,a.audit,b.audit,seals])).hexdigest()
    print("Nested sealed",frozen,file=sys.stderr,flush=True)
    clock=time.process_time()
    other=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    panels={}
    for k,data in rows.items():
        witnesses=sum([r["witnesses"] for r in data],[])
        panels[k]=dict(worlds=len(data),leaves=sum(len(r["rows"]) for r in data),
                       counts=sum((r["counts"] for r in data),Counter()),
                       missed_original=witnesses[:10],learned=score(data,OWN),
                       independent=score(data,other))
    return dict(source_pins=pins,small=a.audit,big=b.audit,seal=frozen,panels=panels,
                cpu_secs=dict(plan=clock-timing,score=time.process_time()-clock))


if __name__=="__main__":
    print(json.dumps(run(),indent=1,allow_nan=False))
