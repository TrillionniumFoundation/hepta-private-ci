"""Freeze a two-event per-layer CPU scan. No driver, serving worker or label."""
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import sys

SIZES=('0.1B','0.5B','1B')
HERE=Path(__file__).resolve().parent

def records(repo,assets,size):
    repo=repo.resolve()
    sys.path.insert(0,str(repo/'tools/hcsn/int01_wide_20261229'))
    import long_local
    import long_inputs
    from build_peer import canonical,need,sha
    xy=long_inputs.inputs()[:2]
    alternates=[]
    def inspect(i,m,child,v,scores,readouts):
        now,other=(m,child) if i==0 else (child,m)
        assert readouts(now,v)[0]==scores
        alt,_=readouts(other,v)
        assert [k for k,(x,y) in enumerate(zip(scores,alt)) if x!=y]==[8]
        alternates.append(alt[8])
    with patch.object(long_local,'LENGTH',2),patch.object(long_local,'inputs',return_value=xy):
        scan=long_local.local(repo,assets,size,tile=32,observer=inspect)
    assert scan['owner'] is False and scan['independent_layer_scan']
    out=[]
    for j,(x,r,a) in enumerate(zip(xy,scan['records'],alternates,strict=True),1):
        assert (r['index'],r['generation'])==(1,j)
        prompt=canonical(dict(size=size,input_q24=x,weights=r['weights'],heads=r['heads'],generation=j)).decode()
        record=canonical(dict(size=size,alternate_q24=a,**r)).decode()
        out.append(dict(prompt='HCSN '+prompt,record=record))
    assert len(out)==2 and scan['records'][0]['after']==scan['records'][1]['before']
    return dict(size=size,inputs_sha256=sha(canonical(xy)),rows=out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    a=p.parse_args()
    print(json.dumps(records(a.repo,a.assets,a.size),sort_keys=True,indent=2))
