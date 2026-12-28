"""Replay on source arc.network, ablations, precision stress and one-layer form."""
import sys
sys.dont_write_bytecode=True
import construct as c
from construct import np,arc
import json


def compile_one(spec,delta=1.e-6,K=32.):
    """Memory is consumed at t-1, with one direct edge for the current token."""
    dirs,targets,slopes,offsets,alpha=spec
    T,N,nd,classes=alpha.shape
    d=dirs.shape[2]
    k=T-1
    low,R,clock=c.bottom(k,d,delta)
    h=len(low["b"])
    # At time 1 the prefix is empty. At t>1 use the previous clock pulse.
    # A constant bias and the clock column span all choices, including t=1.
    intercept=np.r_[1.,np.zeros(k)]
    clock=np.column_stack([-clock.sum(1),clock])
    cur,prev,bs,outs=[],[],[],[]
    for t in range(T):
        for j in range(nd):
            if not np.any(alpha[t,:,j]):
                continue
            a=np.zeros((d,k))
            a[:,:t]=dirs[j,:t][::-1].T
            row=(a@R).reshape(-1)
            cur.append(slopes[:,None]*dirs[j,t])
            prev.append(np.column_stack([slopes[:,None]*row,
                         np.broadcast_to(K*clock[:,t],(N,k))]))
            bs.append(offsets+K*(intercept[t]-1))
            outs.append(alpha[t,:,j])
        cur.append(np.zeros((1,d)))
        prev.append(np.r_[np.zeros(d*k),K*clock[:,t]][None])
        bs.append(np.array([K*(intercept[t]-1)]))
        outs.append(-alpha[t].sum((0,1))[None])
    b=np.r_[low["b"],np.concatenate(bs)]
    w=np.zeros((len(b),len(b)))
    w[:h,:h]=low["w"]
    w[:h,h:]=np.vstack(prev).T
    return dict(win=np.column_stack([low["win"],np.vstack(cur).T]),w=w,b=b), np.vstack(outs)


def single(spec,x,K):
    p,out=compile_one(spec,K=K)
    return c.decode(arc.layer(x,p,"arc")[0][:,:,-len(out):])@out


def rounded(p,x):
    low={k:p["series_"+k] for k in ("win","w","b")}
    m=arc.layer(x,low,"arc")[0]
    B=(arc.B0+arc.DB*m).astype(np.float32).astype(float)
    wire=(B-arc.B0)/arc.DB
    top=arc.layer(wire,p,"arc")[0]
    return c.decode(top)@p["out"][len(p["b"]):]


def maximum(v):
    return float(abs(v).max())


def case(T,N,slope,n,diagnostic=False,off=-1.):
    x=np.random.default_rng(117).uniform(-1,1,(n,T,1))
    if T==3:
        grid=np.stack(np.meshgrid(*([np.linspace(-1,1,9)]*T)),axis=-1).reshape(-1,T,1)
        x=np.concatenate([x,grid])
    else:
        x=np.concatenate([x,np.ones((1,T,1)),-np.ones((1,T,1)),np.zeros((1,T,1))])
    y=c.truth(x)
    K=-32.*off
    spec=c.solve(T,N,slope,off=off)
    p=c.compile_network(spec,K=K)
    # Chunk only independent examples.
    z=np.concatenate([c.stream(p,b) for b in np.array_split(x,max(1,len(x)//96))])
    h=len(p["series_b"])
    out=dict(T=T,N=N,n=len(x),slope=slope,off=off,widths=[h,len(p["b"])],
             stored=sum(a.size for a in p.values()),nonzero=sum(int(np.count_nonzero(a)) for a in p.values()),
             max_weight=max(maximum(v) for v in p.values()),max_error=maximum(z-y),
             per_output=np.max(abs(z-y),axis=(0,1)).tolist(),per_step=np.max(abs(z-y),axis=(0,2)).tolist(),
             ideal_error=maximum(c.ideal(spec,x,off)-y),
             head_l1=np.abs(p["out"]).sum(0).tolist(),
             history_condition=float(np.linalg.cond(c.blocks(T)[3])))
    _,_,clock=c.bottom(T,1,1e-6)
    out["clock_condition"]=float(np.linalg.cond(clock))
    # Independently invoke the unchanged classifier on every prefix.
    batch=x[:17]
    source=np.stack([arc.network(p,"series",batch[:,:t],"arc")[0] for t in range(1,T+1)],axis=1)
    out["source_max_difference"]=maximum(source-z[:len(batch)])
    assert out["source_max_difference"]<1.e-8
    if diagnostic:
        base_y=y[:len(batch)]
        one=single(spec,batch,K)
        no_tail=c.compile_network(c.solve(T,N,slope,compensate=False,off=off),K=K)
        no_clock=dict(p,win=p["win"].copy())
        no_clock["win"][-T:]=0.
        no_B=c.stream(p,batch,muted=True)
        assert np.all(np.ptp(no_B,axis=0)<1.e-10)
        out["diagnostic_samples"]=len(batch)
        out["ablation_max_error"]={
            "two_layer":maximum(source-base_y),
            "one_layer":maximum(one-base_y),
            "no_compensation":maximum(c.stream(no_tail,batch)-base_y),
            "no_clock":maximum(c.stream(no_clock,batch)-base_y),
            "muted_B":maximum(no_B-base_y),
            "float32_B_only":maximum(rounded(p,batch)-base_y),
            "exact_flag":maximum(c.stream(p,batch,exact=True)-base_y)}
        out["tradeoff"]=[]
        for step in (1.e-2,1.e-4,1.e-6,1.e-8,1.e-10):
            trial=c.compile_network(spec,step,K=K)
            out["tradeoff"].append(dict(delta=step,fp64=maximum(c.stream(trial,batch)-base_y),
                rounded_wire=maximum(rounded(trial,batch)-base_y)))
        out["example"]={"x":batch[0,:,0].tolist(),"target":base_y[0].tolist(),"output":source[0].tolist()}
    return out


if __name__=="__main__":
    rows=[]
    for args in ((3,8,1.,512),(3,12,1.,512),(3,16,1.5,512),(3,24,2.,512),
                 (3,32,3.,512,True),(5,24,2.,128,True),
                 (5,24,2.,128,False,1.),(5,32,3.,128,True,1.)):
        row=case(*args)
        rows.append(row)
        print(row["T"],row["N"],row["max_error"],row.get("ablation_max_error"),flush=True)
    c.HERE.joinpath("assess.json").write_text(json.dumps(rows,indent=2,allow_nan=False)+"\n")
