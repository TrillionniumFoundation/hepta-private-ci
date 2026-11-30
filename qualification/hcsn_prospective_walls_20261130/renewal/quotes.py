"""Read SHA-pinned published financial code and reprice the two contract endpoints."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

def extract(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!='fa4dc01ed6adfd9946abba3eb2b989ae0ee46943c92f1584df605e66890c96f5':
        raise ValueError('incorrect finance archive')
    sys.path.insert(0,str(path.resolve())+'/stage/hepta_spiking')
    from pricing import Contract,Prices
    import math
    cfg=Contract();base=Prices(cfg)
    def quote(p):
        z=Prices(replace(cfg,principal=p*cfg.principal))
        return [z.boundary,z.equity(.2),z.boundary/z.gamma*math.exp(-z.gamma*.2)]
    lo,hi=quote(.72),quote(1.28)
    err=max(abs(a-(b+c)/2) for a,b,c in zip(quote(1),lo,hi))
    return dict(base_wall=base.boundary,sigma=cfg.sigma,low=lo,high=hi,middle_affine_max_error=err)

if __name__=='__main__':
    print(json.dumps(extract(Path(sys.argv[1])),indent=2))
