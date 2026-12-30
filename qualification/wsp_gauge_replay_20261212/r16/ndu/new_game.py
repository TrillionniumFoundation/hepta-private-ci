"""Hindsight upper game over shared full, earlier, later, and fresh clocks of F."""
from new_capacity import *
from verify_new import archive,book
def main(device):
    sealed();xs,yp,f=exposure(device);x=xs['F'];a=f['F'];y=yp['F'];codes,bank=archive(x,y,a)
    cap=np.load(O/'capacity.npz',allow_pickle=False)
    feasible=valid(a,y)&(abs(a).sum(1)>0);ids=np.flatnonzero(feasible)
    sets={'all':np.ones(x.hr,bool),'earlier':x.h<20788,'later':x.h>=20788,'fresh':x.fresh}
    X=[];S=[];M=[]
    for n,keep in sets.items():
        m=B(key=n,h=x.h[keep],hr=int(keep.sum()),days=np.unique(x.h[keep]));s=np.repeat(keep,4)
        U,spec=matrix(m,values(m,y[s],a[ids][:,s],.5))
        K,_=book(m);mapping=np.zeros((len(K),x.hr));mapping[:,keep]=K
        X.append(U);S.extend(spec);M.append(mapping)
    Q=np.concatenate(X,1);del X
    H=np.concatenate(M,0);v=bank[-1,:,:,:,:2].reshape(33,x.hr,6)
    results={}
    for name,cond in [('all',ids>=0),('T_active_complete',cap['active'][0,ids]&cap['complete'][0,ids]),('T_pass',cap['passed'][0,ids]==12)]:
        row=ids[cond];r=certificate(Q[cond],S,row)
        d=np.zeros(Q.shape[1]);d[r['columns']]=r['d']
        weights=H.T@d.reshape(-1,6);scores=np.einsum('ha,pha->ph',weights,v)
        hi=scores[codes[row],np.arange(x.hr)].sum(1).max()
        expected=np.einsum('p,pha->ha',r['p'],v[codes[r['ids']],np.arange(x.hr)])
        lo=(H@expected).min()
        assert abs(lo-r['lo'])<1.e-9 and abs(hi-r['hi'])<1.e-9
        results[name]=dict(count=len(row),pure=Q[cond].min(1).max(),check_lo=lo,check_hi=hi,**r)
        print(name,len(row),results[name]['pure'],lo,hi,len(r['ids']),len(r['d']),flush=True)
    js('new_shared.json',results)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('device',type=Path);main(p.parse_args().device)
