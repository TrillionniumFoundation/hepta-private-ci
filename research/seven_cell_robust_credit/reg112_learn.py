"""Six-generation test. Only A and B labels are available. No C outcome may affect a descendant."""
from reg112_base import ALL,ADAPT,OTHER,S,Q,U,HERE,GRID,check,digest,wire,dates,inputs,assess,view,roundp,rate
import sys,json
from pathlib import Path
from hashlib import sha256


class Mix:
    def __init__(self,folder):
        from lineage_arithmetic import sealed_load
        raw=(folder/"manifest.json").read_bytes()
        check(sha256(raw).hexdigest()=="5b56e0637473419642ce7e461009f84b4da2b4318ec2f12de744fb38017d212f")
        item=json.loads(raw)["artifacts"]["mixrule"]
        check(sha256((HERE/"mixrule.hepta").read_bytes()).hexdigest()==item["source_sha256"])
        self.handles=[]
        self.fn=sealed_load(folder/"mixrule.so",item,self.handles,{"mixrule":5})["mixrule"]
        self.n=0

    def __call__(self,w,features):
        check(len(w)==4 and min(w)>=0 and sum(w)==16)
        ins=sum(x<<(5*i) for i,x in enumerate(w))
        out=[[self.fn(ins,*r) for r in task] for task in features]
        check(all(0<=v<=Q for task in out for v in task))
        self.n+=4*len(features)
        return out


def fit(z,counts,train,what,requested,stats):
    import warnings
    import sklearn
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.isotonic import IsotonicRegression
    from sklearn.exceptions import ConvergenceWarning
    check(sklearn.__version__=="1.8.0")
    warnings.simplefilter("error",ConvergenceWarning)
    check(set(train).isdisjoint(requested) and len(train)==len(set(train)))
    out={i:[[] for _ in range(4)] for i in requested}
    def design(i,j,pooled):
        return [z[i]]+([int(a==j) for a in range(4)] if pooled else [])
    q=Q if what in OTHER else S
    def model(group,mode,param=1,pooled=False):
        group=list(group)
        x=[design(i,j,pooled) for i in train for j in group for _ in range(4)]
        y=[int(t<counts[i][j]) for i in train for j in group for t in range(4)]
        test=[design(i,j,pooled) for i in requested for j in group]
        stats["fits"]+=1
        if mode=="iso":
            m=IsotonicRegression(increasing=False,out_of_bounds="clip")
            ps=m.fit(np.asarray(x)[:,0],y).predict(np.asarray(test)[:,0])
            values=[roundp(v,q) for v in ps]
        elif min(y)==max(y):
            stats["fallback"]+=1
            values=[rate(sum(y),len(y),q)]*len(test)
        else:
            if mode=="log":
                m=LogisticRegression(C=param,fit_intercept=True,solver="lbfgs",tol=1e-9,max_iter=600)
            else:
                m=ExtraTreesClassifier(n_estimators=64,min_samples_leaf=param,n_jobs=1,random_state=112)
            ps=m.fit(x,y).predict_proba(test)[:,1]
            values=[roundp(v,q) for v in ps]
        for idx,v in enumerate(values):
            i,j=divmod(idx,len(group))
            out[requested[i]][group[j]].append(v)
    if what in OTHER:
        for j in range(4):
            for p in ((1,0.1,10) if what=="logistic" else (16,4,64)):
                model([j],"log" if what=="logistic" else "trees",p)
    else:
        if what not in ("pooled","isotonic","nearest"):
            for j in range(4):
                model([j],"log")
        if what not in ("individual","isotonic","nearest"):
            model(range(4),"log",pooled=True)
        if what not in ("individual","pooled","nearest"):
            for j in range(4):
                model([j],"iso")
        if what not in ("individual","pooled","isotonic"):
            for i in requested:
                near=sorted(train,key=lambda k:(abs(z[i]-z[k]),k))[:12]
                for j in range(4):
                    out[i][j].append(rate(sum(counts[k][j] for k in near),4*len(near),S))
    return out


def empty():
    return [0,[0]*4,[[0]*4 for _ in range(4)]]


def add(state,x,counts):
    for obs,labels in zip(x,counts,strict=True):
        for v,n in zip(obs,labels,strict=True):
            state[0]+=1
            for i in range(4):
                state[1][i]+=(n*Q//4)*v[i]
                for j in range(4):
                    state[2][i][j]+=v[i]*v[j]


def select(u,memory,tune):
    def risk(w,state):
        n,h,G=state
        return sum(w[i]*(sum(w[j]*G[i][j] for j in range(4))-2*h[i]) for i in range(4))
    def length(w,r):
        return sum((a-b)**2 for a,b in zip(w,r,strict=True))
    n=tune[0]
    m=max(1,memory[0])
    fresh=carry=None
    for w in GRID:
        err=risk(w,tune)
        f=err,length(w,U),w
        d=length(w,u)
        c=err*m+n*risk(w,memory)+(Q**2//65536)*d*m*n,d,w
        if fresh is None or f<fresh:
            fresh=f
        if carry is None or c<carry:
            carry=c
    return [u,fresh[-1],carry[-1]]


def run(what,native):
    z,counts=inputs()
    check(what in ALL)
    active=what in ADAPT
    mix=Mix(native) if active or what=="uniform" else None
    history=[]
    u=U
    memory=empty()
    trace=[]
    stats=dict(fits=0,fallback=0)
    features=[]
    for g,(a1,a2,b,c) in enumerate(dates()):
        check(len(history)==g*21 and set(history).isdisjoint(a1+a2+b+c))
        def obs(ids):
            return [counts[i] for i in ids]
        plan=[]
        tune_features=[]
        if active:
            if what in ("resetU","resetBoth"):
                u=U
            if what in ("resetM","resetBoth"):
                memory=empty()
            head=fit(z,counts,history+a1,what,a2,stats)
            tune_features=[head[i] for i in a2]
            tune=empty()
            add(tune,tune_features,obs(a2))
            plan=select(u,memory,tune)
        elif what=="uniform":
            plan=[U]
        eligible=history+a1+a2
        sw=list(range(150,216))
        old=list(range(126,130)) if g==5 else []
        panels=[c,sw,old]
        requested=b+c+sw+old
        if what in ("one","mean"):
            y=[Q]*4 if what=="one" else [
                rate(sum(counts[i][j] for i in eligible),4*len(eligible),Q) for j in range(4)]
            data={i:[[v] for v in y] for i in requested}
        else:
            data=fit(z,counts,eligible,what,requested,stats)
        def predict(j,ids):
            if mix:
                return mix(plan[j],[data[i] for i in ids])
            factor=1 if what in OTHER or what in ("one","mean") else 16
            return [[factor*v[j] for v in data[i]] for i in ids]
        preds=[predict(j,b) for j in range(3 if active or what in OTHER else 1)]
        scores=[assess(p,obs(b)) for p in preds]
        allowed=[j for j,(loss,hits) in enumerate(scores) if not active or what=="noVeto" or hits>=scores[0][1]]
        index=min(allowed,key=lambda j:(scores[j][0],j))
        chosen=[view(predict(index,p)) for p in panels]
        trace.append(dict(weights=plan,score=scores,b=preds,index=index,panels=chosen))
        if active:
            if what=="carry":
                features.append([tune_features,[data[i] for i in requested]])
            u=plan[index]
            add(memory,[data[i] for i in b],obs(b))
        history=eligible+b
    if features:
        with Path("mix_inputs.json").open("xb") as f:
            f.write(wire(features))
    check(sorted(history)==list(range(126)))
    return dict(method=what,trace=trace,stats=stats,native_calls=mix.n if mix else 0)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1],Path(sys.argv[2]))))
