"""Tight fixed-panel protection against drift of the single WAIT bias."""
from finite import *
from overview import get
import signatures as sg
import struct

MASK=(1<<64)-1
SIGN=1<<63


def bitkey(x):
    n=struct.unpack('>Q',struct.pack('>d',float(x)))[0]
    return (n^MASK)if n&SIGN else(n^SIGN)


def number(n):
    raw=(n^SIGN)if n&SIGN else(n^MASK)
    return struct.unpack('>d',struct.pack('>Q',raw))[0]


def find_edge(x,d,violates):
    low=bitkey(x)
    hi=bitkey(x+d)
    assert not violates(x)and violates(number(hi))
    while abs(hi-low)>1:
        mid=(low+hi)//2
        if violates(number(mid)):hi=mid
        else:low=mid
    assert hi-low==d
    return number(low),number(hi)


def panels(f,w):
    models,_=siblings(f)
    X=matrix(f,w)
    I=np.flatnonzero(names(f)<64)
    y=sg.sensors(f,models)[I]
    h=f.H[I,:48]
    nine=I[sg.pick(sg.criteria(X[I],h,y,24))[0]]
    i,j=np.triu_indices(len(models),1)
    gaps=abs(y[:,i]-y[:,j])
    channel=np.argmax(np.max(gaps,axis=0),axis=1)
    four=I[np.argsort(-np.min(gaps[:,np.arange(len(i)),channel],axis=1),kind='stable')[:4]]
    assert digest(pack([f.keys[i]for i in four]))==get('four')['selection']
    assert digest(pack([f.keys[i]for i in nine]))==get('catalog')['panels']['controls']
    return dict(four=four,nine=nine,half=I,all=np.arange(len(f.keys)))


def replace_bias(m,b):
    child=copy.deepcopy(m)
    child['network']['b2'][0]=float(b)
    return child


def collision(a,b):
    # Construct a common transcript when there are <=3 disjoint coordinates.
    bad=np.flatnonzero(abs(a-b)>2)
    if len(bad)>3:return False
    z=(a+b)//2
    if len(bad)>1:z[bad[1]]=a[bad[1]]
    if len(bad)>2:z[bad[2]]=b[bad[2]]
    keep=np.ones(len(z),bool)
    if len(bad):keep[bad[0]]=False
    assert sum((abs(z-a)>1)&keep)<=1 and sum((abs(z-b)>1)&keep)<=1
    return True


def sweep(M,V,panels):
    out={}
    for name,idx in panels.items():
        d={b:int(np.sum(abs(code(M[idx],b)-code(V[idx],b))>2))for b in range(8,41)}
        for k,n in d.items():
            assert (n<=3)==collision(code(M[idx],k),code(V[idx],k))
        enough=[k for k,n in d.items()if n>=4]
        # Rounding to a finer binary grid preserves separation once >2.
        assert enough==list(range(min(enough,default=41),41))
        out[name]=dict(bits=min(enough,default=None),at24=d[24],at30=d[30])
    return out


def arm(key,src,f,w,bench,panels):
    orig=bench.run(src,key)
    u=head(src)
    b=float(u[0,-1])
    base=[(k.split(':')[0],int(k.split(':')[2]))for k in f.keys]
    entered=sorted(reach(f,w,src))
    extra=sorted(set(entered)-set(base))
    rows=base+extra
    loc={x:i for i,x in enumerate(rows)}
    visits=np.array([loc[x]for x in entered])
    Y,_,L=eval_rows(w,src,rows)
    assert np.array_equal(L[:len(base)],f.L)
    control=(Y*L).sum(1)[:len(base)]
    mask=L[visits,1]
    slots=visits[mask]
    # Single-row reference dot order replicates Policy.predict.
    actor=w.Policy(src)
    W,B,V,C=tensors(src)
    z=[]
    for k,j in rows:
        o=w.entries[k][1]
        m,g,t=actor.represent(o['public'],o['states'][j])
        h=np.tanh(W@np.r_[t,m,g]+B)
        z.append((V@h)[0])
    z=np.array(z)
    assert np.array_equal(z+b,Y[:,1])
    wait=Y[slots,1]
    rival=np.max(np.where(L[slots],Y[slots],-np.inf)[:,[0,2,3,4,5]],axis=1)
    assert np.all(wait!=rival)
    report={}
    for direction in (-1,1):
        active=(rival-wait)*direction>0
        def crossed(x,strict):
            gaps=(z[slots]+x-rival)*direction
            return np.any(active&((gaps>0)if strict else(gaps>=0)))
        safe,touch=find_edge(b,direction,lambda x:crossed(x,False))
        _,flip=find_edge(b,direction,lambda x:crossed(x,True))
        assert not crossed(safe,False)and crossed(touch,False)and crossed(flip,True)
        record={}
        for label,val in [('safe',safe),('touch',touch),('flip',flip)]:
            obj=replace_bias(src,val)
            low,_,mask=eval_rows(w,obj,rows)
            assert np.array_equal(mask,L)
            assert np.array_equal(low[:,1],z+val)
            assert np.array_equal(low[:,2:],Y[:,2:])
            M=(low*L).sum(1)[:len(base)]
            assert np.all((M-control)*direction>=0)
            if label!='safe':record[label]=sweep(control,M,panels)
            if label=='touch':continue
            item=bench.run(obj)
            if label=='safe':
                assert item['pmf']==orig['pmf']
                continue
            record.update(delta=abs(val-b),tie_width=abs(bitkey(flip)-bitkey(touch)),
                changes_pmf=item['pmf']!=orig['pmf'],gain=item['J']-orig['J'],
                mean=item['mean']-orig['mean'],risk=item['risk']-orig['risk'],
                calls_saved=item['calls_saved']-orig['calls_saved'],restored=item['restored'])
        report[str(direction)]=record
        print(key,direction,record['delta'],record['tie_width'],record['changes_pmf'],record['gain'],
            {k:[record[t][k]['bits']for t in ('flip','touch')]for k in panels},flush=True)
    return report


def main():
    f,w=open_train()
    p=panels(f,w)
    bench=Bench(f,w)
    r={k:arm(k,m,f,w,bench,p) for k,m in
       [('E6',f.parent),('Q46',f.q),('B17',f.b),('sum',combo(f))]}
    save('bounds.json',r)


if __name__=='__main__':main()
