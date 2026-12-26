"""Independent action-level attribution of all 90 previous T-trained arms, including eight mixtures."""
from core import *
from slots import reward
from paired import bootstrap,blockflip,SEED
REF=Path(os.environ.get('ATTR_NDU',D.parent/'ndu'/'results'))
HASHES={'new_seal.json':'76513b4e4f62600c3c54624baa79ab7f673940d2f41f0ede083d0e23b76dc479',
        'dual_seal.json':'799484d0da85df6861b0b58a0b360e5ac0805bb5462cea55416b1b25492bbbab',
        'mixtures.json':'8fe003848c7a693cfea5ea20d8777b63a582a049492f65eb58707fee46e72848',
        'new_90_arms.csv':'6371fe7be602e5d9220929f17c76767522112850cf3b4edf766e84383326eea6'}
def load90(f):
    for n,h in HASHES.items():assert sha(REF/n)==h
    q,r,m=[json.loads((REF/n).read_text())for n in ('new_seal.json','dual_seal.json','mixtures.json')]
    assert q['dual_fit']==HASHES['dual_seal.json']
    for n,h in dict(q['predictions'],**{'new_dual_frozen.npz':q['dual']}).items():assert sha(REF/n)==h
    names=q['arms']+r['arms']+['mix_'+n for n in m]
    assert len(names)==len(set(names))==90
    blocks=[]
    for n in ('new_frozen.npz','new_dual_frozen.npz'):
        with np.load(REF/n,allow_pickle=False)as src:
            blocks.append(src['F_acts'])
    ids=np.unique([i for v in m.values()for i in v['ids']])
    with np.load(REF/'new_family.npz',allow_pickle=False)as src:
        actions=np.vstack([*blocks,src['F'][ids]]).reshape(-1,f.hr,4)
    assert abs(actions).sum(2).max()<=2 and not actions.reshape(len(actions),-1)[:,~f.valid].any()
    weights=np.zeros((90,len(actions)));weights[:82,:82]=np.eye(82)
    for i,v in enumerate(m.values()):weights[82+i,82+np.searchsorted(ids,v['ids'])]=v['p']
    assert (weights>=0).all()and abs(weights.sum(1)-1).max()<1e-12
    return names,actions,weights
def values(f,a):
    # An oracle can suppress missing orders but cannot redeploy the freed right.
    ok=f.paid.reshape(f.hr,4)
    kept=np.where(ok,a,0);z,c=reward(f,a);p,b=reward(f,kept)
    # Switching a retained Call to Put or vice versa requires perfect future direction.
    best=np.full(p.shape[:2],-np.inf)
    for seq in ordered(0):
        compatible=(abs(kept)==np.abs(seq)).all(2)
        u,_=reward(f,np.broadcast_to(seq,(1,f.hr,4)))
        best=np.maximum(best,np.where(compatible,u.min(2),-np.inf))
    assert (best>=p.min(2)-1e-12).all()
    return dict(trades=abs(a).sum(2),holes=(abs(a)*~ok).sum(2),known_cash=c[:,:,1],nominal=z[:,:,1],
                actual=z.min(2),filtered=p.min(2),cash_filtered=b.min(2),sign_oracle=best,
                gate_delta=p.min(2)-z.min(2),sign_delta=best-p.min(2))
def main():
    _,f=inputs();names,a,w=load90(f)
    v={k:w@y for k,y in values(f,a).items()}
    with (REF/'new_90_arms.csv').open()as fh:prior={r['arm']:r for r in csv.DictReader(fh)if r['stratum']=='all' and r['panel']=='F'}
    assert set(names)==set(prior)
    error=0
    for i,n in enumerate(names):
        for x,y in [('trades','trades'),('holes','holes_union'),('known_cash','known_cash'),('nominal','nom_ndu_lower')]:
            error=max(error,abs(v[x][i].sum()-float(prior[n][y])))
    assert error<1e-10
    after=f.hours;dates=np.unique(f.h[after]);N=len(dates)
    W=(f.h[:,None]==dates).astype(float);counts=W.sum(0)
    assert counts.min()>0 and N==16
    rows=[];daily=[];pairs=[];allpairs=[]
    for i,n in enumerate(names):
        for g,m in [('strict',after),('nov',after&(f.h<DEC)),('dec',after&(f.h>=DEC)),
                    ('active_hour',after&f.allobs&f.valid.reshape(-1,4).any(1)),('four',after&f.four)]:
            rows.append(dict(arm=n,stage=g,hours=m.sum(),**{k:y[i,m].sum()for k,y in v.items()}))
        for k in ('actual','nominal','filtered','sign_oracle'):
            t=W.T@v[k][i];pairs.append(dict(arm=n,measure=k,hours=after.sum(),
                         hour_mean=t.sum()/after.sum(),active_dates=np.count_nonzero(t)))
            allpairs.append(t)
        for day in dates:
            daily.append(dict(arm=n,day=day,hours=(f.h==day).sum(),**{k:y[i,f.h==day].sum()for k,y in v.items()}))
    A=np.column_stack(allpairs);assert A.shape==(16,360)
    for k in (2,3):
        B=bootstrap(N,k,SEED+100+k).astype(float)
        lo,hi=np.quantile(B@A/(B@counts[:,None]),[.025,.975],axis=0)
        p,m=blockflip(A,k)
        for j,row in enumerate(pairs):
            row.update({f'block{k}_lo':lo[j],f'block{k}_hi':hi[j],f'flip{k}':p[j],f'max_flip{k}':m[j]})
    save('control90',rows);save('control90_pairs',pairs);save('control90_days',daily)
    js('control90_audit',dict(arms=len(names),pairs=len(pairs),prior_max_error=error,hashes=HASHES))
if __name__=='__main__':main()
