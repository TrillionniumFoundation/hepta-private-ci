"""New integer moment protocol, distinct from reproducibility of old input bytes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from aggregate import (np,json,hashlib,need,digest,features,fit,contribution,combine,solve,
                       reduce_rows,decode,scores)

import math


def accumulate(z):
    a = np.ascontiguousarray(z, dtype='<f4').reshape(-1,9)
    n=len(a)
    need(0<n<2**28 and np.isfinite(a).all(),'normalizer domain')
    out=[]
    for j in range(9):
        w=a[:,j].view('<u4')
        e=((w>>23)&255).astype(np.int64)
        # A subnormal has the same unit as a number in the first normal bin.
        m=(w&0x7fffff).astype(np.int64)+(e!=0).astype(np.int64)*2**23
        exponent=np.maximum(e,1)-1
        hi,lo=m>>12,m&4095
        def bins(v):
            return np.bincount(exponent,weights=v,minlength=254)
        t=bins(np.where(w>>31,-m,m))
        aa,ab,bb=bins(hi*hi),bins(hi*lo),bins(lo*lo)
        total=sum(int(x)<<k for k,x in enumerate(t))
        squares=sum(((int(x)<<24)+(int(y)<<13)+int(q))<<(2*k)
                    for k,(x,y,q) in enumerate(zip(aa,ab,bb)))
        out.append((total,squares))
    return n,out


def encode_exact(row):
    n,pairs=row
    return n.to_bytes(8,'little')+b''.join(s.to_bytes(40,'little',signed=True)+
        q.to_bytes(80,'little')for s,q in pairs)


def decode_exact(b):
    need(len(b)==1088,'width')
    return (int.from_bytes(b[:8],'little'),[(int.from_bytes(b[k:k+40],'little',signed=True),
             int.from_bytes(b[k+40:k+120],'little'))for k in range(8,1088,120)])


def plus(x,y):
    n,a=x
    m,b=y
    need(n+m<2**28,'points')
    return n+m,[(u+v,s+t)for (u,s),(v,t) in zip(a,b,strict=True)]


def normalize_values(moment):
    n,pairs=moment
    mu=np.array([s/(n<<149)for s,q in pairs],dtype='<f8')
    scale=np.array([math.sqrt((n*q-s*s)/((n*n)<<298))for s,q in pairs],dtype='<f8')
    need(np.isfinite(scale).all()and (scale>0).all(),'scale')
    return mu,scale


def reference(z):
    samples=z.reshape(-1,9)[:257]
    result=[]
    for v in samples.T:
        integers=[]
        for value in v:
            x,y=float(value).as_integer_ratio()
            integers.append((x<<149)//y)
        result.append((sum(integers),sum(q*q for q in integers)))
    need(accumulate(samples)==(len(samples),result),'integer oracle')
    return int(samples.size)


def numbered(x,y,g,folds):
    rows=[]
    c=int(y.max())+1
    for i in range(folds):
        test=(g-1)//2==i
        val=(g-1)//2==(i+1)%folds
        train=~(test|val)
        split=sorted(map(int,np.unique(g[train])))
        cases=[x[g==j]for j in split]
        whole=accumulate(x[train])
        checked=reference(x[train])
        other=[x[train][j::3]for j in range(3)]
        base=encode_exact(whole)
        means,scales=normalize_values(whole)
        def trans(values,params):
            u,s=params
            return (np.clip((values-u)/s,-5,5)/5).astype('<f4')
        target=trans(x,(means,scales))
        order_checks=[]
        for pieces in (cases,other):
            packets=[encode_exact(accumulate(part))for part in pieces]
            partial=[decode_exact(p)for p in packets]
            for label in ('serial','reverse','tree'):
                agg=reduce_rows(partial,plus,label)
                need(encode_exact(agg)==base,'same statistics')
                params=normalize_values(agg)
                need(all(u.tobytes()==v.tobytes()for u,v in zip(params,(means,scales))),'same parameters')
                # Equal parameters yield the same elementwise map under these execution conditions.
                need(digest(trans(x,params))==digest(target),'same inputs')
                order_checks.append([len(pieces),label])
        raw=x[train].astype(np.float64)
        old=trans(x,(raw.mean((0,1)),raw.std((0,1))))
        used=test|val
        f=features(old)['spectrum']
        baseline=scores(f[used],fit(f,y,train))
        packets=[]
        for j in split:
            choose=g==j
            a=features(trans(x[choose],(means,scales)))['spectrum']
            packets.append(contribution(a,y[choose],c))
        moment=reduce_rows([decode(p,c)for p in packets],combine,'tree')
        par,residual=solve(moment)
        logits=scores(features(target[used])['spectrum'],par)
        pred=logits.argmax(1)
        gap=float(np.diff(np.sort(baseline,axis=1)[:,-2:],axis=1).min())
        delta=float(np.abs(baseline-logits).max())
        mask=test[used]
        integers=hashlib.sha256(base).hexdigest()
        rows.append(dict(fold=i,people=split,oracle=checked,n=int(train.sum()),comparisons=order_checks,
            statistics=integers,mean=digest(means),sd=digest(scales),input=digest(target),
            legacy=digest(old),test_input=digest(target[test]),legacy_test=digest(old[test]),
            different=[int(np.count_nonzero(old[m].view('<u4')!=target[m].view('<u4')))for m in [train,val,test]],
            delta=delta,min_margin=gap,disagreed=int((pred!=baseline.argmax(1)).sum()),
            residual=residual,test_hits=int(np.sum(pred[mask]==y[test])),out=digest(pred[mask].astype('<i8')),
            first=len(split)*len(base),broadcast=len(split)*144,second=sum(map(len,packets))))
    return rows
def from_windows(path,folds):
    arrays=np.load(path,allow_pickle=False)
    x,y,g,k=[arrays[key]for key in ('x','y','g','k')]
    return dict(x=digest(x),y=digest(y),g=digest(g),k=digest(k),numpy=np.__version__,
                records=numbered(x,y,g,folds))


if __name__=='__main__':
    import sys
    for name,path,folds in zip(['motion','sports'],sys.argv[1:],[5,4],strict=True):
        result=from_windows(path,folds)
        with open(name+'_norm.json','x')as fh:json.dump(result,fh,indent=1,sort_keys=True,allow_nan=False)
        print(name,len(result['records']),max(r['disagreed']for r in result['records']),
              max(r['delta']for r in result['records']),flush=True)
