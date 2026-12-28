"""Matched-label independent estimators. New reference labels are never loaded."""
from hashlib import sha256
from pathlib import Path
import sys
from reg123_route import build,measured,BASES
from lineage_source import check,wire,digest


def controls(times):
    import numpy,scipy,sklearn
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import ExtraTreesClassifier
    vs=[numpy.__version__,scipy.__version__,sklearn.__version__]
    check(vs==["2.3.5","1.17.0","1.8.0"])
    train,target,fresh=measured("features",times,build)
    x=numpy.array([v[-1] for v in train],dtype="float64")
    z=numpy.array([v[-1] for v in fresh],dtype="float64")
    check(x.shape==(len(target),9) and z.shape==(1064,9))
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


if __name__=="__main__":
    times={}
    result=measured("including_imports",times,controls,times)
    with Path("control_cost.json").open("xb") as out:
        out.write(wire(times))
    sys.stdout.buffer.write(wire(result))
