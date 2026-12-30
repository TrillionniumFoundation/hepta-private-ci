"""T-only balanced direction and gate projection. Independent of hindsight routines."""
from game import *
def targets():
    w=parent();x=features(read('T'),w);y=payments(x);px=y[x.ix]
    w['gate_0'].fill(1.);w['gate_1'].fill(0.)
    _,_,p,b,d=evaluate(x,w)
    side=np.where(np.all(px[:,:,0]-px[:,:,1]-.50>0,1),1,np.where(np.all(-px[:,:,0]-px[:,:,1]-.50>0,1),-1,0))
    val=np.min(side[:,None]*px[:,:,0]-px[:,:,1]-.5,axis=1)
    score=np.minimum(val,4)*G**x.j
    v=B(x=x,y=y,p=p,b=b,d=d,side=side,score=score,days=np.unique(x.mark//DAY))
    v.pairs=[];v.groups=[]
    for day in v.days:
        candidates=np.flatnonzero((x.mark//DAY==day)&(side!=0))
        v.groups.append(candidates)
        up=candidates[side[candidates]==1];down=candidates[side[candidates]==-1]
        v.pairs.append(np.array([(i,j)for i in up for j in down if x.ix[i]//4!=x.ix[j]//4],int).reshape(-1,2))
    return v
def sweep(v):
    ids=np.flatnonzero(v.side!=0);record=[]
    for j,s in product(range(60),(-1,1)):
        # A strict tie at sign=0 is outside these open decision cells.
        rhs=np.maximum(0.,-v.b[:,1])-v.side*v.d[:,1];m=v.p*v.side*v.x.base[:,j]*s
        u=ids[m[ids]!=0];cross=rhs[u]/m[u]
        points=np.unique(np.r_[0.,cross[cross>0]])
        test=points+.5*np.diff(np.r_[points,points[-1]+1])
        ok=test[:,None]*m>rhs
        picks=np.ones(len(test),bool)
        for pair in v.pairs:
            picks&=(ok[:,pair[:,0]]&ok[:,pair[:,1]]).any(1)
        if picks.any():
            i=np.flatnonzero(picks)[0];val=points[i];step=val+min(.0001,test[i]-val)
            record.append(dict(coordinate=j,sign=s,minimum=val,chosen=step*s,interval_end=points[i+1] if i+1<len(points)else ''))
    record.sort(key=lambda r:r['minimum']);return record
def training(v,axis,mode):
    w=parent();g0=np.r_[w['gate_0'],w['gate_1'][:,0]];F=np.c_[np.ones(v.x.n),v.x.E]
    if axis is not None:w['odd_1'][axis['coordinate'],0]+=axis['chosen']
    tmp={k:z.copy()for k,z in w.items()};tmp['gate_0'].fill(1.);tmp['gate_1'].fill(0.)
    x=v.x;tab,_,p,b,d=evaluate(x,tmp)
    possible=(tab[:,1]==v.side)&(v.side!=0)
    hole=np.zeros_like(b)
    for j in range(4):
        use=x.j==j;hole[use]=(w[f'{j}_hole_0']+x.E[use]@w[f'{j}_hole_1']).clip(-8,0)
    theta=np.maximum(.90,-hole/np.maximum(1.e-12,(b+abs(d)-hole)/p[:,None]))
    rank=v.score if mode=='return'else F@g0-theta[:,1]
    ids=[]
    if axis is None:
        for group in v.groups:
            q=group[possible[group]]
            if len(q):ids.append(q[np.argmax(rank[q])])
    else:
        for pair in v.pairs:
            q=pair[possible[pair].all(1)];assert len(q)>0
            a=rank[q];i=np.lexsort((a.sum(1),a.min(1)))[-1];ids.extend(q[i])
    ids=np.array(ids);target=np.zeros(len(x.time),'i1');target[x.ix[ids]]=v.side[ids]
    hit=target[x.ix]!=0;used=abs(target).reshape(-1,4);assert (used.sum(1)<=1).all()
    r=(1-used.cumsum(1)+used).ravel()[x.ix];rows=np.arange(x.n)
    eligible=tab[rows,r]!=0;threshold=theta[rows,r][eligible];sign=np.where(hit[eligible],1.,-1.)
    A=sign[:,None]*F[eligible];res=sign*(threshold-F[eligible]@g0)
    return B(A=A,rhs=res,g0=g0,w=w,target=target)
def solve_gate(v,t,margin,method):
    A=t.A;rhs=t.rhs+margin
    if method=='direct':
        out=linprog(np.ones(260),A_ub=np.c_[-A,A],b_ub=-rhs,bounds=(0,None),
                   options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
        assert out.success,out.message
        delta=out.x[:130]-out.x[130:];dual=-out.ineqlin.marginals
        obj=rhs@dual/max(1.,abs(A.T@dual).max())
        assert abs(abs(delta).sum()-obj)<1.e-7
    else:
        # Same L1 objective and constraints, optimized via a soft squared-hinge penalty.
        delta=np.zeros(130);m=q=0.;obj=0.
        for i in range(1,1601):
            grad=np.sign(delta)-1000.*(A.T@np.maximum(0.,rhs-A@delta))
            m=.9*m+.1*grad;q=.999*q+.001*grad**2
            delta-=.005*(m/(1-.9**i))/(np.sqrt(q/(1-.999**i))+1.e-8)
    g=t.g0+delta;w={k:z.copy()for k,z in t.w.items()};w['gate_0']=g[:1];w['gate_1']=g[1:,None]
    a=evaluate(v.x,w)[1]
    if method=='direct':assert np.array_equal(a,t.target)
    return w,dict(margin=margin,l1=abs(delta).sum(),dual=obj,max_violation=max(0.,np.max(rhs-A@delta)),miss=int((a!=t.target).sum()),
                  changed=int((delta!=0).sum()),targets=int(abs(t.target).sum()))
def train():
    hashes();s=get('seal.json');v=targets();sol=sweep(v);assert sol;save('dual_sweep.csv',sol)
    first=next((r for r in sol if r['coordinate']==3),None);log={};weights={}
    pos=next((r for r in sol if r['coordinate']==3 and r['sign']==1),None)
    neg=next((r for r in sol if r['coordinate']==3 and r['sign']==-1),None)
    for arm,axis,score,margin,method in [
            ('dual_min_l1',sol[0],'return',.001,'direct'),('dual_first',first,'return',.001,'direct'),
            ('dual_first_positive',pos,'return',.001,'direct'),('dual_first_negative',neg,'return',.001,'direct'),
            ('dual_gate_rank',sol[0],'gate',.001,'direct'),('dual_buffer',sol[0],'return',.05,'direct'),
            ('dual_adam',sol[0],'return',.001,'adam'),('gate_single',None,'return',.001,'direct')]:
        if arm.startswith('dual_first')and axis is None:continue
        t=training(v,axis,score);w,rec=solve_gate(v,t,margin,method);weights[arm]=w;log[arm]=dict(axis=axis,**rec)
    for new,fields in [('dual_no_gate',['gate_0','gate_1']),('dual_no_direction',['odd_1'])]:
        w=weights['dual_min_l1'].copy();q=parent()
        for key in fields:w[key]=q[key]
        weights[new]=w
    weights['dual_f32']={k:z.astype('f4').astype('f8')for k,z in weights['dual_min_l1'].items()}
    np.savez_compressed(O/'dual_weights.npz',**{n+'__'+k:z for n,w in weights.items()for k,z in w.items()})
    js('dual_choices.json',log)
    js('dual_seal.json',dict(inputs=sha(DATA),origin=sha(WEIGHTS),old=sha(O/'seal.json'),protocol=sha(D/'dual_protocol.json'),
         script=sha(Path(__file__)),weights=sha(O/'dual_weights.npz'),arms=list(weights),primary='dual_min_l1'))
    print('frozen',sha(O/'dual_seal.json'),sol[:3],log['dual_min_l1'])
if __name__=='__main__':train()
