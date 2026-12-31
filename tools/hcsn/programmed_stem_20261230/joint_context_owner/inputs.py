"""Read pinned experiments only. No source identifier, timing labels, or boundaries enter the predictor."""
from pathlib import Path
from hashlib import sha256
import json, os, sys, tempfile
D=Path(__file__).resolve().parent
E=D.parent
A=E/'joint_language_adopt'
sha=lambda z:sha256(z).hexdigest()
def check(p,d):
    x=p.read_bytes()
    assert sha(x)==d
    return x
reg=json.loads(check(D/'REGISTER.json','d11618e5c7b574bfa0b7c92f555a48d2ef8df9b508f7a4037b99a6a3c048c92e'))
check(D/'PLAN_ZH.md','3c8b116cca5d96670e4e8f7c3bcca1c6f24b37eb3aa71cf747b94a8c91482098')
names=reg['constants']['arms']
order=reg['books']


def setup(work,stage):
    for line in check(A/'SHA256SUMS',reg['adopt_sha256sums']).decode().splitlines():
        key,name=line.split()
        check(A/name,key)
    sys.path.insert(0,str(A))
    global a,np
    import adopt as a
    ref=a.setup(work)
    np=a.np
    os.environ['TMPDIR']=tempfile.tempdir=str(stage)
    return ref


def build(work,stage,ref):
    # Reconstruct old models before any stream creation and verify all integer digests.
    seed=reg['root']
    seal=json.loads((A/'SEALED.json').read_bytes())
    origin=seal['models'][seed]
    code,measured=a.v.measure(work,ref)
    assert measured==seal['projection']
    k=a.na.Native(work,stage,code)
    assert k.identity==seal['program']
    (stage/'program').write_bytes(code)
    c=a.radix.Clock(code)
    delta,direct=a.cached_deltas(k,c,work,seal)
    base=a.parent(work,seed,ref)
    assert list(delta)==list(map(str,order))==list(direct)
    packed=[base]+[k.combine(base,d,59392) for d in delta.values()]+[a.pooled(k,base,delta)]
    claims=[origin['parent']]+[origin['books'][str(i)]['image'] for i in order]+[origin['pooled']]
    for j,(raw,expected) in enumerate(zip(packed,claims,strict=True)):
        m=a.Model(raw,c)
        assert m.identity==expected
        (stage/f't{j}').write_bytes(m.compiled)
    (stage/'base').write_bytes(packed[-1])
    return measured


def bodies(work):
    source=(work/'story31/source.txt').read_bytes()
    old=[source]
    books={}
    for i in order:
        n=str(i)
        w=a.WINDOW[n]
        x=check(work/'books31'/(n+'.txt'),a.VERSIONS[n]['file'])
        data=a.acquire.book(x)
        assert sha(data)==a.VERSIONS[n]['book']
        assert len(data)==w['bytes'] and 65536<w['middle'][0]<w['observe'][0]
        old.extend([data[slice(*w['middle'])],data[w['observe'][0]:w['blind'][1]]])
        books[i]=data
        spans=[(z['lo'],z['hi']) for flow in reg['streams'] for z in flow if z['id']==i]
        assert len(spans)==6 and spans[0][0]==16384 and spans[-1][1]==65536
        assert all(r[1]==s[0] for r,s in zip(spans,spans[1:]))
    known={z[j:j+64] for z in old for j in range(len(z)-63)}
    return books,known


def assemble(stream,books,known):
    payload=bytearray()
    earlier=set()
    # Strata 0 = not enough genuine same-piece bytes, 1 = old literal,
    # 2 = first matched only within this stream, 3 = first occurrence here and absent from old.
    status=bytearray()
    for segment in stream:
        x=books[segment['id']][segment['lo']:segment['hi']]
        assert len(payload)==segment['t'] and len(x)>1024
        payload.extend(x)
        status.extend(b'\0'*63)
        for j in range(len(x)-63):
            k=x[j:j+64]
            status.append(1 if k in known else 2 if k in earlier else 3)
            earlier.add(k)
    assert len(payload)==len(status)==147456
    return bytes(payload),np.frombuffer(status,'u1')


def histories(x):
    y=np.frombuffer(x,'u1')
    t=np.arange(len(y))
    n=np.where(t==0,0,(t-1)%64+1)
    allkeys=np.zeros((8,len(y)),dtype='<u8')
    for j in range(8):
        if j:allkeys[j]=allkeys[j-1]
        if len(x)>j+1:
            allkeys[j,j+1:]|=y[:len(x)-j-1].astype('<u8')<<(8*j)
        allkeys[j,n<j+1]=0
    return y,n,allkeys


def snapshots(work,stage,data,score,points=(32768,98304,147456)):
    # Independent whole-prefix reconstruction using shifted suffixes and the original NumPy code.
    base=(stage/'base').read_bytes()
    y,n,keys=histories(data)
    c=a.radix.Clock((stage/'program').read_bytes())
    used=0
    if len(data)%64==0:
        trits,_=c.contexts(y.reshape(-1,64))
        assert np.array_equal(trits[:,:-1],keys[:,1:])
    out=[]
    for stop in points:
        for j,start in enumerate((max(0,stop-4096),0)):
            z=slice(start,stop)
            change=a.sp.weights(keys[:,z],n[z],y[z])
            raw=a.raw_join(base,change)
            m=a.Model(raw,c)
            for i,values in enumerate([raw,m.compiled]):
                p=stage/f'save-{stop}-{2*j+i}'
                assert p.read_bytes()==values
                used+=p.stat().st_size
                p.unlink()
            row=dict(t=stop,recent=j==0,**m.identity)
            if stop<len(data):
                point=slice(stop,stop+1)
                s=a.sp.Summary()
                s.add(m.kn.conditional(keys[:,point],n[point])[0],y[point])
                ref=s.finish()
                assert abs(ref['nll']-score[stop,8+j,0])<1.e-11
                assert abs(ref['brier']-score[stop,8+j,1])<1.e-11
            out.append(row)
    return dict(tables=out,temporary_bytes=used,direct_match=True)
