"""Sharpen the hindsight scalar limits and verify the shared-gate witnesses."""
from parent_surgery import *
from reference import encode,forward,walk,literal
from fractions import Fraction as F
def exact_lower():
    # Rational arithmetic on archived binary64 directional/even readouts at p=.999.
    x=features(read('D'),parent());y=payments(x);W=parent();W['gate_0'].fill(1.);W['gate_1'].fill(0.)
    _,_,p,b,d=evaluate(x,W);assert b.max()<0 and np.all(p==.999)
    winners=[]
    for i,v in enumerate(PAT):
        u=[]
        for l in range(3):
            cash=u0=F(0)
            for t in range(3,-1,-1):
                c=int(v[t]);r=F(0)if not c else c*F(y[t,l,0])-F(y[t,l,1])-F(1,2)
                cash+=r;u0=max(F(-4),min(F(4),r+F(15,16)*u0))
            u.extend([cash,u0])
        if min(u)>0:winners.append(i)
    assert len(winners)==12
    branches=[]
    for i,j in product(winners,range(60)):
        # Open intervals. No tie can execute because b<0.
        left,right=F(-1),F(1);r=1
        for slot,c in enumerate(PAT[i]):
            if c==0:continue
            bound=-F(b[slot,r])-int(c)*F(d[slot,r])
            slope=int(c)*F(p[slot])*F(x.base[slot,j])
            if slope>0:left=max(left,bound/slope)
            elif slope<0:right=min(right,bound/slope)
            elif bound>=0:right=F(-2)
            r-=1
        if right>left:branches.append((max(left,-right,F(0)),i,j,left,right))
    branches.sort()
    assert [(a[1],a[2])for a in branches[:3]]==[(9,0),(29,3),(3,3)]
    _,_,_,left,right=branches[0]
    lower22=branches[1][0];lower21=branches[2][0]
    active=x.mark//DAY==x.days[-1]
    # The first branch (j=0) cannot execute on the last date, even with an arbitrary gate.
    # Convexity of |d + p*O*delta| places the maximum at one of the endpoints.
    max_last=max(F(b[i,r])+abs(F(d[i,r])+F(p[i])*F(x.base[i,0])*v)
                 for i in np.flatnonzero(active)for r in (0,1)for v in (-lower21,right))
    assert max_last<0 and abs(PAT[branches[1][1]]).sum()==2
    return dict(max_last=float(max_last),winning=len(winners),axis_paths=60*len(winners),limits=[
        dict(delta=float(delta),exact=str(delta),path=PAT[i].tolist(),coord=j)for delta,i,j,_,_ in branches[:3]])
def build22(delta):
    w=parent();w['odd_1'][3]+=delta
    parts=pred(w,extra_D=True)
    # On D the first date requires two trades. Enumerate complete hour vectors with the
    # modified directional row, retaining the smallest number with all six positive totals.
    x,y=parts['D'].x,parts['D'].y
    full={k:v.copy()for k,v in w.items()};full['gate_0'].fill(1.);full['gate_1'].fill(0.)
    valid,U=unlocked(x,y);support=masks(x,valid,full)['gate_q_sign']
    target=np.zeros(len(x.time),'i1')
    for day in x.days:
        hrs=np.flatnonzero(x.h==day)
        a=np.array(list(product(*[np.flatnonzero(support[j])for j in hrs])))
        pay=U[hrs,a].sum(1).min(1);use=abs(PAT[a]).sum((1,2))
        idx=np.where((pay>0)&(use==use[pay>0].min()),pay,-np.inf).argmax()
        target.reshape(-1,4)[hrs]=PAT[a[idx]]
    assert abs(target).sum()==4
    # Isolate D from the three-singleton construction for other panels.
    v=parts.pop('D');A,S,sel=design(parts,'return')
    used=abs(target).reshape(-1,4);rr=(1-used.cumsum(1)+used).ravel()[x.ix];row=np.arange(x.n)
    live=rr>=0;eligible=(v.t[row,rr]!=0)&live;hit=target[x.ix]!=0
    assert eligible[hit].all() and np.array_equal(v.t[row,rr][hit],target[x.ix][hit])
    add=[v.signal[eligible],np.where(hit[eligible],1.,-1.),v.theta[row,rr][eligible]]
    data=[np.concatenate([a,b])for a,b in zip(A,add)]
    S['D']=(x,y,target)
    sel.extend(dict(panel='D',row=int(i),day=int(x.mark[i]//DAY),side=int(target[x.ix[i]]))for i in np.flatnonzero(hit))
    g=np.r_[w['gate_0'],w['gate_1'][:,0]]
    sol=project(data,g);assert sol is not None
    sparse=sparsify(data,g,sol);rows=[]
    for name,q in [('full',sol),('sparse',sparse)]:rows+=verify(q,data,S,w,name)
    save('frontier22.csv',rows)
    return dict(applied=delta,selected=sel,full=sol,sparse=sparse)
def recover(doc):
    w=parent();orig=np.r_[w['gate_0'],w['gate_1'][:,0]]
    w['odd_1'][3]+=doc['applied']
    z=orig+np.array(doc['solution']['delta'])
    w['gate_0']=z[:1];w['gate_1']=z[1:,None]
    return w
def check(doc,limit):
    w=recover(doc);original=parent()
    changed=sum(np.sum(w[k]!=v) for k,v in original.items())
    # At both endpoints of delta the chosen directional inequalities are affine.
    # Protect p>=.90 by an unchanged gate. The only equality is the binding Q on D.
    weak=[];floor=[];summ=[];trades=0
    for k in ALL:
        x=read(k);x=encode(x,original,mids(x)[0]);y=payments(x)
        target=np.zeros(len(x.time),'i1')
        for q in doc['selected']:
            if q['panel']==k:target[x.ix[q['row']]]=q['side']
        trades+=abs(target).sum()
        assert set(target)=={-1,0,1}
        for dtype in ('f8','f4'):
            z={k:v.astype(dtype).astype(float)for k,v in w.items()};a=walk(x,forward(x,z)[0][None])[0]
            assert np.array_equal(target,a)and np.isfinite(y[a!=0]).all()
        m=literal(x,y,target[None],.5)[0]
        for size in range(3):
            for omitted in combinations(x.days,size):
                v=m[~np.isin(x.days,omitted)].sum(0)[:,:2];assert v.min()>0
                floor.append(v.min()/(~np.isin(x.h,omitted)).sum())
        used=abs(target.reshape(-1,4));rr=(1-used.cumsum(1)+used).ravel()[x.ix]
        _,_,p,b,d=evaluate(x,w)
        for i in range(x.n):
            r=rr[i];side=int(target[x.ix[i]])
            if r<0 or p[i]<.9:
                assert not side;continue
            for delta in (limit,doc['applied']):
                signed=d[i,r]+(delta-doc['applied'])*p[i]*x.base[i,3]
                if side:
                    assert side*signed>0
                    margin=b[i,r]+side*signed
                else:margin=-b[i,r]-abs(signed)
                if margin<1.e-10:weak.append((k,int(i),int(r),delta,float(margin)))
                assert margin>-1.e-12
        summ.append(dict(panel=k,active_days=len(np.unique(x.time[target!=0]//DAY)),calls=int((target==1).sum()),puts=int((target==-1).sum())))
    assert len(weak)==1 and weak[0][0]=='D'and weak[0][3]==limit
    return dict(words=int(changed),binding=weak,minimum=min(floor),schedule=summ,trades=int(trades))
def main():
    s=sealed();lower=exact_lower();near=lower['limits'][1]['delta'];tight=lower['limits'][2]['delta']
    print('bounds',lower,flush=True)
    extra=build22(near+.0001)
    js('frontier22.json',extra)
    old=get('parent_surgery.json');checks={}
    for name,plan in old['models'].items():
        checks['21_'+name]=check(dict(applied=old['applied'],**plan),tight)
    for tag in ('full','sparse'):
        checks['22_'+tag]=check(dict(applied=extra['applied'],selected=extra['selected'],solution=extra[tag]),near)
    js('frontier_verified.json',dict(lower=lower,checks=checks))
    print({n:(q['words'],q['trades'],q['minimum'])for n,q in checks.items()})
if __name__=='__main__':main()
