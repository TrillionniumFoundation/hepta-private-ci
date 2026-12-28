"""One-hot regularized logistic benchmark. Evaluate each distinct visible input once."""
from collections import Counter
from hashlib import sha256
import json,sys,warnings
from pathlib import Path
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning
from lineage_source import check,digest,wire
from reg84_cases import data,counts,history,required,Q,PROJECTS


def fit(samples,g,success):
    k=len(PROJECTS)
    eye=np.eye(k)
    rows=[np.zeros(k),np.zeros(k)]
    labels=[0,1]
    weights=[1,1]
    for j,(n,u) in enumerate(samples):
        if j==g:
            n+=3
            u+=success
        for y,w in [(0,n-u),(1,u)]:
            if w:
                rows.append(eye[j])
                labels.append(y)
                weights.append(w)
    X,Y,W=map(np.asarray,(rows,labels,weights))
    clf=LogisticRegression(C=1.0,fit_intercept=True,solver="lbfgs",tol=1e-10,max_iter=600)
    clf.fit(X,Y,sample_weight=W)
    check(clf.classes_.tolist()==[0,1] and clf.n_iter_[0]<600)
    fitted=clf.predict_proba(X)[:,1]
    grad=W*(fitted-Y)
    residual=max(abs(grad.sum()),float(np.max(np.abs(X.T@grad+clf.coef_[0]))))
    p=clf.predict_proba(eye[g:g+1])[0,1]
    check(0<p<1 and np.isfinite(residual))
    return int(round(p*Q)),int(clf.n_iter_[0]),float(residual)


def run():
    warnings.simplefilter("error",ConvergenceWarning)
    check(sklearn.__version__=="1.8.0")
    values={}
    runs=mx=0
    peak=0.
    for i,cases in data():
        seq=[]
        for j in range(4):
            hist=counts(history(cases,j))
            batch=[]
            for g,success in required(cases,j):
                q,it,res=fit(hist,g,success)
                batch.append(q)
                runs+=1
                mx=max(mx,it)
                peak=max(peak,res)
            seq.append(batch)
        values[i]=seq
    return dict(version=sklearn.__version__,fits=runs,max_iter=mx,max_abs_gradient=peak,values=values)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
