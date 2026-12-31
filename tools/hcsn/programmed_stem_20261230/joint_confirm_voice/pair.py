"""Join intentionally by digit after the independent ledgers have been sealed."""
from pathlib import Path
import sys,json
import numpy as np
from combine import joint,need,pin
from capture import signature,collect
from corpus import labels


def trio(d,y):
    return [int(np.sum(d==y)),int(np.sum((d>=0)&(d!=y))),int(np.sum(d<0))]


def pools(y):
    def key(i):return pin(('joint-confirm-voice-v1/'+str(i)).encode('ascii'))
    return np.array([sorted(np.flatnonzero(y==d),key=key)[:112] for d in range(10)])


def banks(h,v):
    need(len(h)==len(v))
    a=h[:,0].astype(int)
    b=v[:,0].astype(int)
    block=v[:,-1].astype(bool)
    p=joint(a,b,block)
    return dict(ink=a,voice=b,agree=joint(a,b,False),screen=p,
                block68=np.where((p==6)|(p==8),-1,p))


def equal_coverage(z,y,d,n):
    two=np.sort(z,axis=1)[:,-2:]
    m=two[:,1]-two[:,0]
    eligible=d>=0
    need(eligible.sum()>=n)
    if n==0:return [0,0.,0]
    cut=np.sort(m[eligible])[-n]
    a=eligible&(m>cut)
    b=eligible&(m==cut)
    err=d!=y
    expected=(a&err).sum()+(n-a.sum())*(b&err).sum()/b.sum()
    return [n,round(float(expected),4),int(b.sum())]


def bounds(h,v,y):
    # Sharp bounds for a one-to-one coupling within each true class.
    # For any candidate k the two index sets can overlap by at most min(p,q).
    # The lower bound max(0,p+q-n) is jointly achievable for disjoint diagonals.
    a=h[:,0].astype(int)
    b=np.where(v[:,-1]>0,-1,v[:,0]).astype(int)
    rows=[]
    for d in range(10):
        t=y==d
        n=int(t.sum())
        u=np.bincount(a[t]+1,minlength=11)[1:]
        w=np.bincount(b[t]+1,minlength=11)[1:]
        lo=np.maximum(0,u+w-n)
        hi=np.minimum(u,w)
        exp=u*w/n
        other=np.arange(10)!=d
        rows.append([int(lo[d]),round(float(exp[d]),6),int(hi[d]),
                     int(lo[other].sum()),round(float(exp[other].sum()),6),int(hi[other].sum())])
    total=np.array(rows).sum(0)
    return dict(all=[int(x) if i%3!=1 else round(float(x),6) for i,x in enumerate(total)],digits=rows)


def evaluate(h,v,y,exhaustive=True):
    output=banks(h,v)
    screen=output['screen']
    n=int(np.sum(screen>=0))
    return dict(n=len(y),gaps=int(v[:,-1].sum()),arms={k:trio(d,y) for k,d in output.items()},
                by_digit=[trio(screen[y==d],y[y==d]) for d in range(10)],
                same_count=dict(ink=equal_coverage(h[:,1:],y,output['ink'],n),
                                voice=equal_coverage(v[:,1:11],y,output['voice'],n)),
                ranges=bounds(h,v,y) if exhaustive else None)


def conflict(h,v):
    rows=banks(h,v)
    return dict(n=len(h),gaps=int(v[:,-1].sum()),
                offered={k:int(np.sum(d>=0)) for k,d in rows.items()})


def grade(folder):
    record=json.loads((folder/'CAPTURE.json').read_bytes())
    with np.load(folder/'private.npz',allow_pickle=False)as f:
        d=dict(f)
    need(signature(d)==record['signatures'])
    _,_,label,_=collect(folder/'uci.zip','tes')
    p=pools(label)
    groups,y,repetition=labels('held')
    i=50*(groups-4)+repetition
    anchor=p[y,i]
    need(len(np.unique(anchor))==1000 and np.array_equal(y,label[anchor]))
    full=d['pen'][anchor]
    short=d['pen_short'][anchor]
    wav=d['sound']
    cut=d['sound_short']
    out=dict(complete=evaluate(full,wav,y),pen_short=evaluate(short,wav,y),
             sound_short=evaluate(full,cut,y),both_short=evaluate(short,cut,y),
             pause=conflict(full[::2],d['silence']),no_pause=conflict(full[::2],d['joined']))
    valid=np.setdiff1d(np.arange(120),record['external']['missing'])
    if len(valid):
        extra=p[valid%10,100+valid//10]
        need(not np.intersect1d(extra,anchor).size)
        out['external']=evaluate(d['pen'][extra],d['extra'],valid%10,False)
    pos=np.arange(len(y))
    need(np.array_equal(pos,10*i+y))
    other=10*i+(y+1)%10
    swap=(y==6)|(y==8)
    opposite=10*i[swap]+14-y[swap]
    repeat=500*(groups-4)+10*((repetition+1)%50)+y
    need(np.all(y[other]!=y) and np.all(y[opposite]!=y[swap]))
    need(np.all(y[repeat]==y) and np.all(repeat!=pos))
    out['next_digit']=conflict(full,wav[other])
    out['swap68']=conflict(full[swap],wav[opposite])
    out['other_record']=conflict(full,wav[repeat])
    out['binding']=pin(np.column_stack([anchor,other,repeat]).astype('<i4').tobytes())
    return out


if __name__=='__main__':
    print(json.dumps(grade(Path(sys.argv[1])),sort_keys=True,indent=1))
