"""Apply the locked UCI experts to a new source. No labels from the new source are inputs."""
from pathlib import Path
from hashlib import sha256
import os,sys
from reg123_route import rank,measured,policies,CAL,LOCK,CAL_D,RULES,BASES
from reg123_weight import native
from reg124_freeze import data,rows,COUNT
from lineage_source import check,digest,wire


def encode(bits):
    check(len(bits)>0 and not set(bits)-{"0","1"})
    return format(int("1"+bits,2),"x")


def decode(raw,size):
    text=bin(int(raw,16))[3:]
    check(len(text)==size and encode(text)==raw)
    return text


def source():
    old=data("reg123_frozen")
    ab=data("reg123_ab")
    check(digest(ab)==CAL and digest(old)==LOCK and old["ab"]==ab["ab"])
    return [(CAL_D[i],r,int(ab["labels"][i])) for i,r in enumerate(old["results"][:192])]


def features(training,test):
    # The ranks are determined only by the fit set. Location 3 is unseen in the original S.
    chosen=[(d,row,label) for d,row,label in training if row[0]!=row[2]]
    labels=[int(r[2]==y) for d,r,y in chosen]
    check(set(labels)=={0,1})
    first=sorted(r[1] for _,r,_ in chosen)
    second=sorted(r[3] for _,r,_ in chosen)

    def row(d,r):
        p,g,q,h,m,_,_=r
        a,b=rank(first,g),rank(second,h)
        return (d,p,q,a,b,[g/1e6,h/1e6,a,b,q,int(d==0),int(d==1),int(d==2),m])
    return [row(d,r) for d,r,y in chosen],labels,[row(3,r) for r in test]


def controls(times,train,target,fresh):
    import numpy,scipy,sklearn
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import ExtraTreesClassifier
    vs=[numpy.__version__,scipy.__version__,sklearn.__version__]
    check(vs==["2.3.5","1.17.0","1.8.0"])
    x=numpy.array([v[-1] for v in train],dtype="float64")
    z=numpy.array([v[-1] for v in fresh],dtype="float64")
    check(x.shape==(len(target),9) and z.shape==(len(fresh),9))
    lr=make_pipeline(StandardScaler(),LogisticRegression(C=1.,solver="lbfgs",max_iter=2000,random_state=123))
    forest=ExtraTreesClassifier(n_estimators=256,min_samples_leaf=5,max_features="sqrt",
                                n_jobs=1,random_state=123)
    actions={}
    proof={}
    for key,model in zip(BASES,(lr,forest),strict=True):
        measured(key+"_fit",times,model.fit,x,target)
        prob=measured(key+"_predict",times,model.predict_proba,z)
        check(list(model.classes_)==[0,1] and numpy.isfinite(prob).all())
        check(numpy.min(prob)>=0 and numpy.max(prob)<=1)
        proof[key]=digest([float(q).hex() for q in prob[:,1]])
        actions[key]="".join(str(int(row[1]!=row[2] and p>0.5))
                             for row,p in zip(fresh,prob[:,1],strict=True))
    it=int(lr[-1].n_iter_[0])
    check(it<2000 and len(forest.estimators_)==256)
    return dict(versions=vs,iterations=it,probabilities=proof,actions=actions)


def run(folder,kind,times):
    pool=source()
    v=rows()
    tr,y,te=measured("features",times,features,pool,v)
    check(len(tr)==192 and len(te)==COUNT)
    if kind=="stats":
        answer=measured("including_imports",times,controls,times,tr,y,te)
        check(set(answer["actions"])==set(BASES))
    else:
        owned,fn=native(folder) if folder else ([],None)
        try:
            answer=measured("rules",times,policies,fn,tr,y,te)
        finally:
            for f in owned:
                os.close(f)
        check(set(answer["actions"])==set(RULES))
    answer["actions"]={k:encode(x) for k,x in answer["actions"].items()}
    answer["input"]=digest(v)
    answer["source"]=digest(pool)
    return answer


if __name__=="__main__":
    timings={}
    kind=sys.argv[1] if len(sys.argv)>1 else "rules"
    check(kind in ("stats","rules"))
    result=run(Path(sys.argv[2]) if len(sys.argv)==3 else None,kind,timings)
    if len(sys.argv)>1:
        with Path(kind+"_fixed_cost.json").open("xb") as out:
            out.write(wire(timings))
    sys.stdout.buffer.write(wire(result))
