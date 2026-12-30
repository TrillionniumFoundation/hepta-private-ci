"""Independent replay of every frozen finite strategy on B/C/F and game certificates."""
from new_capacity import exposure
from reference import *
from score import sealed
from argparse import ArgumentParser
def book(x):
    omit=[q for n in (0,1,2)for q in combinations(x.days,n)]
    drop=np.array([~np.isin(x.h,t)for t in omit])
    keep=drop/drop.sum(1)[:,None]
    return keep,[[x.key,list(map(int,q)),l,z]for q in omit for l in LAGS for z in ('cash','ndu')]
def archive(x,y,f):
    A=np.array([t for t in product([0,1,-1],repeat=4)if np.count_nonzero(t)<=2],dtype='i1')
    index=np.array([1,3,9,27]);val=lambda p:np.where(p<0,2,p)@index
    code=np.full(81,-1);code[val(A)]=np.arange(33)
    ids=code[val(f.reshape(len(f),x.hr,4))]
    assert (ids>=0).all()
    stub=B(h=np.arange(x.hr),days=np.arange(x.hr),hr=x.hr)
    graph=np.stack([literal(stub,y,np.tile(A,(1,x.hr)),fee)for fee in FEES])
    return ids,graph
def test(x,y,f,c):
    ids,v=archive(x,y,f);variants={'all':np.ones(x.hr,bool)}
    if x.key=='F':
        variants.update(later_UTC=x.h>20776,from_december=x.h>=20788,before_december=x.h<20788,fresh=x.fresh)
    results={};counts={}
    for n,m in variants.items():
        tag=x.key+'__'+n+'__'
        dates=np.unique(x.h[m]);D=(x.h[:,None]==dates)&m[:,None]
        passed=np.zeros(len(ids),int);complete=np.ones(len(ids),bool)
        for j in range(0,len(ids),768):
            rows=slice(j,j+768)
            for q in range(4):
                z=v[q,ids[rows],np.arange(x.hr)]
                # All surviving denominators are positive. To test strict positivity only,
                # subtract the largest two positive UTC contributions in each metric.
                total=(D.T.astype(float)@z.reshape(len(z),x.hr,12)).reshape(len(z),len(dates),3,4)
                h=total[:,:,:,3].sum(1)>0
                dels=np.sort(np.maximum(total[:,:,:,:2],0),axis=1)[:,-2:].sum(1)
                floor=total[:,:,:,:2].sum(1)-dels
                ok=(floor>1.e-9).all(2)&~h
                passed[rows]+=ok.sum(1);complete[rows]&=~h.any(1)
        assert np.array_equal(passed,c[tag+'passes']) and np.array_equal(complete,c[tag+'complete'])
        counts[n]=dict(programs=len(ids),gestures=int(len(ids)*4*m.sum()),passed=int((passed==12).sum()))
    if x.key=='F':
        valid=c['F__all__complete']&c['F__all__active'];ix=np.flatnonzero(valid)
        old=np.load(O/'capacity.npz',allow_pickle=False)
        masks={'F_all':valid,'F_T_complete':valid&old['complete'][0]&old['active'][0],
               'F_T_pass':valid&(old['passed'][0]==12)}
        K,spec=book(x)
        for tag,r in get('new_games.json').items():
            use=np.flatnonzero(masks[tag]);pp=np.asarray(r['p']);dual=np.zeros(len(spec));dual[r['columns']]=r['d']
            assert np.isin(r['ids'],use).all() and np.all(pp>0)and np.all(dual>=0)
            assert abs(pp.sum()-1.)<1.e-10 and abs(dual.sum()-1.)<1.e-10
            assert [spec[j]for j in r['columns']]==r['stress']
            root=v[-1,:,:,:,:2].reshape(33,x.hr,6)
            avg=np.einsum('p,pha->ha',pp,root[ids[r['ids']],np.arange(x.hr)])
            lower=(K@avg).min()
            weight=K.T@dual.reshape(-1,6)
            bank=np.einsum('ha,pha->ph',weight,root)
            upper=bank[ids[use],np.arange(x.hr)].sum(1).max()
            assert abs(upper-r['hi'])<1.e-9 and abs(lower-r['lo'])<1.e-9
            results[tag]=dict(lower=lower,upper=upper)
    return counts,results
def main(device):
    q=sealed();x,y,f=exposure(device);c=np.load(O/'new_capacity.npz',allow_pickle=False)
    out={}
    for k in 'BCF':
        out[k]=test(x[k],y[k],f[k],c);print(k,out[k],flush=True)
    js('new_capacity_verified.json',out)
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('device',type=Path);main(parser.parse_args().device)
