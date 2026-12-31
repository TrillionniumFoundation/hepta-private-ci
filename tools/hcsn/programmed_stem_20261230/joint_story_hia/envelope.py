"""One-lane suffix enclosure plus simultaneous native checks over all eight lanes."""
from pathlib import Path
import sys
import json
import tempfile
import os

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import verify as v


def prove(work):
    ref=v.admitted(work)
    program,_=v.measure(work,ref)
    import radix
    np=v.np
    c=v.Clock(program)
    f=np.float32
    lo,hi=c.eq+np.array([-2**-10,2**-10],dtype='f4')
    assert lo<f(.5)<hi
    # Each of eight lanes has its own order of 256 distinct suffixes.
    labels=np.arange(256,dtype='u2')[:,None]^np.array([0,5,9,17,33,65,129,255],dtype='u2')
    bits=(labels[:,None,:]>>np.arange(7,-1,-1,dtype='u2')[None,:,None])&1
    obs=np.packbits(bits.astype('u1'),axis=2,bitorder='little')[:,:,0]
    assert np.array_equal(c.contexts(obs)[0],radix.direct(obs))
    x=np.vstack([bits,bits])
    a=np.repeat(np.array([lo,hi],dtype='f4'),256*8).reshape(512,8)
    b=np.full_like(a,f(.5))
    trans=[]
    for bit in (0,1):
        drive=np.full_like(a,c.x[bit])
        times=np.full_like(a,c.dt[bit])/3
        p=a.copy()
        for _ in range(3):
            _,p=radix.step(drive,times,b,p)
        assert lo<=p.min()<=p.max()<=hi
        trans.append([float(p.min()),float(p.max())])
    for t in range(8):
        choice=x[:,t]
        drive=c.x[choice]
        times=c.dt[choice]/3
        for _ in range(3):
            b,a=radix.step(drive,times,b,a)
        assert a.dtype==f and np.all(a[:256]<=a[256:])
    z=(a-c.eq[0])/(c.eq[1]-c.eq[0])
    gaps=[]
    for i in range(8):
        decoded=z>f(.5)
        assert np.array_equal(decoded,x[:,7-i])
        gaps.append(float(abs(z-f(.5)).min()))
        z=c.radix*z-(c.radix-1)*decoded.astype('f4')
        assert np.all(z[:256]<=z[256:])
    seed='2941'
    w=(work/'story31/fit01'/f'{seed}.col').read_bytes()
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        k=v.engine.Native(work,Path(tmp))
        weights=v.engine.Weights(program,v.sha(program),w,ref['edits'][seed]['file'])
        assert k.inspect(weights.a,len(weights.a),weights.b,len(weights.b))==0
        n=np.tile(np.arange(1,9),48)
        for i in range(0,256,48):
            batch=obs[i:i+48].ravel()
            out=k.predict(weights,n[:len(batch)],batch,2)
            shift=k.predict(weights,n[:len(batch)],batch,1)
            assert np.array_equal(out,shift)
    return dict(interval=[float(lo),float(hi)],endpoint_updates=trans,
                suffixes_per_lane=256,lanes=8,endpoint_comparisons=2*8*8*256,
                gaps=gaps,native_rows=2048,native_disagreements=0)


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("python3 -IB envelope.py WORK_ROOT")
    os.environ.update(TMPDIR=str(D),OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    print(json.dumps(prove(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
