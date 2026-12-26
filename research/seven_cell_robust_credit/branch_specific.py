"""Compare preservation and substitution at each node with complete finite model search."""
from itertools import product
import json
from pathlib import Path
from random import Random
import sys
import numpy as np
from branching import Program
from branch_parent import Alternatives
from sense_prepare import HERE,check,digest


def enumerate_rules(states,k):
    for j in range(k):
        yield (j,)*states,0,int(j!=0)
    if states>1:
        for (a,i,u),(b,j,v) in product(enumerate_rules(states//2,k),repeat=2):
            yield a+b,1+i+j,u+v


def check_width(api,width):
    items = list(enumerate_rules(4,width+1))
    choices = np.array([a for a,_,_ in items],dtype=np.int64)
    splits = np.array([b for _,b,_ in items],dtype=np.int64)
    switched = np.array([c for _,_,c in items],dtype=np.int64)
    rng = Random(362982+width)
    keys = list(product(range(2),repeat=2))
    tests = negative = 0
    def present():
        i = rng.randrange(4)
        bits = 2+4*rng.randrange(64)
        b = rng.randrange(2)
        return (keys[i],bits,b),np.where(choices[:,i]==0,b,(bits>>np.maximum(0,choices[:,i]-1))&1)
    for cost,penalty,j in product((0,1088),(0,1088,2176),range(20)):
        tree = Alternatives(api,2,cost,penalty,width==8)
        history = -cost*splits-penalty*switched
        for q in range(35):
            path,acts = present()
            g = -1088 if j==0 else rng.randint(-1088,960)
            history += g*acts
            tree.add(path,g)
            check(tree.v[()]==int(history.max()),"optimal pruned history")
            negative += int(tree.v[()]<0)
        query,y = present()
        last,z = present()
        for h in (-1088,-100,-64,0,960):
            state = history+h*z
            exact = tuple(int(np.max(state[y==k])) for k in (0,1))
            tree.add(last,h)
            check(tree.scores(query)==exact,"forced pruned search")
            tree.add(last,-h)
            check(tree.v[()]==int(history.max()),"rollback")
            tests += 1
    check(negative>0,"negative parent cases")
    return dict(rules=len(items),negative=negative,forced=tests)


if __name__=="__main__":
    p = Program(Path(sys.argv[1]))
    try:
        out = dict(code=digest(Path(__file__)),library=digest(HERE/"branch_parent.py"),
                   keep=check_width(p,2),full=check_width(p,8))
        print(json.dumps(out,indent=2,sort_keys=True))
    finally:
        p.close()
