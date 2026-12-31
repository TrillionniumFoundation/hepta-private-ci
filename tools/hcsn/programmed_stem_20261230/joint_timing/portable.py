"""Use a canonical rational inverse and original Portable tensor multiplication."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from timing import *
from bounds import response
from dense import run as sequential,ARMS
from matching_read import project,original

def coefficients_at_anchor(P,scale):
    import numpy as np
    # Rational centers of certified intervals. Intern only the actually distinct values.
    c,d,e=[(z.l+z.h)/2 for z in response(F(1,64))]
    m=18/d+2/(d+e)
    factor=F(float(scale))
    cache={}
    def values(first,last,total):
        key=int(first),int(last),int(total)
        if key in cache:return cache[key]
        f,l,u=key
        correction=c*((f+l)/(d+e)+u/d)/(1+c*m)
        def encode(a):return float(factor*a)
        left=encode(((d*f-e*l)/(d-e)-correction)/(d+e))
        right=encode(((d*l-e*f)/(d-e)-correction)/(d+e))
        neg=encode((-1-correction)/d)
        pos=encode((1-correction)/d)
        result=(left,right,neg,pos)
        cache[key]=result
        return result
    tab=np.array([values(a,b,s) for a,b,s in zip(P[0],P[-1],P[1:-1].sum(axis=0))])
    w=np.empty(P.shape,dtype="<f8")
    w[0]=tab[:,0]
    w[-1]=tab[:,1]
    w[1:-1]=np.where(P[1:-1]>0,tab[None,:,3],tab[None,:,2])
    return np.ascontiguousarray(w.reshape(2560,28).T)

def portable(block,obj,K,slot,kind):
    import numpy as np
    if kind!="anchor":return weights(block,obj,K,slot,kind)
    dst=dict(block)
    _,b,Q,_,c=obj
    _,alpha,beta,scale,_,gb=c
    P=2*b[BLOCK].astype("i8").reshape(20,-1)-1
    prod=K.Portable()
    g=prod(K.gate(BLOCK,2560,alpha,3*beta),Q[:,:32].T).astype("<f4")
    dst["gate.weight"]=np.tile(g,(20,1))
    dst["gate.bias"]=np.full(2560,gb-14*np.log(128),dtype="<f4")
    encoded=coefficients_at_anchor(P,scale)
    out=np.empty_like(block["out.weight"])
    for j,chunk in enumerate(K.out_pages(Q[:,32:],encoded,prod)):
        out[j*128:(j+1)*128]=chunk
    dst["out.weight"]=out
    return dst

def subset():
    return dict(parent={"base":("nominal","8"),"table":("8",)},anchor=ARMS["anchor"])

def matched(work):
    obj,reg,K,A=init(work)
    src=original(work,obj,reg,K)
    target=obj[1][BLOCK]
    slot=choose(2*target.astype("f8").reshape(20,128,28)-1)
    data=table()
    out={}
    edits={}
    ref=None
    for g,spec in subset().items():
        W=portable(src,obj,K,slot,g)
        edits[g]=describe(src,W)
        for k,y in project(A,obj,W,spec,data):
            if ref is None:ref=y
            out[k]=stats(y,target,ref)
        del W
    return dict(arms=out,edits=edits,authority=obj[0]["authority"],target=sha(target))

if __name__=="__main__":
    work=Path(sys.argv[1]).resolve()
    if len(sys.argv)==2:r=matched(work)
    else:
        need(sys.argv[2]=="dense")
        r=sequential(work,portable,subset())
    print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False))
