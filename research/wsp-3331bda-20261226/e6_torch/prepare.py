"""Construct paired public E6 training tensors, without any scoring law."""
import base64
import io,lzma
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PROTECT=HERE.parent/'e6_protect'
sys.path.insert(0,str(PROTECT))
import pairs as e
from pairs import check,np,pack,sha
import train

def arrays():
    d=e.collect()
    check(len(d['x'])==672 and len(d['q'])==672,'sample')
    check(np.array_equal(d['threshold'][:,76:],d['x'][:,76:][:,e.ORDER]),'wiring')
    z=dict(clean=d['x'],clock=d['clock'][:,e.SLICES['clock']],drive=d['drive'][:,43:],
           target=d['q'],legal=d['mask'],**{k:e.NET[k] for k in ['w1','b1','w2','b2']})
    data={k:np.ascontiguousarray(v,dtype='u1' if k=='legal' else '<f8') for k,v in z.items()}
    return data

def raw_input(data):
    r=basis(data)
    approx=train.reconstruct(r)
    exact=np.stack((data['clean'][:,43:],data['clock'][:,1:],data['drive']))
    delta=exact.view('<i8')-approx.view('<i8')
    check(abs(delta).max()<=127,'decoder ULP width')
    r['correction']=delta.astype('i1')
    f=io.BytesIO()
    np.savez(f,**r)
    return lzma.compress(f.getvalue())

def sources():
    return {str(k.relative_to(HERE.parent)):sha(k.read_bytes()) for k in [
                   HERE/'train.py',HERE/'prepare.py',HERE/'PROTOCOL.md',
                   PROTECT/'pairs.py',PROTECT/'evaluate.py',e.PINS]}

def build(out):
    source=(HERE/'train.py').read_bytes()
    d=arrays()
    raw=raw_input(d)
    token=train.identity(d)
    check(token==train.PIN,'input array pin')
    check(train.identity(train.decode(raw))==token,'input reload')
    marker=b"EMBEDDED=''"
    check(source.count(marker)==1,'marker')
    single=source.replace(marker,b"EMBEDDED='"+base64.b85encode(raw)+b"'")
    compile(single,'standalone','exec')
    check(len(single)<=262144,'upload cap')
    record=dict(model=e.PIN,arrays=token,files=sources(),compressed=len(raw),
                compressed_sha=sha(raw),embedded=len(single),embedded_sha=sha(single))
    out.mkdir(exist_ok=False)
    (out/'input.npz.xz').write_bytes(raw)
    (out/'standalone.py').write_bytes(single)
    (out/'input.json').write_bytes(pack(record)+b'\n')
    return record

def basis(d):
    keys=sorted(e.BASE.tables)
    tables=np.stack([e.BASE.tables[k] for k in keys])
    obs=[np.ones(33)]
    timing=[]
    code=[]
    tick=[]
    rng=np.random.default_rng(e.RANDOM)
    for p in e.worlds.sample(e.TRAIN,96,'protection'):
        a,b=([keys.index((dt,m*k)) for dt,k in zip(p['duration'],p['drive'],strict=True)]
             for m in (1,-1))
        for s in e.path(p,rng):
            code.append((a,a,b))
            tick.append(s['tick'])
            row=[]
            for state in (s,e.clock(p,s,True),s):
                vec=[0]*6
                for h in state['history']:
                    r=h['reliability']
                    z=(np.array([[r,1-r],[1-r,r]])@e.BASE.confusion)[
                        (np.asarray(e.MODEL['coordinates'])>0).astype(int),h['observation']]
                    idx=next((j for j,v in enumerate(obs) if np.array_equal(v,z)),None)
                    if idx is None:
                        idx=len(obs)
                        obs.append(z)
                    vec[h['observation_tick']-1]=idx
                row.append(vec)
            timing.append(row)
    r={k:d[k] for k in ('target','legal','w1','b1','w2','b2')}
    r.update(prior=np.repeat(d['clean'][::7,43:76],7,axis=0),
             last=d['clock'][:,0],public=d['clean'][:,:43],
             code=np.asarray(code,dtype='u1').transpose(1,0,2).copy(),
             tick=np.asarray(tick,dtype='u1'),tables=tables,mask=e.BASE.mask,
             likelihood=np.stack(obs),obs=np.asarray(timing,dtype='u1').transpose(1,0,2).copy())
    check(len(keys)==12 and len(obs)<256,'library')
    return r

if __name__=='__main__':
    print(pack(build(Path(sys.argv[1]))).decode())

