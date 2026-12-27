"""Public closed-loop E6 experiments, isolated from previous receipts."""
from pathlib import Path
import sys
OUT=Path(__file__).resolve().parent
PRIOR=OUT.parent/'e6_contingent_cover'
sys.path.insert(0,str(PRIOR))
from pool import (np,F,tag,serial,singleton,search,clock,run,Counter,addition,
                  worlds,known,digest,incidents,check,Game,retime,CTX,json,encoded,
                  CLEAN,MODEL)
from cascade import M,integer,round_prob,linprog,OptimizeWarning,warnings
from ordered import Ordered
from matrix import Constraints
from witness import verify_positive,verify_negative
from screen import two,signature
from confirm import new_panel,accept,envelope
from revisit import Limited,solve_limited,fit
from residual import update
from mix import Union,measure
from functools import lru_cache

def record(file,data,mode):
    content=(json.dumps(data,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    assert len(content)<85000,(file,len(content))
    if mode=='verify':
        assert (OUT/file).read_bytes()==content,file
    elif mode!='dev':
        with (OUT/file).open('xb') as f:
            f.write(content)
    return tag(data)

def read(file):
    return json.loads((OUT/file).read_text())

def loaded():
    assert tag(envelope())==digest(PRIOR/'next_frozen.json')
    assert digest(PRIOR/'next_plans.json')=='d49dadee5daf5522c64d6123e746de4f58192667b3b812a66f212e4fb8adb06e'
    return dict(env=tag(envelope()),plans=digest(PRIOR/'next_plans.json'))

def hypotheses():
    from edits import OWN
    return OWN

def auditor():
    from experiment import E6 as archive
    return addition.context.load_independent(addition.codec.decode(archive)['nominal_raw'],31)
