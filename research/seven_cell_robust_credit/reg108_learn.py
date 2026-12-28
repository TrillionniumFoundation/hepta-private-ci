"""Fit a four-expert prediction rule and carry the old B gradient second moment."""
from reg108_common import Q,BASE,EXTERNAL,ADAPT,ALL,check,dot,digest,fitted,data,targets,score,wire
import sys

GRID=[(a,b,c,16-a-b-c) for a in range(17) for b in range(17-a) for c in range(17-a-b)]
check(len(GRID)==969)
AXES=tuple((i,j,1 if i==j else 2) for i in range(4) for j in range(i,4))


def propose(origin,curv,m,tune):
    if not tune:
        return [origin]*3
    opt=[None,None]
    scale=max(1,m)*Q**2
    for w in GRID:
        delta=tuple(a-b for a,b in zip(w,origin,strict=True))
        distance=dot(delta,delta)
        error=sum((dot(x,w)-y*Q)**2 for x,y in tune)
        term=sum(factor*h*delta[i]*delta[j] for h,(i,j,factor) in zip(curv,AXES,strict=True))
        check(term>=0)
        regularizer=(distance*(Q**2//65536)*scale+term)*len(tune)
        for j,num in enumerate((1,16)):
            rank=(4*error*scale+num*regularizer,distance,w)
            if opt[j] is None or rank<opt[j]:
                opt[j]=rank
    return [origin,opt[0][-1],opt[1][-1]]


def external(kind,features,train):
    import warnings
    import numpy as np
    import sklearn
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression
    check(sklearn.__version__=="1.8.0")
    warnings.simplefilter("error",ConvergenceWarning)
    if len(set(y for _,y in train))<2:
        fit=fitted(features,train)
        return [lambda ids:[16*fit(i)[0][0] for i in ids]]*3,1
    X=np.zeros((len(features),11+7+11*7))
    for i,(g,l) in enumerate(features):
        X[i,[g,11+l,18+g*7+l]]=1.
    y=[v for _,v in train]
    sub=X[[i for i,_ in train]]
    functions=[]
    def bind(model):
        def response(ids):
            if not ids:return []
            p=model.predict_proba(X[ids])[:,1]
            return [int(z*Q+0.5) for z in p]
        return response
    for k in ((1.,.1,10.) if kind=="logistic" else (4,1,16)):
        if kind=="logistic":
            model=LogisticRegression(C=k,solver="lbfgs",tol=1.e-9,max_iter=600)
        else:
            model=ExtraTreesClassifier(n_estimators=64,min_samples_leaf=k,max_features=1.0,
                                       random_state=108,n_jobs=1)
        model.fit(sub,y)
        check(model.classes_.tolist()==[0,1])
        if kind=="logistic":check(model.n_iter_[0]<600)
        functions.append(bind(model))
    return functions,0


def direct(kind,features,hist):
    fit=fitted(features,hist)
    if kind=="fixed64":
        return lambda ids:[fit(i)[1] for i in ids]
    if kind=="uniform":
        return lambda ids:[dot(fit(i)[0],BASE) for i in ids]
    j=("global","repo","length","joint").index(kind)
    return lambda ids:[16*fit(i)[0][j] for i in ids]


def lineage(kind,features,dates,row):
    previous=[]
    u=BASE
    m=0
    curvature=[0]*10
    trace=[]
    guesses=[]
    fallback=0
    for stage,(a1,a2,btest,ctest) in enumerate(dates):
        first=previous+targets(a1,row)
        tuning=targets(a2,row)
        hist=first+tuning
        b=targets(btest,row)
        menu=None
        if kind in ADAPT:
            if kind in ("zeroU","zeroBoth"):
                u=BASE
            if kind in ("zeroH","zeroBoth"):
                m=0
                curvature=[0]*10
            pre=fitted(features,first)
            tune=[(pre(i)[0],y) for i,y in tuning]
            menu=propose(u,curvature,m,tune)
            fit=fitted(features,hist)
            funcs=[lambda ids,w=w:[dot(fit(i)[0],w) for i in ids] for w in menu]
        elif kind in EXTERNAL:
            funcs,flag=external(kind,features,hist)
            fallback+=flag
        else:
            funcs=[direct(kind,features,hist)]
        values=[f([i for i,y in b]) for f in funcs]
        scores=[score(v,b) for v in values]
        chosen=scores.index(min(scores))
        guesses.extend(funcs[chosen](ctest))
        trace.append([len(first),len(tuning),len(b),m,menu,scores,chosen,digest(values),digest(curvature)])
        if menu is not None:
            for (idx,y),p in zip(b,values[0],strict=True):
                x=fit(idx)[0]
                price=4*(p-y*Q)**2
                for k,(i,j,_) in enumerate(AXES):
                    curvature[k]+=price*x[i]*x[j]
                m+=1
            u=menu[chosen]
        previous=hist+b
    replay=funcs[chosen](dates[0][-1])
    check(len(previous)==sum(v in "01" for v in row))
    check(len(guesses)==184 and len(replay)==23 and all(0<=x<=Q for x in guesses+replay))
    return dict(trace=trace,guesses=guesses,replay=replay,fallback=fallback)


def run(kind):
    check(kind in ALL)
    features,dates,rows=data()
    return dict(method=kind,models=[lineage(kind,features,dates,row) for row in rows])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1])))
