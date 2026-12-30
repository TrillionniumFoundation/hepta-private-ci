"""Check all local records and optionally recompute from the two independently downloaded source files."""
import argparse,tempfile
from audit import audit
from develop import develop
from evaluate import evaluate
from protocol import *
def verify(eia,noaa):
    locked()
    for file in ('MANIFEST.json','FROZEN.json'):
        for n,h in read(ROOT/file).items():assert digest((ROOT/n).read_bytes())==h
    assert pack(audit())==(ROOT/'AUDIT.json').read_bytes()
    print('Recomputed literal paths and independent optima',flush=True)
    if eia is None and noaa is None:return
    assert eia and noaa
    assert digest(noaa.read_bytes())==read(ROOT/'TRANSFER.json')['source']['sha256']
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        t=Path(tmp)
        develop(eia,t)
        evaluate(noaa,t)
        for p in t.iterdir():assert p.read_bytes()==(ROOT/p.name).read_bytes(),p.name
    print('Development, weight generations and transfer scores exactly matched',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--eia',type=Path)
    p.add_argument('--noaa',type=Path)
    args=p.parse_args()
    verify(args.eia,args.noaa)
