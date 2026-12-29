"""Export one row-fused first-layer F32 image with checked numeric identity. No dataset values."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
if __package__:
    from .fusion import Shared,ROWS,SIZES,digest,require
else:
    from fusion import Shared,ROWS,SIZES,digest,require

NAMES = ('drive','time','drive_bias','time_bias','memory','intent_rows','motion1_rows','motion2_rows')


def write(shared,folder):
    folder.mkdir(exist_ok=False,parents=True)
    data = {}
    for key,v in zip(NAMES,[*shared.weights,*shared.bias,shared.gain,*ROWS],strict=True):
        with (folder/(key+'.bin')).open('xb') as out:
            v.tofile(out)
        data[key] = dict(shape=list(v.shape),dtype=v.dtype.str,sha256=digest(v),length=v.nbytes)
    claim = dict(size=shared.size,model=shared.identity,arrays=data)
    with (folder/'manifest.json').open('x') as f:
        json.dump(claim,f,sort_keys=True,indent=2)
        f.write('\n')


def verify(folder,size,identifier):
    d = SIZES[size]
    doc = json.loads((folder/'manifest.json').read_bytes())
    require(doc['size']==size and doc['model']==identifier and set(doc['arrays'])==set(NAMES),'image frame')
    combined = sha256(b'ROUTE-DCT-01')
    count = 0
    shapes = [(d,d),(d,d),(d,),(d,),(4,d),(154,),(12,),(12,)]
    for i,(key,shape) in enumerate(zip(NAMES,shapes,strict=True)):
        expect = doc['arrays'][key]
        dtype = '<f4' if i<5 else '<i8'
        path = folder/(key+'.bin')
        length = int(np.prod(shape))*np.dtype(dtype).itemsize
        require(path.stat().st_size==length==expect['length'] and list(shape)==expect['shape'] and
                dtype==expect['dtype'],'image layout')
        with path.open('rb') as f:
            signature = sha256()
            while block:=f.read(1<<20):
                signature.update(block)
        require(signature.hexdigest()==expect['sha256'],'image digest')
        combined.update(signature.digest())
        count += length
    require(combined.hexdigest()==identifier,'image binding')
    return dict(size=size,identity=identifier,payload=count)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['models','drives','patch']:
        p.add_argument(name,type=Path)
    p.add_argument('--size',choices=SIZES)
    p.add_argument('--output',type=Path)
    args = p.parse_args()
    if args.output and not args.size:
        p.error('--output takes one explicit --size')
    for k in ([args.size] if args.size else SIZES):
        s = Shared(k,args.models,args.drives,args.patch)
        with TemporaryDirectory(dir=Path.cwd()) as temp:
            root = args.output if args.output else Path(temp)/k
            write(s,root)
            print(json.dumps(verify(root,k,s.identity),sort_keys=True),flush=True)
        del s
