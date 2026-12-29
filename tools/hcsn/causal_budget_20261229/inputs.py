"""Replay previous public synthetic contexts; keep transient HIA build in this directory."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'causal_sequential_20261229'
DIGESTS={'contexts.py':'8a8db4d62a7dd95baefccc4e2e8cb05cffe7db384a9b928bc1fbb7e5dd4c5350',
         'fields.py':'0f85830e495206c56faa5a519b93d6ac33433a55faf953d6c057500d990a4454',
         'results/0.1B.json':'ec72a3f11350a936cce01afad27feef4e4425beb447bf8f9bb6c136521c5a927',
         'results/0.5B.json':'88b2a215ea4b7a408b35a08def0a7dd7ab39f9803c12cf839c920a2acd87ad3d',
         'results/1B.json':'9aea4690950eaac14a7c50c5710fcbb2aebb5f17f509350a2d6d664b00bed4b8'}
for p,expected in DIGESTS.items():
    if sha256((PREV/p).read_bytes()).hexdigest()!=expected:
        raise ValueError('prior source '+p)
sys.path.insert(0,str(PREV))
from contexts import N,ARTIFACTS,cases,offsets,split,digest,check,supplied,TOL,GAMMA,Native,pick


def earlier(size):
    return json.loads((PREV/'results'/(size+'.json')).read_bytes())


def encode(size,folder):
    model=supplied(size)
    x=cases()
    with TemporaryDirectory(dir=HERE) as tmp:
        op=Native(tmp)
        h=np.concatenate([model.run(batch,native=op)[0][:,-1].copy() for batch in np.split(x,4)])
    info=earlier(size)['base']
    check(digest(x)==info['requests'] and digest(h)==info['keys'] and digest(model.head)==info['head'],
          'native key replay')
    with (folder/(size+'.npz')).open('xb') as f:
        np.savez_compressed(f,keys=h,native=json.dumps(op.report,sort_keys=True))
    print(size,op.report['pairs'],digest(h),flush=True)


def load(size,folder):
    with np.load(folder/(size+'.npz'),allow_pickle=False) as a:
        h=a['keys']
        report=json.loads(str(a['native']))
    check(digest(h)==earlier(size)['base']['keys'],'hidden identity')
    return split(h),report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    ap.add_argument('sizes',nargs='*')
    args=ap.parse_args()
    args.folder.mkdir(exist_ok=True)
    for s in args.sizes or ARTIFACTS:
        encode(s,args.folder)
