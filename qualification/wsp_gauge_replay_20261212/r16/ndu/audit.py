"""Independent readback, recalculation, strict combinatorial and feasibility checks."""
from reference import *
from score import sealed
def verify_cover(f):
    rec=get('conflict.json')
    x=read('D');ids=np.flatnonzero(np.any(f['D'][:,x.time//DAY==20798]!=0,1))
    fields=[];parts=[]
    for k in TEST:
        x=read(k);p=payments(x)
        for i in range(len(p)):
            if np.isfinite(p[i]).all()or not np.any(f[k][:,i]):continue
            fields.append([k,i,int(x.time[i])]);parts.append(f[k][:,i]!=0)
    B=np.stack(parts,1);q=B[rec['disjoint']];A=B[ids]
    assert len(ids)==rec['active'] and not A[:,rec['cover']].sum(1).min()==0
    assert rec['obligations']==[fields[i]for i in rec['cover']]
    # Every cover has >=13 columns since witness sets are disjoint. A size-13 cover
    # would choose exactly one column per witness. Exhaust all such products.
    assert len(q)==13 and len(rec['cover'])==14 and q.sum(0).max()==1
    choices=[np.flatnonzero(row) for row in q]
    bits=[int.from_bytes(np.packbits(A[:,j]).tobytes(),'big')for j in range(B.shape[1])]
    allbits=int.from_bytes(np.packbits(np.ones(len(ids),'u1')).tobytes(),'big')
    def enumerate_covers(j,left):
        if j==len(choices):return int(left==0)
        return sum(enumerate_covers(j+1,left&~bits[v])for v in choices[j])
    assert enumerate_covers(0,allbits)==0
    assert not B[ids].sum(1).min()==0
    ok=~B.any(1);assert ok.sum()==8854 and not np.any(ok[ids])
    return dict(disjoint_rows=len(q),thirteen_checked=int(np.prod(list(map(len,choices)))),minimum_cover=len(rec['cover']),
                eligible=int(ok.sum()),D_wait_slots=int(ok.sum()*12))
def verify_family(x,f):
    L=library(parent());gates=x.E@L.gate[:,1:].T+L.gate[:,0];deltas=x.H@L.direction.T
    for start in range(0,L.n,256):
        spec=L.spec[start:start+256]
        g,d,sign,t,b=spec.T
        prob=np.maximum(.001,np.minimum(.999,gates[:,g].T))
        signed=deltas[:,d].T*sign[:,None]
        price=L.tau[t,None,None]+x.cost[None,:,None]+L.b[b[:,None],x.j]
        eligible=(prob>=.9)[:,:,None]&(abs(signed)[:,:,None]>price+4*((1-prob)/prob)[:,:,None])
        tie=np.where(signed>=0,1,-1)
        act=walk(x,np.where(eligible,tie[:,:,None],0))
        assert np.array_equal(act,f[start:start+len(spec)]),x.key
def check_daily(x,y,a,f,daily,cells,dist,arms):
    n=len(arms);ids=np.unique(np.concatenate([r['ids']for r in dist.values()]))
    P=np.zeros((n+len(dist),n+len(ids)));P[:n,:n]=np.eye(n)
    for i,r in enumerate(dist.values()):P[i+n,n+np.searchsorted(ids,r['ids'])]=r['p']
    assert np.allclose(P.sum(1),1.) and P.min()>=0.
    rows=arms+['mix_'+k for k in dist]
    A=np.vstack([a,f[ids]]);worst=0.
    for fee in FEES:
        V=literal(x,y,A,fee);v=np.einsum('ij,jdlm->idlm',P,V)
        for l,lag in enumerate(LAGS):
            actual=np.array([[daily[x.key,n,lag,fee,int(d)]for d in x.days]for n in rows])
            worst=max(worst,np.max(abs(actual-v[:,:,l])))
            lo=np.full((len(rows),2),np.inf)
            for drop in range(3):
                for omit in combinations(x.days,drop):
                    a0=v[:,~np.isin(x.days,omit),l,:2].sum(1)
                    lo=np.minimum(lo,a0/np.sum(~np.isin(x.h,omit)))
            q=np.array([cells[x.key,n,lag,fee]for n in rows])
            worst=max(worst,np.max(abs(q[:,:2]-lo)))
            ok=(lo>1.e-12).all(1)&(v[:,:,l,3].sum(1)==0)
            assert np.array_equal(q[:,2],ok)
    assert worst<1e-9
    return worst
def audit_tables(out=''):
    def rows(name):
        with (O/(out+name+'.csv')).open()as f:return list(csv.DictReader(f))
    daily={(r['panel'],r['arm'],int(r['lag']),float(r['fee']),int(r['utc_day'])):[float(r[q])for q in ('known_cash','lower','upper','holes')]for r in rows('daily')}
    cells={(r['panel'],r['arm'],int(r['lag']),float(r['fee'])):[float(r[q])for q in ('floor_cash','floor_ndu','passed')]for r in rows('stress')}
    return daily,cells
def main():
    s=sealed();w=restored();dist=get('mixtures.json')
    family=np.load(O/'family.npz',allow_pickle=False);acts=np.load(O/'frozen.npz',allow_pickle=False)
    rec=verify_cover(family);daily,cells=audit_tables();errors=[];rows=0;family_size=0
    for k in ALL:
        x=read(k)
        # Alternative decoding with the nearest 0.09-bp spread unit on this archive only.
        mid=np.rint(20000*np.rint(x.cost/.09)/x.cost).astype(int)
        assert np.array_equal(mid,mids(x)[0])
        x=encode(x,parent(),mid);t=tables(x,w);a=walk(x,t)
        assert np.array_equal(t,acts[k+'_table'])and np.array_equal(a,acts[k+'_acts'])
        rows+=a.size;f=family[k];verify_family(x,f);family_size+=f.size
        errors.append(check_daily(x,payments(x),a,f,daily,cells,dist,s['arms']))
        print(k,rows,family_size,max(errors),flush=True)
    js('verified.json',dict(**rec,daily=len(daily),cells=len(cells),max_error=max(errors),deterministic_action_slots=rows,
                            family_action_slots=family_size,seal=sha(O/'seal.json')))
if __name__=='__main__':main()
