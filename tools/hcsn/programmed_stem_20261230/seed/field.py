"""Recompute the writer from authored exercises, then enforce the frozen scope."""
import json,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'table_writer'
sys.path.insert(0,str(P))
from roles import Reader,identity,N,need
from author import write
from decide import choose


def proposal():
    plan=write()
    raw=(json.dumps(plan,sort_keys=True,indent=1)+'\n').encode()
    need(sha256(raw).hexdigest()=='5c6b4fefb5c691aeddef1b46207de334f975c5c3d3c4f7e1e4ef0c5f5384b80d')
    panel=choose()
    need(panel==json.loads((P/'SELECTION.json').read_bytes()))
    result=np.zeros((N,6),dtype='i1')
    for i in panel['options']['zero_any_loss']['best']['active']:
        step=plan['edits'][i]
        result[step['row']]=step['coefficients']
    need(np.count_nonzero(result)==1 and result[2,2]==4)
    return result
