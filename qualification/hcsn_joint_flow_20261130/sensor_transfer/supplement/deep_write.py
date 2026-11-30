"""Two recurrent layers with finite-maturity equity and a common-wall American put.

Every training arm receives only terminal class labels. The direct writer constructs
its own hidden targets on each iteration. No derivative enters its fit or acceptance.
"""
import argparse
import copy
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from benchmark import accuracy, bench_time, calibrate, speech
from finite_prices import Quotes
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.spatial.distance import cdist


def solve(A,B):
    return cho_solve(cho_factor(A,check_finite=False),B,check_finite=False)


def previous(x):
    return np.concatenate([np.zeros_like(x[:,:1]),x[:,:-1]],1)


class Deep:
    def __init__(self,d,h,seed,q):
        g=np.random.default_rng(seed)
        self.q=q
        self.layers=[]
        for a in (d,h):
            self.layers.append({"w":g.normal(size=(a,h))/np.sqrt(a),
                                "r":.3*g.normal(size=(h,h))/np.sqrt(h),
                                "b":np.full(h,.75)})
        self.grid=np.linspace(-14.,14.,16385)
        self.values=q.response(self.grid,"finite_put")[0]
        assert np.all(np.diff(self.values)>0)

    def forward(self,x):
        states=[]
        for block in self.layers:
            z=x@block["w"]+block["b"]
            m=np.zeros_like(z[:,0]);h=np.zeros_like(m)
            marg,acts,slopes=[],[],[]
            for drive in z.swapaxes(0,1):
                m=drive+.5*m+h@block["r"]
                h,der=self.q.response(m,"finite_put")
                marg.append(m);acts.append(h);slopes.append(der)
            margin=np.stack(marg,1);out=np.stack(acts,1);g=np.stack(slopes,1)
            states.append((x,margin,out,g));x=out
        return states

    def features(self,states):
        f=states[-1][2].reshape(len(states[-1][2]),-1)
        return np.column_stack([f,np.ones(len(f))])

    def readout(self,states,y,reg):
        H=self.features(states)
        gram=H.T@H/len(H)
        gram.flat[::len(gram)+1]+=reg
        W=solve(gram,H.T@y/len(y))
        res=H@W-y
        obj=.5*((res**2).sum()/len(y)+reg*(W**2).sum())
        return W,res,float(obj)

    def hidden_bp(self,states,dtop):
        # Full BPTT; includes dependence through both r and the leaky margin.
        grads=[]
        for block,(x,m,h,der) in zip(reversed(self.layers),reversed(states)):
            carry=np.zeros_like(h[:,0]);parts=[]
            for t in reversed(range(h.shape[1])):
                carry=(dtop[:,t]+carry@block["r"].T)*der[:,t]+.5*carry
                parts.append(carry)
            local=np.stack(parts[::-1],1)
            gl=local.reshape(-1,local.shape[-1])
            grads.append({"w":x.reshape(-1,x.shape[-1]).T@gl,
                          "b":gl.sum(0),"r":previous(h).reshape(-1,h.shape[-1]).T@gl})
            dtop=local@block["w"].T
        return grads[::-1]


def right_inverse(A):
    k=A.shape[1]
    gram=A.T@A
    gram.flat[::k+1]+=.05*np.trace(gram)/k+1e-6
    return solve(gram,A.T)


def hidden_targets(net,states,res,W):
    # Residual is actual minus target score. The upper linear inverse addresses
    # the whole sequence jointly. Both inverses use ridge stabilization.
    top=states[1][2]
    correction=(-res@right_inverse(W[:-1])).reshape(top.shape)
    target_top=np.clip(top+.5*correction,net.values[0],net.values[-1])
    target_m=np.interp(target_top,net.values,net.grid)
    b=net.layers[1]
    first=states[0][2]
    implied=target_m-.5*previous(target_m)-previous(target_top)@b["r"]-b["b"]
    diff=implied-first@b["w"]
    target_first=np.clip(first+diff@right_inverse(b["w"]),net.values[0],net.values[-1])
    return [target_first,target_top],float(np.mean((top+.5*correction<net.values[0])|(top+.5*correction>net.values[-1])))


def fit_block(net,block,inputs,target):
    # Forcing the desired previous state yields a linear regression. Actual
    # recurrent rollouts are always recomputed before accepting a write.
    h=target.shape[-1];d=inputs.shape[-1]
    marg=np.interp(target,net.values,net.grid)
    lifted=np.concatenate([inputs,previous(target),np.ones((*target.shape[:2],1))],2).reshape(-1,d+h+1)
    response=(marg-.5*previous(marg)).reshape(-1,h)
    base=np.vstack([block["w"],block["r"],block["b"]])
    gram=lifted.T@lifted/len(lifted)
    gram.flat[::len(gram)+1]+=.025
    delta=solve(gram,lifted.T@(response-lifted@base)/len(lifted))
    return {"w":delta[:d],"r":delta[d:d+h],"b":delta[-1]}


def restore(net,layers):
    for q,k in zip(net.layers,layers):
        for n in k:q[n][...]=k[n]


def measure(net,W,val,test):
    def score(pack):
        return [accuracy(net.features(net.forward(a))@W,pack[2]) for a in pack[:2]]
    return dict(val=score(val),test=score(test))


def train(net,X,Y,val,test,reg,kind,steps):
    original=copy.deepcopy(net.layers)
    start=bench_time()
    states=net.forward(X);W,res,obj=net.readout(states,Y,reg)
    secs=bench_time()-start
    curve=[dict(step=0,objective=obj,seconds=secs,**measure(net,W,val,test))]
    accepted=0
    adam_m=[{n:np.zeros_like(x) for n,x in b.items()} for b in net.layers]
    adam_v=copy.deepcopy(adam_m)
    for it in range(1,steps+1):
        start=bench_time()
        if kind=="write":
            targets,sat=hidden_targets(net,states,res,W)
            corrections=[fit_block(net,b,level[0],target) for b,level,target in zip(net.layers,states,targets)]
            prev=copy.deepcopy(net.layers)
            for scale in (1.,.5,.125,.03125):
                for o,d,b in zip(prev,corrections,net.layers):
                    for n in b:b[n][...]=o[n]+scale*d[n]
                candidate=net.forward(X);ww,rr,new=net.readout(candidate,Y,reg)
                if new < obj-1e-10:
                    states,W,res,obj=candidate,ww,rr,new
                    accepted+=1
                    break
            else:
                restore(net,prev)
        else:
            sat=None
            der=(res@W[:-1].T/len(X)).reshape(states[-1][2].shape)
            grads=net.hidden_bp(states,der)
            for b,gs,ms,vs in zip(net.layers,grads,adam_m,adam_v):
                for n in b:
                    ms[n]=.9*ms[n]+.1*gs[n]
                    vs[n]=.999*vs[n]+.001*gs[n]**2
                    b[n]-=.003*ms[n]/(1-.9**it)/(np.sqrt(vs[n]/(1-.999**it))+1e-8)
            states=net.forward(X)
            W,res,obj=net.readout(states,Y,reg)
        secs+=bench_time()-start
        if it in (1,2,4,8,12,16,24) or it==steps:
            curve.append(dict(step=it,objective=obj,seconds=secs,saturated_fraction=sat,
                              **measure(net,W,val,test)))
        if kind=="write" and accepted<it:
            # The deterministic update failed all registered step lengths.
            # Retrying the exact same parameters would produce identical proposals.
            if curve[-1]["step"]!=it:
                curve.append(dict(step=it,objective=obj,seconds=secs,saturated_fraction=sat,
                                  **measure(net,W,val,test)))
            break
    movement=[{n:float(np.linalg.norm(b[n]-o[n])) for n in b} for b,o in zip(net.layers,original)]
    return {"curve":curve,"accepted_writes":accepted,"layer_movements":movement}


def kernel(X,Y,val,test):
    x=X.reshape(len(X),-1)
    start=bench_time()
    dd=cdist(x,x,metric="sqeuclidean")
    median=np.median(dd[np.triu_indices(len(x),1)])
    def kernel_matrix(v,band):
        return np.exp(-cdist(v.reshape(len(v),-1),x,metric="sqeuclidean")/(band*median))
    candidates=[]
    for span in (.5,1.,2.):
        K=np.exp(-dd/(span*median))
        V=kernel_matrix(val[0],span)
        for reg in (1e-4,.001,.01):
            H=K.copy();H.flat[::len(H)+1]+=len(H)*reg
            a=solve(H,Y)
            candidates.append((accuracy(V@a,val[2]),span,reg,a))
    score,span,reg,a=max(candidates,key=lambda v:v[0])
    elapsed=bench_time()-start
    return dict(val=score,bandwidth_multiplier=span,ridge=reg,seconds=elapsed,
                test=[accuracy(kernel_matrix(t,span)@a,test[2]) for t in test[:2]])


def gradient_check(q):
    rng=np.random.default_rng(333)
    X=rng.normal(size=(9,5,3));Y=rng.normal(size=(9,4))
    n=Deep(3,5,100,q)
    st=n.forward(X);W,r,_=n.readout(st,Y,.03)
    grad=n.hidden_bp(st,(r@W[:-1].T/len(X)).reshape(st[-1][2].shape))
    checks={}
    for i in range(2):
        for v in n.layers[i]:
            direction=rng.normal(size=n.layers[i][v].shape)
            direction/=np.linalg.norm(direction)
            def test(eps):
                n.layers[i][v]+=eps*direction
                value=n.readout(n.forward(X),Y,.03)[2]
                n.layers[i][v]-=eps*direction
                return value
            fd=(test(1e-5)-test(-1e-5))/2e-5
            analytic=(grad[i][v]*direction).sum()
            checks[str(i)+v]=float(abs(fd-analytic))
    assert max(checks.values())<1e-7
    return checks


def main(base,prices,out):
    q=Quotes(prices)
    report={"gradient_checks":gradient_check(q),"pricing_hashes":q.hashes,"runs":[]}
    for seed in range(1,6):
        (xp,yp),_,_,val,test=calibrate(speech(seed,base))
        Y=4*(np.eye(4)[yp]-.25)
        net=Deep(xp.shape[-1],12,seed,q)
        row={"seed":seed,"train":len(xp),"width":12,"steps_planned":[12,24],"reg":.03}
        row["kernel"]=kernel(xp,Y,val,test)
        original=copy.deepcopy(net.layers)
        row["write"]=train(net,xp,Y,val,test,.03,"write",12)
        restore(net,original)
        row["bp"]=train(net,xp,Y,val,test,.03,"bp",24)
        report["runs"].append(row)
        out.write_text(json.dumps(report,indent=2)+"\n")
        print(seed,row["write"]["accepted_writes"],{k:row[k]["curve"][-1]["test"] for k in ["write","bp"]},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("base","prices","out"):p.add_argument(n,type=Path)
    a=p.parse_args();main(a.base,a.prices,a.out)
