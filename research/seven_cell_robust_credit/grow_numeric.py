"""HIA interpreter for split-and-refit programs. All operations are pure and bounded."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import sys

from deferred_check import wire
from hour_numeric import BAD,MAX
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest

PIN = "2244a2881468ca6a932bb37a1acfe78c91aa6843e9f0e58cad4b008094b2289f"
RULES = ((0,1),(1,32),(1,256),(1,2048),(2,256),(2,2048))
WIDTH = 10
STATES = 1<<WIDTH


def leaves(program):
    check(isinstance(program,list) and len(program)<=5)
    parts = [(0,0,0)]
    for edit in program:
        check(isinstance(edit,list) and len(edit)==4 and all(type(v)==int for v in edit))
        i,j,left,right = edit
        check(0<=i<len(parts) and 0<=j<WIDTH and
              0<=left<len(RULES) and 0<=right<len(RULES))
        mask,want,_ = parts[i]
        flag = 1<<j
        check(mask&flag==0)
        parts[i:i+1] = [(mask|flag,want,left),(mask|flag,want|flag,right)]
    return parts


def traverse(program,state):
    # Independent operational semantics, without checking a mask/value list.
    check(0<=state<STATES)
    pos,rule = 0,0
    for i,j,lo,hi in program:
        if pos>i:
            pos += 1
        elif pos==i:
            b = (state>>j)&1
            rule = (lo,hi)[b]
            pos += b
    return pos,rule


def direct(args):
    base,y,r,n,a,k = args
    if not (base<=MAX and y<=MAX*n and r<=MAX*n and n<=3000 and 1<=a<=2048 and k<=2):
        return BAD
    if k==0:
        return base
    step = (y-(r if k==1 else base*n))//(n+a)
    return max(0,min(MAX,base+step))


class Machine:
    def __init__(self,folder):
        self.fds = []
        self.calls = Counter()
        try:
            self.f = mapped(folder,PIN,"grow",self.fds)
            check(set(self.f)=={"matches","correct"})
        except Exception:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def call(self,name,*args):
        check(all(type(v)==int and 0<=v<=BAD for v in args))
        y = self.f[name](*args)
        self.calls[name] += 1
        if name=="matches":
            s,m,v = args
            req = int(s&m==v) if max(s,m)<STATES and v&m==v else BAD
        else:
            req = direct(args)
        check(y==req)
        return y

    def compile(self,program):
        blocks = leaves(program)
        code = []
        for state in range(STATES):
            matches = [i for i,(m,v,_) in enumerate(blocks) if self.call("matches",state,m,v)==1]
            check(len(matches)==1)
            pos = matches[0]
            check((pos,blocks[pos][2])==traverse(program,state))
            code.append(pos)
        return code,[v[2] for v in blocks]

    def adjust(self,base,stats,rule):
        k,a = RULES[rule]
        n,s,d = stats[:3]
        out = self.call("correct",base,d,s,n,a,k)
        check(out!=BAD)
        return out


def checked(folder):
    api = Machine(folder)
    try:
        valid = Counter()
        for name,grid in (
            ("matches",[[0,1,2,512,1023,1024,BAD]]*3),
            ("correct",[[0,1,MAX-1,MAX,MAX+1,BAD],
                        [0,1,MAX,MAX*3000,MAX*3000+1,BAD],
                        [0,1,MAX,MAX*3000,MAX*3000+1,BAD],
                        [0,1,3000,3001,BAD],[0,1,32,2048,2049,BAD],[0,1,2,3,BAD]])):
            for point in product(*grid):
                valid[name+("_illegal" if api.call(name,*point)==BAD else "_legal")] += 1
        prog = []
        markers = []
        for step in [None,[0,0,3,4],[1,6,0,2],[0,8,1,0],[2,4,3,5],[4,1,5,4]]:
            if step:
                prog.append(step)
            code,model = api.compile(prog)
            markers.append(digest(wire([code,model])))
            check(set(code)==set(range(len(prog)+1)))
        bad = 0
        for seq in [[[0,0,2,6]],[[1,0,0,0]],[[0,10,0,0]],[[0,-1,0,0]],[[0,1,0,1],[0,1,0,1]],
                    [[0,0,1,False]],[[0,0,0]],prog+[[0,4,0,0]]]:
            try:
                leaves(seq)
            except ValueError:
                bad += 1
            else:
                raise ValueError("invalid instruction")
        return dict(kernel=PIN,edges=valid,programs=markers,rejected=bad,states=STATES,native=api.calls)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(checked(Path(sys.argv[1])),sort_keys=True,indent=2))
