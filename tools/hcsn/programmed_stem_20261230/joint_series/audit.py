"""Independent comparisons over sealed arrays. This script never imports the scorer."""
from pathlib import Path
import math,sys,json,hashlib
import numpy as np
def require(ok):
    if not ok:raise ValueError('inconsistent result')
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify(out):
    pin=out/'FREEZE.json'
    require(digest(pin)=='414ee4d1b8263be74140c5abf6d665812bb48ede6c9c585201168d90fb1955f8')
    report=json.loads((out/'RESULTS.json').read_bytes())
    for name,q in json.loads(pin.read_bytes())['files'].items():
        src='grid' if name=='random' else name
        p=out/(src+'_metadata.npz')
        f=out/(name+'.npz')
        require(digest(p)==q['sources'] and digest(f)==q['outputs'])
        with np.load(p,allow_pickle=False) as data:
            target=data['y']
            mode=data['src']
            x=data['x']
            if name=='random':
                i=np.arange(len(target))[:,None]
                perms=data['perm']
                require((np.sort(perms,axis=1)==np.arange(256)).all())
                target,mode,x=[v[i,perms] for v in (target,mode,x)]
        rec=report[name]
        N=len(target)
        require(N==2048 and np.isin(target,[-1,1]).all())
        with np.load(f,allow_pickle=False) as data:
            h=data['h'];e=data['e']
            w=data['weights']
            p=data['pred']
            require(w.shape==(N,257,16) and (w.sum(2)==2**24).all() and (w[:,0]==2**20).all())
            require((w>=32768).all())
            row=data['lm']
            branch=data['m']
            # Verify contractions with a different summation order. Audit arithmetic boundaries too.
            r=np.exp(row)
            a=np.einsum('ntk,ntk,ntk->nt',r,w[:,:-1],branch)/np.einsum('ntk,ntk->nt',r,w[:,:-1])
            b=(r*branch).sum(2)/r.sum(2)
            require(abs(a-p).max()<1.e-12)
            ties=0
            for key,z in [('primary',a),('cold',b)]:
                outside=np.abs(abs(z)-.125)>1.e-12
                pred=np.where(abs(z)>=.125,z,h)>0
                require(np.array_equal(data[key][outside]>0,pred[outside]))
                ties+=int((~outside).sum())
            original=data['primary']
            require(np.array_equal(original>0,np.where(abs(p)<.125,h,p)>0))
            require(np.array_equal(data['ewma']>0,np.where(abs(p)<.125,e,p)>0))
            good=original==target
            require((original==-target).sum()==rec['reversed_semantics'])
            for k,r in rec['primary_vs'].items():
                if k=='oracle':continue
                other=data[k]==target
                require(int(other.sum())==rec['correct'][k])
                g=int((good & ~other).sum());l=int((~good & other).sum())
                require(g==r['gain'] and l==r['loss'])
                counts=[int(np.count_nonzero(x))-int(np.count_nonzero(y)) for x,y in zip(good,other,strict=True)]
                require(sum(counts)==g-l)
                var=(sum(d*d for d in counts)-sum(counts)**2/N)/((N-1)*256**2)
                require(abs(r['sd_mean']-math.sqrt(var/N))<1e-14)
                expected=(g-l)/good.size
                require(expected==r['mean'])
                if k=='cold':
                    lower=expected-math.sqrt(2*var*math.log(80)/N)-14*math.log(80)/(3*(N-1))
                    require(abs(lower-r['lower'])<1e-14)
                for j in range(8):require(int((other&(mode==j)).sum())==rec['cohort'][str(j)]['correct'][k])
            require(int(good.sum())==rec['correct']['primary'])
            # Recompute all observation losses including the first and last task.
            loss=-np.log(np.sum(w[:,:-1].astype(float)*np.exp(row),axis=2)/2**24).sum(1)
            err=float(abs(loss-data['loss_primary']).max())
            require(err<2.e-9)
            print(name,good.size,int(good.sum()),'boundary exceptions',ties,'nll max',err,flush=True)
    require(report['gate']==all(report[k]['primary_vs']['cold']['lower']>0 for k in ('grid','shift')))
if __name__=='__main__':verify(Path(sys.argv[1]))
