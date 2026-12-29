"""Re-evaluate each side independently, using no predictions from the other device."""
import argparse
import json
from pathlib import Path
import tempfile
import numpy as np
from .guard import NativeGuard,UNIT,EPS
from .verify_stress import verify,require,unpack,decide
from .tie import paired_inputs
from .emit import dig,SIZES


def actual(root,size):
    for mode in ('','refined_'):
        data=json.loads((root/f'margins_{mode}{size}.json').read_bytes())
        x=unpack(data['raw'],(156,7))
        mask=np.eye(4,dtype=bool)[x[:,0].astype(int)]
        yield ('refined' if mode else 'initial'),[(x[:,i,None]*mask,x[:,i+1,None]*mask,mask)
                                                for i in [3,5]]
    cpu,gpu=[json.loads((root/f'tie_{dev}_{size}.json').read_bytes()) for dev in ['cpu','gpu']]
    _,i,j,m=paired_inputs(cpu['fees'])
    r=np.arange(len(i))
    pair=[]
    for src in (cpu,gpu):
        a=np.zeros_like(m,float)
        v=np.zeros_like(a)
        a[r,i],a[r,j],v[r,i],v[r,j]=unpack(src['raw'],(234,4)).T
        pair.append((a,v,m))
    yield 'tie',pair
    yield 'ordinary',[np.split(unpack(cpu['normal'],(8,16,12)),3,axis=-1)]


def compare(guard,pair):
    native=[guard(*x) for x in pair]
    choices,real=zip(*[decide(*x) for x in pair])
    summary=[]
    for i,value in enumerate(native):
        agreed=value>=0
        require(all(np.all(value[agreed]==c[agreed]) for c in choices))
        require((value[agreed]==real[i][agreed]).all())
        summary.append(dict(n=value.size,defer=int((~agreed).sum()),confirmed=int(agreed.sum()),
                            extra=int(((real[i]>=0)&~agreed).sum()),output_sha256=dig(value)))
    return summary


def exercise(guard):
    rng=np.random.default_rng(30107)
    q=[-2*EPS-1,-2*EPS,-EPS-1,-EPS,-EPS+1,-1,0,1,EPS-1,EPS,EPS+1,2*EPS,2*EPS+1]
    a,v=rng.choice(q,(2,10000,4)).astype(float)/UNIT
    m=rng.integers(0,2,(10000,4)).astype(bool)
    result=guard(a,v,m)
    return dict(n=result.size,deferred=int((result<0).sum()),digest=dig(result))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    root=p.parse_args().root
    with tempfile.TemporaryDirectory() as temp:
        hia=NativeGuard(temp)
        verify(root,SIZES)
        results={size:{k:compare(hia,rows) for k,rows in actual(root,size)} for size in SIZES}
        print(json.dumps(dict(build=hia.info,adversarial=exercise(hia),results=results),
                         allow_nan=False,indent=2))
