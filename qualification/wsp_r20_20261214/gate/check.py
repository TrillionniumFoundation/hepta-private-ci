"""Independent path construction and disjoint empirical controls for the cover."""
from cover import *
def test(root):
    d,c,versions=setup(root)
    rows=list(csv.DictReader((HERE/'arms.csv').open()))
    summary=json.loads((HERE/'summary.json').read_text())
    cover=json.loads((HERE/'cover.json').read_text())
    envelope=json.loads((HERE/'envelope.json').read_text())
    assert envelope['inside'] and 96*envelope['max_direction']<8 and 96*envelope['max_center']<1
    assert cover['panels']['parent']['units']*96>=K
    assert all(v[-1]==0 and 2*sum(v[1:-1])==v[0]+1 for a in cover['panels'].values() for v in a['excluded'].values())
    assert len(rows)==252 and not summary['total']['Ddel'] and not summary['total']['Hdel']
    # Independent, chronological implementation. Check all readouts, Q tables,
    # weighted means, utility, delete-one and support. No warm starts across dates.
    out=set()
    wins=set()
    checked=0
    maxerr=0.
    for n,z in versions.items():
        p=softmax(z,axis=1)
        ix=d['Y_ix']
        x=d['Y_cost']+.1
        pool=list(menu(p[:79],x[:79],ix[:79],d['beta'],d['alpha'],c.hist,d['V']))
        if n=='source':pool.append(('static',c.hist,0.))
        for label,b,a in pool:
            prob=b+a*p
            for kind in SOLVERS:
                r=next(t for t in rows if (t['image'],t['method'],t['q'])==(n,label,kind))
                v=d['V'].copy() if kind=='frozen' else np.zeros((4,3))
                def value(s,i,t,j):
                    return prob[i]@np.clip(s*d['M']-x[i]+law.G*v[t,j-1],-4,4)
                if kind=='refit':
                    for t in range(3,0,-1):
                        for j in (1,2):
                            v[t-1,j]=sum(max(law.G*v[t,j],value(1,i,t,j),value(-1,i,t,j)) for i in range(79))/79
                maxerr=max(maxerr,abs(float(r['maxV'])-v.max()))
                A=np.zeros(360,dtype='i1')
                for i,k in enumerate(ix):
                    t=k%4
                    j=2-int(np.abs(A[k-t:k]).sum())
                    if j:
                        sc=[law.G*v[t,j],value(1,i,t,j),value(-1,i,t,j)]
                        A[k]=(0,1,-1)[int(np.argmax(sc))]
                h=A[120:].tobytes()
                out.add(h)
                if r['C_H']==r['F_H']=='12':wins.add(h)
                for k,start in [('C',120),('F',240)]:
                    act=A[start:start+120]
                    assert int(r[k+'_call'])==np.sum(act>0) and int(r[k+'_put'])==np.sum(act<0)
                    st=np.zeros((12,3,4))
                    for l in range(3):
                        m,cost=d['Y_pay'][start:start+120,l].T
                        for j,fee in enumerate((0,.1,.25,.5)):
                            cash=np.where(act,act*m-cost-fee,0.).reshape(3,40)
                            missing=~np.isfinite(cash)
                            pay=np.where(missing,-8.,cash)
                            day=np.zeros(3)
                            hour=np.zeros((3,10))
                            for t in reversed(range(40)):
                                day=np.clip(pay[:,t]+law.G*day,-4,4)
                            for t in reversed(range(4)):
                                hour=np.clip(pay[:,t::4]+law.G*hour,-4,4)
                            st[4*l+j]=np.stack([np.nansum(cash,1),day,hour.sum(1),missing.sum(1)],1)
                    for q,name in enumerate(('cash','day','hour')):
                        maxerr=max(maxerr,abs(st[5,:,q].sum()-float(r[k+'_'+name])))
                    sums=st.sum(1)
                    for k2,id in [('D',1),('H',2)]:
                        good=lambda v:(v[...,0]>1e-10)&(v[...,id]>1e-10)&(v[...,3]==0)
                        accepted=good(sums)
                        delete=np.stack([good(st[:,[j for j in range(3) if j!=i]].sum(1)) for i in range(3)]).all(0)
                        assert int(r[k+'_'+k2])==accepted.sum()
                        assert int(r[k+'_'+k2+'del'])==(accepted&delete).sum()
                checked+=1
    assert checked==len(rows) and maxerr<1e-10 and len(wins)==1 and len(out)==summary['paths']
    # Synthetic all-gain and all-loss targets. Exact C++ path and cash logic must
    # not issue a negative result if an explicit feasible parameter exists.
    with tempfile.TemporaryDirectory() as folder:
        lib=make_lib(folder)
        for m in (0,1,2):
            X=np.zeros((240,13),'i8')
            X[:,0]=1
            X[:,1]=np.tile([2*K,-2*K],120)
            X[:,2]=K//2
            X[:,3]=X[:,5]=K//4
            X[:,7::2]=np.tile([2*DEN,-2*DEN],120)[:,None]
            fit=X[:79,1:4].copy()
            data=solve_box(lib,X,fit,m,0)
            assert data[-1]==1
            X[:,7::2]=0
            assert solve_box(lib,X,fit,m,0)[-1]==0
    return dict(checked=checked,paths=len(out),hourly_pass_paths=len(wins),maxerr=maxerr,
                synthetic_cases=6,nodes=sum(v[0] for r in cover['panels'].values() for v in r['excluded'].values()))
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(test(Path(sys.argv[1])),indent=1,allow_nan=False))
