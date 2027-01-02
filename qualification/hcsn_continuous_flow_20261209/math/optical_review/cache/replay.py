"""Rebuilt R23 numerical replay and R25 core, no framework graph or timing emulation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'paired'))
from shared import *
CACHE=BASE/'cache'
ARMS=['inverse','closed','reverse','cached']

def update(x,t,state,arm):
    f,p,h,z,mu,s,w=state
    n=len(x)
    shifted=x-x.mean(0)
    r=t-z@w
    raw=r@w.T
    br=raw-raw.mean(0)-z*(z*raw).mean(0)
    a=np.square(w).sum(axis=1)+.01
    q=br*s/(h*a)
    L=np.clip(np.arcsinh(q),-1.,1.)
    u=h*h*np.divide(q,L,where=q!=0.,out=np.ones_like(q))
    colmean=u.mean(0)
    u/=colmean
    m=4*n*s*s/(a*colmean)
    xsum=u.T@shifted
    D=u.T@(shifted*shifted)-(xsum*xsum)/u.sum(0)[:,None]+.01*n
    if arm=='inverse':
        centered=L-(u*L).sum(0)/u.sum(0)
        rhs=(u*centered).T@shifted
        negative=rhs/m[:,None]
    else:
        if arm=='closed':
            negative=(h*br).T@x/(4*n*s[:,None])
        else:
            if arm=='reverse':
                h=radial(x,p)
                z,mu,s=normalize(h)
            dz=2./n*((z@w-t)@w.T)
            ds=-np.sum(z*dz,axis=0)/s
            dh=dz/s+ds*z/n
            dh-=dh.mean(axis=0)
            dd=-(h*dh)/16.
            negative=2.*(dd.T@x-dd.sum(axis=0)[:,None]*p)
        rhs=negative*m[:,None]
    v=np.clip(p+8.*rhs/D,-1.,1.)-p
    slope=float(np.sum(v*negative))
    assert slope>1.e-16
    for j in range(41):
        step=2.**(-j)
        cand=evaluate(x,t,p+step*v)
        if cand[0]<=f-.0001*step*slope:
            return cand,j,negative
    raise RuntimeError('Armijo test failed')

def trial(X,Y,seed,held,shift=None):
    train=np.delete(np.arange(len(X)),held)
    x,y=X[train],Y[train]
    p=centers(x,y,seed)
    target=2.*np.eye(10)[y]-1.
    b=target.mean(axis=0)
    t=target-b
    arms=ARMS+(['adaptive'] if shift else [])
    states={arm:evaluate(x,t,p) for arm in arms}
    back={arm:[] for arm in arms}
    delta=dict(center=0.,readout=0.,negative=0.,loss=0.)
    adaptive=dict(graph_forwards=1,rebuilt=0,graph_rejections=0,all_candidates=0)
    ready=True
    for k in range(20):
        for arm in arms:
            if arm=='adaptive':
                mode='cached' if ready else 'reverse'
                if not ready:
                    adaptive['rebuilt']+=1
                    adaptive['graph_forwards']+=1
            else:mode=arm
            now,j,g=update(x,t,states[arm],mode)
            if arm=='adaptive':
                adaptive['all_candidates']+=1+j
                ready=(k<19 and j>=1)
                if k<19:
                    adaptive['graph_forwards']+=j
                    adaptive['graph_rejections']+=max(0,j-1)
            states[arm]=now
            back[arm].append(j)
            if arm=='inverse':
                first=now
                ref=g
            else:
                for key,i in [('center',1),('readout',-1),('loss',0)]:
                    delta[key]=max(delta[key],peak(now[i]-first[i]))
                delta['negative']=max(delta['negative'],peak(g-ref))
    rows={}
    predictions=[]
    for arm in arms:
        f,p2,h,z,mu,s,w=states[arm]
        scores=(radial(X[held],p2)-mu)/s@w+b
        pred=scores.argmax(axis=1).astype('u1')
        rows[arm]=dict(loss=f,sha=digest(pred),correct=int(sum(pred==Y[held])))
        predictions.append(pred)
        assert np.array_equal(predictions[0],pred) and back[arm]==back['inverse']
    if shift:
        assert adaptive['graph_forwards']==20+adaptive['graph_rejections']
        assert adaptive['rebuilt']==sum(j==0 for j in back['adaptive'][:-1])
        assert adaptive['all_candidates']==sum(back['adaptive'])+20
        ordered={key:dict(correct=v['correct'],sha=v['sha'],loss=v['loss']) for key,v in rows.items()}
        max_diff=dict(center=delta['center'],weight=delta['readout'],loss=delta['loss'],gradient=delta['negative'])
        return dict(seed=seed,start=int(held[0]),shift=shift,n=len(held),center_sha=digest(p),
                    models=ordered,adaptive=adaptive,max_err=max_diff,choices=back),np.column_stack(predictions)
    return dict(seed=seed,start=int(held[0]),n=len(held),center_sha=digest(p),max_err=delta,
                models=rows,choices=back),np.column_stack(predictions)

def main():
    X,Y=datasets()
    out=dict(input_sha=INPUT,arms=ARMS,loss_tolerance=TOL,folds=[])
    parts=[]
    for seed in SEEDS:
        for ids in SPLITS:
            row,p=trial(X,Y,seed,ids)
            out['folds'].append(row)
            parts.append(p)
    persist(CACHE,out,predictions=np.concatenate(parts),labels=Y.astype('u1'),indices=np.concatenate(SPLITS).astype('u2'))
if __name__=='__main__':main()
