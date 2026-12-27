"""Public E6. Restrict file writes to this directory. Single BLAS worker."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PRIOR=ROOT/'e6_contingent_refine'
sys.path.insert(0,str(PRIOR))
from prior import (json,F,tag,serial,BASE,CTX,MODEL,BASE_WORDS,check,inputs,np,
                   baseline,retime,singleton,orbit,worlds,present,digest,E6,
                   MAX,MARGIN,RADIUS,CLEAN,encoded,sha256)
from actual import ExactHead
from retry import search,retry,UNIT,propose,addition
from study import panels
from time import process_time_ns as clock
from collections import Counter
from functools import lru_cache

@lru_cache(maxsize=1)
def instance():
    p=panels(False)['iid'][59]
    old,batch,bound=search(p,'full')
    assert len(batch)==10 and abs(float(bound)-.001635992322874569)<1.e-14
    return p,old,batch,bound

def record(name,obj,mode):
    raw=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if len(raw)>=85000:
        raise ValueError('size')
    if mode=='verify':
        assert (HERE/name).read_bytes()==raw,name
    elif mode!='dev':
        with (HERE/name).open('xb') as f:
            f.write(raw)
    return tag(obj)

if __name__=='__main__':
    p,old,batch,bound=instance()
    print(E6,tag(p),tag(serial(batch)),bound)
