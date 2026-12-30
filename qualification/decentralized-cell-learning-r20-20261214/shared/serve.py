"""Standalone CPU inference. Inputs are a saved head, the domain and 61 binary indicators."""
from pathlib import Path
import argparse,base64,hashlib,json,math,struct,zlib


def read(table,rows,cols):
    if table['shape']!=[rows,cols]:raise ValueError('shape')
    raw=zlib.decompress(base64.b64decode(table['data'],validate=True))
    if len(raw)!=8*rows*cols or hashlib.sha256(raw).hexdigest()!=table['sha256']:
        raise ValueError('saved array identity')
    values=list(struct.iter_unpack('<%dd'%cols,raw))
    if not all(math.isfinite(v) for row in values for v in row):raise ValueError('nonfinite')
    return list(zip(*values))


def dot(z,m):
    return [math.fsum(a*b for a,b in zip(z,col,strict=True)) for col in m]


class Reader:
    def __init__(self,model,domain):
        r=model['dimensions']
        if not (1<=r<=62):raise ValueError('rank')
        self.projection=read(model['projection'],62,r)
        self.head=read(model['heads'][domain],r,27)

    def __call__(self,bits):
        if len(bits)!=61 or any(v not in (0,1) for v in bits):
            raise ValueError('61 binary indicators required')
        z=dot([*bits,1],self.projection)
        return dot(z,self.head)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',choices=('airline','retail'))
    p.add_argument('profile',choices=('keep2','shared8','keep_wait','prior_wait','prior_common'))
    p.add_argument('domain',choices=('airline','retail'))
    p.add_argument('bits',help='exactly 61 binary digits')
    a=p.parse_args()
    archive='models.json' if a.profile in ('keep2','shared8') else 'partial_models.json'
    path=Path(__file__).resolve().parent/archive
    model=json.loads(path.read_text())[a.target][a.profile]
    out=Reader(model,a.domain)(list(map(int,a.bits)))
    print(json.dumps(dict(action=out.index(max(out)),scores=out),sort_keys=True))
