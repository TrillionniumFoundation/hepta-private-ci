"""Retest determinism of the proof witnesses and exact discrete observations, excluding timing."""
from pathlib import Path
import os,json,numpy as np
from hashlib import sha256
from proofs import HERE,summarize
from attention import summarize as attention
from measure import measure

def read(name):
    return json.loads((HERE/name).read_bytes())

def timing_free(a):
    for k in ['observed','mixed']:
        for name in ['steps','terminal_only','sets','undo','sink','max_repeated_cache_drift']:
            del a[k][name]
    a.pop('runtime')
    return a

def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:compare(a[k],b[k])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for x,y in zip(a,b,strict=True):compare(x,y)
    elif isinstance(a,float):assert abs(a-b)<1e-9
    else:assert a==b

if __name__=='__main__':
    compare(summarize(),read('PROOFS.json'))
    compare(attention(),read('ATTENTION.json'))
    compare(timing_free(measure()),timing_free(read('MEASURE.json')))
    print('proof, hand-filled attention, updates and reversals verified')
