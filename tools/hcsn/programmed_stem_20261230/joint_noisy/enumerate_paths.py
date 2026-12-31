"""Check all threshold leaves and all one-flip diagnostics; multi-flip is out of contract."""
import sys,json
from pathlib import Path
from collections import Counter
from itertools import combinations
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from robust import Robust,evolve,extend,Program,COUNT
from field import compile_base,START

def verify(p):
    counts=Counter();pairs=Counter()
    steps=0
    for d in range(16):
        for flip in [()]+[(f,) for f in range(8)]+list(combinations(range(8),2)):
            c=d
            q=p
            path=[]
            for i in range(8):
                req=q.ask(c)
                if req is None:break
                b=(d>=req.age)!=(i in flip)
                q=evolve(q,[(req,b)])
                path.append((req.age,b))
                j=q.index(c)
                if len(flip)<=1:assert j%16<=d<=j//16
                steps+=1
            assert q.ask(c) is None
            k=q.index(c)%16
            if len(flip)<=1:
                assert k==d
                if not flip or flip[0]<len(path):counts[len(path)]+=1
            elif flip[-1]<len(path):pairs['correct' if k==d else 'higher' if k>d else 'lower']+=1
    return dict(valid=dict(counts),doubleError=dict(pairs),transitions=steps)
def certify(nodes):
    # Explore every Boolean path from node zero. Enumerate all possible deadlines independently.
    todo=[(0,[])];reach=set();hist=Counter()
    while todo:
        i,path=todo.pop()
        z,o,k,no,yes,r=nodes[i]
        reach.add(i)
        assert len(path)==8-r
        possible=[0,0]
        for d in range(16):
            diff=sum((d>=q)!=b for q,b in path)
            if diff<=1:possible[diff]|=1<<d
        assert possible==[z,o]
        if k:
            assert 1<=k<=15 and 0<=no<len(nodes) and 0<=yes<len(nodes)
            todo.extend([(no,path+[(k,False)]),(yes,path+[(k,True)])])
        else:
            assert (z|o).bit_count()==1
            hist[len(path)]+=1
    assert len(reach)==len(nodes)
    return dict(nodes=len(reach),leaves=dict(hist))
if __name__=='__main__':
    from policy import build
    if not __debug__:raise RuntimeError
    p=Robust(extend(Program(compile_base(),0)),1)
    print(json.dumps(dict(ideal=certify(build()[1]),real=verify(p)),sort_keys=True,indent=1))
