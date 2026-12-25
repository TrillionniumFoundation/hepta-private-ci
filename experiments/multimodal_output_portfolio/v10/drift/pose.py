"""Expand visual support and condition the mixture on observable difficulty."""
from capped import (c,m,np,sys,Path,json,dataset,scale,compact,K,NC,N,ACTIONS,stats,summary,diff,
                    minimize,linprog,baseline,stats_for,stressed)
from residual import LIMIT,weights,score_batch,rounding,restrict
from local_center import local_mean,residual_bank
from scipy.special import expit
from scipy.ndimage import shift

PARAM=("baseline","accent")
WIDTH=64
LABELS=np.repeat(np.arange(4),WIDTH)
TEMPERATURE=.01
TAIL_WEIGHT=.1
POSE_SHIFT=.70
SLOTS=15
GROUPS=('dev','reference','two_phrases')


def augment(cache,extra):
    data=dataset(cache,extra)
    raw,_=m.load_cache(cache)
    extended=[]
    for i,(a,x,y,_) in enumerate(data):
        z,words,label,spec,v=raw[min(i,2)]
        picks={p:min((words[r],r) for r in np.flatnonzero((z==p)&(label==3)))[1] for p in np.unique(a)}
        ix=[picks[p] for p in a]
        frames=v[ix,:5].reshape(len(a),5,100)
        audio=spec[ix,:20]
        np.testing.assert_allclose(frames.mean(1),x[:,182:282],atol=1.e-12)
        np.testing.assert_allclose(audio.mean(1),x[:,142:182],atol=1.e-12)
        extended.append((a,x,y,(frames,audio)))
    return extended


def features(f,a):
    def rms(z):return np.sqrt(np.mean(z*z,axis=tuple(range(1,z.ndim))))
    v=f.mean(1)
    s=a.mean(1)
    raw=np.column_stack([v.mean(1),v.std(1),s.mean(1),s.std(1),rms(np.diff(f,axis=1)),
              rms(f[:,-1]-f[:,0]),rms(f[:,0]-v),rms(f[:,-1]-v),
              rms(np.diff(a,axis=1)),rms(a-s[:,None]),a.mean(2).std(1),
              rms(v.reshape(-1,10,10)[:,:,1:]-v.reshape(-1,10,10)[:,:,:-1])])
    return raw


def train_gate(train):
    actor,x,y,(fr,au)=train
    labels=np.zeros(len(x))
    for k in range(4):
        val=actor%4==k
        fold=restrict(train,~val)
        pred=rounding(local_mean(fold,x[val],PARAM))
        labels[val]=score_batch(pred,[q[val] for q in y],scale(fold))[:,0]
    z=c.average(features(fr,au),actor)
    target=c.average(labels,actor)
    mid=z.mean(0)
    sc=np.maximum(1.e-6,z.std(0))
    z=(z-mid)/sc
    beta=np.linalg.solve(z.T@z+np.eye(z.shape[1])*len(z),z.T@(target-target.mean()))
    return mid,sc,beta,max(float((z@beta).std()),.01)


def gate(params,f,a):
    mid,sc,beta,sd=params
    return expit(((features(f,a)-mid)/sc)@beta/sd)


def poses(frame):
    """A single visible five-frame trajectory creates 15 label-independent deformations."""
    d=frame-frame.mean(0)
    static=list(d)
    paths=[np.tile(g,6) for g in d]
    for ids in ([0,1,2,3,4,3],[4,3,2,1,0,1]):
        static.append(d[ids[0]])
        paths.append(d[ids].ravel())
    return np.array(static),np.array(paths)


def atoms(mu,bank,frames):
    values=[np.eye(4)[LABELS]]
    di,dv=poses(frames)
    for j in (1,2,3):
        b=mu[j][:,None]
        initial=[b]+[b+r[j-1]*bank[j].transpose(1,0,2) for r in ACTIONS]
        if j==1:
            initial.append(np.tile(b,(1,SLOTS,1)))
        else:
            initial.append(b+(di if j==2 else dv)[None])
            square=b.reshape(4,-1,10,10)
            for y,x in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                move=(0.,0.,y*POSE_SHIFT,x*POSE_SHIFT)
                estimate=shift(square,move,order=1,prefilter=False,mode="nearest")
                initial.append(estimate.reshape(4,1,-1))
        output=np.concatenate(initial,axis=1)
        assert output.shape[1]==WIDTH
        values.append(np.rint(255*output.reshape(4*WIDTH,-1).clip(0.,1.))/255)
    return values


def coefficients(values,truth,w):
    size=4*WIDTH
    kernel=np.ones((size+4,size+4))
    gain=[]
    for j,(v,t) in enumerate(zip(values,truth,strict=True)):
        ds=c.distance(np.vstack([v,t])[None],w[j],j)[0]
        kernel*=np.exp(-.25*ds)
        gain.append(np.exp(-ds[np.arange(size),size+LABELS]))
    cross=kernel[:size,size:].mean(1)
    const=kernel[size:,size:].mean()
    h=kernel[:size,:size]-cross[:,None]-cross[None,:]+const
    g=np.column_stack(gain)
    m0=np.exp(m.ETA*(1.-.15*g.sum(1)-.4*g.prod(1)))
    return h,m0


def build(train,bag):
    a,x,y,(frames,audio)=bag
    mu=local_mean(train,x,PARAM)
    bank=residual_bank(train,PARAM)
    w=scale(train)
    g=gate(train_gate(train),frames,audio)
    rows=[coefficients(atoms(p,bank,f),t,w)
          for p,f,t in zip(zip(*mu),frames,zip(*y),strict=True)]
    return a,g,np.array([z[0] for z in rows]),np.array([z[1] for z in rows])


def columns(lock,expand):
    """A palette of products and mixtures. All pure columns obey the donor budget."""
    cols=[]
    labels=[]
    for j in range(4):
        pos=j*WIDTH
        group=[np.eye(4*WIDTH)[pos]]
        for k in range(3):
            v=np.zeros(WIDTH*4)
            v[pos+1+k*K:pos+1+(k+1)*K]=1./K
            group.append(v)
        for key in ['local_protect_ce','local_protect_h','local_allow01']:
            v=np.zeros(WIDTH*4)
            v[pos:pos+N]=4*compact(lock['laws'][key]).reshape(4,N)[j]
            assert v.min()>=-1.e-12
            group.append(np.maximum(v,0.)/np.maximum(v,0.).sum())
        if expand:
            group.extend(np.eye(4*WIDTH)[pos+N:pos+WIDTH])
        cols.extend(group)
        labels.extend([j]*len(group))
    result=np.array(cols)
    assert np.max(abs(result.sum(1)-1))<1.e-12
    donors=result.reshape(len(cols),4,WIDTH)[:,:,1:N].reshape(len(cols),4,3,K).sum(2)
    assert donors.max()<=.125+1.e-11
    return result


def controls(g,bank,use_gate):
    if not use_gate:
        return np.broadcast_to(bank,(len(g),*bank.shape))
    return np.concatenate([(1-g)[:,None,None]*bank,g[:,None,None]*bank],axis=1)


def term(z):
    val=z-LIMIT
    return TAIL_WEIGHT*z+TEMPERATURE*np.logaddexp(0.,val/TEMPERATURE)


def optimize(raw,bank,use_gate,cap):
    a,g,h,mom=raw
    rows=weights(a)
    projection=controls(g,bank,use_gate)
    gram=projection@h@projection.transpose(0,2,1)
    risk=np.einsum("n,nij,nj->i",rows,projection,mom)
    k=8 if use_gate else 4
    eq=np.repeat(np.eye(k),len(risk)//k,axis=1)
    mass=np.full(k,.25)
    def recover(u):
        z=gram@u
        cost=z@u
        grad=2*(rows*(TAIL_WEIGHT+expit((cost-LIMIT)/TEMPERATURE)))@z
        return float(rows@term(cost)),grad
    init=np.zeros(len(risk))
    init[::len(risk)//k]=.25
    assert risk@init<cap
    res=minimize(lambda u:recover(u)[0],init,jac=lambda u:recover(u)[1],method="SLSQP",
                 bounds=[(0.,.25)]*len(init),
                 constraints=[dict(type="eq",fun=lambda u:eq@u-mass,jac=lambda u:eq),
                              dict(type="ineq",fun=lambda u:cap-1.e-9-risk@u,jac=lambda u:-risk)],
                 options=dict(ftol=1.e-12,maxiter=2400))
    u=np.maximum(res.x,0.).reshape(k,-1)
    u=(u/u.sum(1,keepdims=True)/4).ravel()
    assert abs(eq@u-mass).max()<1.e-12 and risk@u<=cap
    y,dy=recover(u)
    dual=linprog(np.r_[-mass,cap],A_ub=np.c_[eq.T,-risk],b_ub=dy,
                 bounds=[(None,None)]*k+[(0,None)])
    assert dual.success
    price=max(0.,float(dual.x[-1]))
    lower=y-u@dy-price*cap+.25*(dy+price*risk).reshape(k,-1).min(1).sum()
    assert -1.e-10<=y-lower<1.e-5,(y,lower,res.message)
    record=dict(support=int((u>1.e-9).sum()),success=bool(res.success),value=y,lower=float(lower),
                 gap=float(y-lower),price=price,moment=float(risk@u))
    record["weights"]={int(i):float(z) for i,z in enumerate(u) if z>1.e-13}
    return record


def evaluate(raw,bank,use_gate,record):
    a,g,h,mom=raw
    proj=controls(g,bank,use_gate)
    u=np.zeros(proj.shape[1])
    for k,v in record["weights"].items():
        u[int(k)]=v
    groups=8 if use_gate else 4
    u=u.reshape(groups,-1)
    u=(u/u.sum(1,keepdims=True)/4).ravel()
    choice=proj.transpose(0,2,1)@u
    assert np.max(abs(choice.reshape(len(a),4,WIDTH).sum(2)-.25))<1.e-10
    scores=np.column_stack([np.einsum('ni,nij,nj->n',choice,h,choice),(choice*mom).sum(1)])
    return scores,c.average(scores,a),choice


def train(bags,lock):
    tr,dev=bags[:2]
    raw=build(tr,dev)
    cap=lock["cap"]
    report=dict(cap=cap,plans={})
    for expand in (False,True):
        bank=columns(lock,expand)
        for use_gate in (False,True):
            key=('pose' if expand else 'base')+('_gated' if use_gate else '_global')
            row=optimize(raw,bank,use_gate,cap)
            scores,rows,choice=evaluate(raw,bank,use_gate,row)
            row.update(expand=expand,use_gate=use_gate,summary=summary(rows),
                       above=int((scores[:,0]>LIMIT).sum()),
                       new_mass=float(choice.reshape(len(choice),4,WIDTH)[:,:,N:].sum((1,2)).mean()))
            report['plans'][key]=row
    return report


def assess(bags,lock,plans):
    tr=bags[0]
    out={}
    for key,bag in zip(GROUPS,bags[1:],strict=True):
        raw=build(tr,bag)
        old,_=baseline(tr,bag)
        p=np.zeros((4,WIDTH))
        p[:,:N]=compact(lock["laws"]["local_protect_ce"]).reshape(4,N)
        ref=np.column_stack([raw[2]@p.ravel()@p.ravel(),raw[3]@p.ravel()])
        stage3=c.average(ref,raw[0])
        rows={}
        for name,rec in plans["plans"].items():
            scores,s,choice=evaluate(raw,columns(lock,rec['expand']),rec["use_gate"],rec)
            cap=stats(scores,s)
            rows[name]=dict(mean=cap["mean"],high=cap["h95"],above=cap["out_of_range"],
                 actors_above=cap["actors_above"],excess=float(np.average(
                     np.maximum(0,scores[:,0]-LIMIT),weights=weights(raw[0]))),
                 new_mass=float(choice.reshape(len(choice),4,WIDTH)[:,:,N:].sum((1,2)).mean()),
                 versus_3=diff(s,stage3))
            if name=="pose_gated":
                rows[name].update(vs_v9=diff(s,old),h_interval=cap["h_interval"],
                    changed_to_over=int(((scores[:,0]>LIMIT)&(ref[:,0]<=LIMIT)).sum()),
                    changed_to_pass=int(((scores[:,0]<=LIMIT)&(ref[:,0]>LIMIT)).sum()))
            if key=='dev':assert np.max(abs(np.asarray(rec["summary"])-cap["mean"]))<1.e-10
        out[key]=rows
    return out


if __name__=="__main__":
    bags=augment(*map(Path,sys.argv[1:3]))
    cap=json.loads(Path('cap_lock.json').read_text())
    out=train(bags,cap) if len(sys.argv)==3 else assess(bags,cap,json.loads(Path(sys.argv[3]).read_text()))
    print(json.dumps(out,allow_nan=False))

