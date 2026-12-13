"""Retrospective repair with exact retention of a T-only action table or execution tape."""
from parent_surgery import *
def seed(name):
    w=np.load(O/'dual_weights.npz',allow_pickle=False)
    return {k.split('__')[1]:w[k]for k in w.files if k.startswith(name+'__')}
def opened(w,x):
    q={n:z.copy()for n,z in w.items()};q['gate_0'].fill(1);q['gate_1'].fill(0)
    t,a,p,b,d=evaluate(x,q)
    hole=np.zeros_like(b)
    for j in range(4):
        m=x.j==j;hole[m]=(q[f'{j}_hole_0']+x.E[m]@q[f'{j}_hole_1']).clip(-8.,0.)
    theta=np.maximum(.90,-hole/np.maximum(1.e-12,(b+abs(d)-hole)/p[:,None]))
    assert np.all((theta<.999)==(t!=0))
    return t,p,b,d,theta
def requirements(x,w,full):
    tab,a,_,_,_=evaluate(x,w)
    if full:
        i,r=np.indices(tab.shape)
        return i.ravel(),r.ravel(),tab.ravel()
    used=abs(a).reshape(-1,4);r=(1-used.cumsum(1)+used).ravel()[x.ix];idx=np.flatnonzero(r>=0)
    return idx,r[idx],a[x.ix[idx]]
def lower(name,full):
    # Necessary conditions only. Preserve all original signed exercises, and permit
    # at least one profitable exercise on each of the three D dates.
    w=seed(name);x=features(read('T'),parent());i,r,a=requirements(x,w,full)
    ok=a!=0;i,r,a=i[ok],r[ok],a[ok]
    t,p,b,d,theta=opened(w,x);A=x.base[i]*(a*p[i])[:,None];h=np.maximum(0,-b[i,r])-a*d[i,r]
    x=features(read('D'),parent());t,p,b,d,theta=opened(w,x);y=payments(x)[x.ix]
    s=np.where((y[:,:,0]-y[:,:,1]-.5>0).all(1),1,np.where((-y[:,:,0]-y[:,:,1]-.5>0).all(1),-1,0))
    R=x.base*(s*p)[:,None];u=-b[:,1]-d[:,1]*s;assert np.max(b[:,1])<0
    rows=[]
    for j in range(60):
        sets=[np.flatnonzero((x.mark//DAY==day)&(s!=0)) for day in x.days]
        for ids in product(*sets):
            slope=np.r_[A[:,j],R[list(ids),j]];rhs=np.r_[h,u[list(ids)]]
            if np.any((slope==0)&(rhs>0)):continue
            plus=slope>0;minus=slope<0
            low=np.max(rhs[plus]/slope[plus],initial=-np.inf);high=np.min(rhs[minus]/slope[minus],initial=np.inf)
            if low>high:continue
            dist=max(low,-high,0)
            if low<=0<=high:step=0
            else:step=(dist+min(1.e-4,(high-low)/2))*(1 if low>0 else -1)
            rows.append(dict(j=j,dist=dist,step=step,ids=list(map(int,ids))))
    return sorted(rows,key=lambda z:z['dist'])
def targets(parts,wbase,full,mode):
    tt=parts.pop('T')
    x=tt.x;old=evaluate(x,wbase)
    data,states,selected=design(parts,mode);idx,r,a=requirements(x,wbase,full)
    needed=tt.t[idx,r]
    if np.any((a!=0)&(a!=needed)):return None
    live=needed!=0
    extra=[tt.signal[idx[live]],np.where(a[live]!=0,1.,-1.),tt.theta[idx[live],r[live]]]
    states['T']=(x,tt.y,old[1])
    return [np.concatenate([v,z])for v,z in zip(data,extra)],states,selected
def solve_one(name,full):
    rows=lower(name,full);print(name,full,len(rows),rows[:1],flush=True)
    if not rows:return None
    w0=seed(name);g=np.r_[w0['gate_0'],w0['gate_1'][:,0]];seen=set();iters=0
    for rec in rows:
        key=(rec['j'],rec['step'])
        if key in seen:continue
        seen.add(key);iters+=1
        if iters>10:break
        w={k:z.copy()for k,z in w0.items()};w['odd_1'][rec['j']]+=rec['step']
        try:parts=pred(w)
        except AssertionError:continue
        for mode in ('gate','return','novel'):
            pack=targets(parts.copy(),w0,full,mode)
            if pack is None:continue
            data,states,selected=pack;sol=project(data,g,margin=.0002)
            if sol is None:continue
            rows0=verify(sol,data,states,w,mode)
            z={k:v.copy()for k,v in w.items()};z['gate_0']=g[:1]+sol['delta'][:1];z['gate_1'][:,0]+=sol['delta'][1:]
            x=states['T'][0];a0,t0,_,_,_=evaluate(x,w0);a1,t1,_,_,_=evaluate(x,z)
            assert np.array_equal(t0,t1)
            if full:assert np.array_equal(a0,a1)
            changes=int((a0!=a1).sum())
            # With this gate fixed, verify all required affine inequalities also at
            # the limiting odd weight, where a strictly profitable exercise becomes a tie.
            weak=[]
            for key,(u,y,target) in states.items():
                t1,a1,p,b,d=evaluate(u,z)
                if key=='T' and full:
                    row,r=np.indices(t1.shape);row=row.ravel();r=r.ravel()
                else:
                    active=abs(a1).reshape(-1,4);r=(1-active.cumsum(1)+active).ravel()[u.ix]
                    row=np.flatnonzero(r>=0);r=r[row]
                h=p[row]>=.9;ii,rr=row[h],r[h];side=t1[ii,rr]
                new_delta=rec['step']-np.sign(rec['step'])*rows[0]['dist']
                vv=d[ii,rr]-new_delta*u.base[ii,rec['j']]*p[ii]
                mark=np.where(side!=0,np.minimum(side*vv,b[ii,rr]+side*vv),-b[ii,rr]-abs(vv))
                assert mark.min()>-1.e-10
                weak.extend([(key,int(ii[k]),int(rr[k]))for k in np.flatnonzero(mark<1.e-10)])
            if name=='dual_min_l1':
                assert len(weak)==1 and weak[0][0]=='D'
                assert max(abs(sol['delta']))<rows[0]['dist']

            print(name,full,rec['dist'],rec['step'],sol['nonzero'],changes,flush=True)
            return dict(lower=rows[0],choice=rec,mode=mode,fit=sol,weak=weak,tables_changed=changes,selected=selected,replay=rows0)
    return dict(lower=rows[0],found=False)
def main():
    sealed();docs={}
    for name in ('dual_min_l1','dual_first_positive'):
        for full in (True,False):docs[name+('_full'if full else '_reached')]=solve_one(name,full)
    js('retention.json',docs)
if __name__=='__main__':main()
