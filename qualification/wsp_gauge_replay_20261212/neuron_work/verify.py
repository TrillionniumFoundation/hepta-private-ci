"""Second pass. Only consumes fixed predictions. No import from experiment.py."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import hashlib,csv,json,itertools
import numpy as np
D=Path(os.environ.get('OUTPUT',str(Path(__file__).resolve().parent/'results')))
ROOT=Path(os.environ.get('DATA_ROOT','/mnt/data'))
meta=json.loads((D/'freeze.json').read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
for name,value in meta['inputs'].items():assert sha(ROOT/name)==value
for name,value in [('archive.npz','predictions_sha'),('patch.npz','patch_sha')]:assert sha(D/name)==meta[value]
M=np.load(ROOT/'R13/control/sample.npz')
db=np.load(ROOT/'WSP12/quality/panel.npz')
P=np.load(D/'archive.npz')
A=np.load(D/'tapes.npz')
V=np.load(D/'patch.npz')
W=np.load(ROOT/'R14/interaction/weights.npz')
DAY=86400000;primary='ridge_day_slot'
def write(name,rows):
    with (D/(name+'.csv')).open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def panel(k):
    base=('A' if k in 'ND' else k)+'_'
    ts=M[base+'t'];m=ts//DAY
    u=m<20788 if k=='N' else m>=20788 if k=='D' else np.ones(len(m),bool)
    sel=u[M[base+'ix']];ix=M[base+'ix'][sel]-np.flatnonzero(u)[0]
    avail=(ts[u][ix]//DAY)
    data={n:M[base+n][sel] for n in ('z','code','age','post','cost')}
    return ts[u],ix,avail,data,M[base+'pay'][u]
def inputs(k):
    ts,ix,days,c,y=panel(k)
    z=c['z']-c['z'].mean(1)[:,None]
    even=np.c_[.5*(z[:,:3]+z[:,-1:3:-1]),c['code']>>1,c['post'][:,0],np.log(c['post'][:,2].clip(1e-12)),c['cost'],np.log1p(c['age'])]
    cyc=ts[ix]%DAY*2*np.pi/DAY
    x=np.c_[even,np.cos(cyc),np.sin(cyc),np.cos(2*cyc),np.sin(2*cyc),np.cos(np.pi*(ix%4)/2),np.sin(np.pi*(ix%4)/2)]
    x=np.clip((x-W['edit_mu'])/W['edit_s'],-4,4)
    o=np.c_[.5*(z[:,-1:3:-1]-z[:,:3]),(c['code']&1)*2.-1.]
    o=np.clip(o/W['edit_r'],-4,4)
    def lift(v):return np.stack([v[:,i]*v[:,j]/np.sqrt(18)for i in range(v.shape[1])for j in range(i,v.shape[1])],1)
    e=np.c_[x,lift(x),lift(o)]
    o=np.c_[o,np.stack([o[:,i]*x[:,j]/np.sqrt(18) for i in range(4)for j in range(14)],1)]
    def head(name):return e@W['edit_'+name+'_1']+W['edit_'+name+'_0']
    gate=head('gate').clip(.001,.999)
    common=np.zeros((len(ix),2))
    for j in range(4):
        b=gate*(head('even')-c['cost'][:,None]-.1+head(str(j)+'_mean'))+(1-gate)*head(str(j)+'_hole').clip(-8,0)
        common[ix%4==j]=b[ix%4==j]
    return ix,days,o*gate,common,gate[:,0],y
def score(ix,feat,b,p,y,v):
    q=feat@v.T
    z=q[:,0,None]+q[np.arange(len(ix))[:,None],1+2*(ix%4)[:,None]+[0,1]]
    a=np.zeros((len(y),2),int)
    a[ix]=np.where((p[:,None]>=.9)&(b+abs(z)>0),np.where(z>=0,1,-1),0)
    out=[]
    for i in range(0,len(y),4):
        rights=2
        for j in range(i,i+4):
            side=a[j,rights-1] if rights else 0
            rights-=abs(side);out.append(side)
    return z,a,np.asarray(out)
def kkt():
    # Assemble per-decision rows separately and solve the saddle system.
    ix,days,feat,b,p,y=inputs('T')
    parent=np.vstack((W['edit_odd_1'].T,*(W['edit_'+str(j)+'_diff_1'].T for j in range(4))))
    assert np.array_equal(parent,V['parent'])
    _,a,_=score(ix,feat,b,p,y,parent)
    def cash(i,s,tail):
        if s==0:return 15*tail/16
        if not np.isfinite(y[i]).all():return -4.
        g,spread=y[i,1]
        return max(-4.,min(4.,s*g-spread-.1+15*tail/16))
    def backup(i,r):
        if i%4==0 or r==0:return 0.
        return cash(i,a[i,r-1],backup(i+1,r-abs(a[i,r-1])))
    rows=[];targets=[];eq={}
    for i,j in enumerate(ix):
        for r in [1,2]:
            x=np.zeros((9,60));x[0]=x[2*(j%4)+r]=feat[i]
            eq.setdefault((days[i],j%4,r),[]).append(x.ravel())
            if np.isfinite(y[j]).all():
                rows.append(x.ravel());u=backup(j+1,r-1)
                targets.append((cash(j,1,u)-cash(j,-1,u))/2)
    X=np.stack(rows);C=np.stack([np.mean(v,0)for v in eq.values()]);n=len(rows)
    H=X.T@X/n+.5*np.eye(540)
    system=np.block([[H,C.T],[C,np.zeros((len(C),len(C))) ]])
    rhs=np.r_[X.T@targets/n+.5*parent.ravel(),np.zeros(len(C))]
    ans=np.linalg.solve(system,rhs)
    err=np.max(abs(ans[:540]-V['candidate'].ravel()))
    assert err<1e-9
    return dict(saddle_system=len(ans),max_abs_weight_error=err,max_equation_error=np.max(abs(system@ans-rhs)))
def value_check(k):
    ix,d,feat,b,p,y=inputs(k);worst=0.
    for name,key in [('parent','parent'),(primary,'candidate')]:
        z,_,a=score(ix,feat,b,p,y,V[key])
        assert np.array_equal(a,A[k+'_'+name])
        worst=max(worst,np.max(abs(z-P[k+'_'+name])))
    assert worst<1e-11
    days=panel(k)[0][::4]//DAY
    rows=[s for s in csv.DictReader((D/'stress.csv').open())if s['panel']==k]
    assert len(rows)==12*103
    dates=sorted(set(days));omit=np.stack([~np.isin(days,u)for u in itertools.combinations(dates,2)],0)
    # Checking exactly two dates suffices since every one-/zero-day deletion mean is a convex combination.
    key=lambda a:k+'_'+a
    act={row['arm']:A[key(row['arm'])]for row in rows}
    err=0.
    for row in rows:
        l=[1,250,1000].index(int(row['delay']));fee=float(row['fee'])
        z=act[row['arm']]
        R=np.zeros(len(z));trades=z!=0
        R[trades]=y[trades,l,0]*z[trades]-y[trades,l,1]-fee
        assert np.count_nonzero(np.isnan(R))==int(row['holes'])
        cash=np.nansum(R.reshape(-1,4),axis=1)
        low=np.zeros(len(cash));high=low.copy()
        for j in [3,2,1,0]:
            low=np.fmax(-4.,np.minimum(4.,R[j::4]+low*15/16))
            high=np.fmin(4.,np.maximum(-4.,R[j::4]+high*15/16))
        for n,v in [('known_cash',cash.sum()),('lower',low.mean()),('upper',high.mean()),
                    ('known_cash_floor',np.min((omit@cash)/omit.sum(1))),('utility_floor',np.min((omit@low)/omit.sum(1)))]:
            err=max(err,abs(v-float(row[n])))
    assert err<1e-10
    return dict(panel=k,distinct=len(np.unique(np.stack(list(act.values())),axis=0)),stress_rows=len(rows),
                prediction_error=worst,stress_error=err)
def centered(x,g):
    w=x.copy()
    for d in np.unique(g):w[g==d]-=w[g==d].mean()
    return w
def rate(a,b):
    n=len(a);v=a@a/n;c=a@b/n
    return dict(n=n,variance=v,cov=c,delta=v-2*c,
                max_gain_scale=2*c/v if c>0 and v>0 else 0.,
                oracle_nonnegative_gain=c*c/v if c>0 and v>0 else 0.)
def condition(k):
    # Post-hoc diagnostic conditional scoring with unknowns excluded, no revision to predictions.
    ts,ix,day,s,pay=panel(k);sel=db[k+'_t'][db[k+'_id']]//DAY>=20788
    assert np.array_equal(db[k+'_t'][db[k+'_id']][sel],ts[ix])
    path=db[k+'_path'][sel];ok=db[k+'_lab'][sel]>=0
    known=ok&(path[:,0]!=0)
    known_f=path[known,0];assert np.all(abs(known_f)==1)
    rows=[];bets={}
    for label in ('full','gd','no_PRICE','no_first','no_reset','no_belief','clock_spread','mlp0','mlp1','mlp2'):
        p=P['path_'+k+'_'+label]
        # Reset among known windows and first sign among known windows that actually hit.
        for typ in ('side_hit','reset_known','dual_known','reset_hit'):
            use=known if typ in ('side_hit','reset_hit') else ok
            den=p[use,1:13].sum(1) if typ in ('side_hit','reset_hit') else p[use,:13].sum(1)
            if typ=='side_hit':y=known_f;prob=p[use,7:13].sum(1)/den
            elif typ in ('reset_known','reset_hit'):y=2*path[use,6]-1;prob=p[use][:,[2,3,5,6,8,9,11,12]].sum(1)/den
            else:y=2*path[use,2]*path[use,3]-1;prob=p[use][:,[3,6,9,12]].sum(1)/den
            assert (prob>0).all() and (prob<1).all()
            d=day[use];score=2*prob-1
            for group,idx in [('day',d),('day_slot',d*4+(ix%4)[use])]:
                a=centered(score,idx);b=centered(y.astype(float),idx)
                ss=rate(a,b)
                gains=[np.mean((a[d!=t]**2-2*a[d!=t]*b[d!=t])) for t in set(d)]
                rows.append(dict(panel=k,arm=label,target=typ,stratum=group,**ss,
                    pos=int(np.sum(y>0)),drop_min=min(gains),drop_max=max(gains)))
                if label=='full' and group=='day':
                    bets[typ]=dict(score=a,target=b,date=d)
    return rows,bets
def scaling(k,b):
    # Enumerate day signs as descriptive sensitivity, not a valid iid p-value.
    out=[]
    for t,v in b.items():
        a,y,d=v['score'],v['target'],v['date']
        daily=np.array([a[d==m]@y[d==m]for m in np.unique(d)])/len(a)
        signed=np.array(list(itertools.product([-1,1],repeat=len(daily))))@daily
        out.append(dict(panel=k,target=t,permutations=len(signed),covariance=daily.sum(),
                        at_least_observed=(signed>=daily.sum()-1e-14).sum(),positive=(signed>0.).sum()))
    return out
def check_q32():
    # Exhaustive analog in integer Q4 over all future words and a 32-unit immediate span.
    def clamp(q):return max(-64,min(64,q))
    n=0
    for y in range(-64,65):
        v=round(15*y/16)
        for r in range(-256,257):
            c=clamp(r);b=clamp(r-c)
            assert clamp(v+r)==clamp(b+clamp(v+c));n+=1
    return n
def main():
    summary=kkt();data=[];cond=[];flip=[]
    for k in 'NDYWXZ':
        data.append(value_check(k))
        if k in 'YWXZ':
            rows,b=condition(k);cond+=rows;flip+=scaling(k,b)
    write('conditional',cond);write('day_flip',flip)
    summary.update(panels=data,integer_small_model_tests=check_q32(),program=sha(__file__))
    (D/'independent.json').write_text(json.dumps(summary,indent=2,default=lambda x:x.item())+'\n')
if __name__=='__main__':main()
