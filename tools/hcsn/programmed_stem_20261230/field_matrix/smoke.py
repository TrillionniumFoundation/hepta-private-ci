"""Finite graph, temporal control, rollback and domain tests. No film input."""
from pathlib import Path
import sys,json
from itertools import product
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from matrix import *
from theta import SessionTheta,verify,W,SEP,PRIOR

def reject(f,*xs):
    try:f(*xs)
    except ValueError:return
    raise AssertionError('unexpected acceptance')

def truth(m,root,plan):
    # A separate dense 3x3 binary relation oracle.
    active=(root,)
    stages=[]
    for r in plan:
        z=[]
        for j in range(1,4):
            if j==root:continue
            if any((m>>((i-1)*3+j-1 if r==1 else (j-1)*3+i-1))&1 for i in active):z.append(j)
        active=tuple(z)
        stages.append(active)
    return stages

def exhaustive(base,timed):
    counts=Counter()
    for m in range(1<<9):
        g=Matrix.compile(3,[(j//3+1,1,j%3+1) for j in range(9) if m>>j&1])
        plain=Session(base,g)
        gates=[SessionTheta(timed,g,k) for k in range(4)]
        for r in (1,2,3):
            for n in range(1,4):
                for p in product((1,11),repeat=n):
                    path=truth(m,r,p)
                    end=path[-1]
                    expected=sum(W[i]*sum(x in path[j-i] for x in step)
                              for j,step in enumerate(path) for i in range(j+1))
                    total=sum(map(len,path))
                    seen=tuple(x for x in end if any(x in row for row in path[:-1])) if n==3 else ()
                    novel=tuple(x for x in end if x not in seen)
                    assert plain.lookup(r,p)==end and plain.trace()[0][:n]==tuple(map(len,path))
                    assert gates[0].lookup(r,p)==end
                    assert gates[1].lookup(r,p)==(seen if n==3 else end)
                    assert gates[2].lookup(r,p)==novel
                    assert not gates[3].lookup(r,p)
                    for gate in gates[:3]:assert gate.summary()==(expected,total,len(seen))
                    counts['programs']+=1
                    counts['nonempty']+=bool(end)
                    counts['repeat']+=bool(seen)
                    counts['split_both']+=bool(seen and novel)
    return dict(graphs=512,**counts,native_calls=counts['programs']*5)

def boundaries(fn,clock):
    g=Matrix.compile(4,[(1,1,3),(2,1,3),(2,1,4),(1,1,3)])
    assert Matrix.compile(4,[(2,1,4),(2,1,3),(1,1,3)]).fingerprint==g.fingerprint
    s=Session(fn,g)
    assert s.lookup(1,(1,11,1))==(3,4)
    assert s.lookup(3,(11,))==(1,2)
    assert s.lookup(None,())==()
    # Without root exclusion at hop two the path 1->3->1 contributes a spurious final value.
    h=Matrix.compile(5,[(1,1,3),(2,1,3),(1,2,4),(2,2,5)])
    assert Session(fn,h).lookup(1,(1,11,2))==(5,)
    # Removing one witness cannot retract a terminal supported by another.
    fork=Matrix.compile(5,[(1,1,2),(1,1,3),(2,2,4),(3,2,4),(3,2,5)])
    stack=Stack(fork)
    trace=[]
    before=stack.active
    first,changed=stack.edit(before,[(2,2,4)],[])
    assert len(changed)==2
    second,_=stack.edit(first,[(3,2,4)],[])
    reject(stack.edit,first,[],[(2,2,4)])
    reject(stack.undo,before)
    restore1=stack.undo(second)
    restore2=stack.undo(restore1)
    reject(stack.undo,restore2)
    reject(stack.edit,before,[],[(2,2,4)])
    for v in (before,first,second,restore1,restore2):
        f=Session(fn,v.matrix)
        trace.append((v.serial,len(f.lookup(1,(1,2))),len(f.lookup(4,(12,)))))
    assert trace==[(0,2,2),(1,2,1),(2,1,0),(3,2,1),(4,2,2)]
    assert restore2.matrix is fork
    for invalid in ((0,(1,)),(5,(1,)),(1,(10,)),(1,(1,2,3,4)),(True,(1,))):reject(s.lookup,*invalid)
    for invalid in ([(1,10,2)],[(0,1,1)],[(1,1,6)]):reject(Matrix.compile,5,invalid)
    reject(fork.patch,[(3,2,5)],[(3,2,5)])
    reject(Matrix.compile,MAX+1,[])
    for param in ((0,1),(5,1),(1,31),(1,32),(1,1+(1<<10)),(1,1<<15)):
        assert fn(*s.arguments,*param)==1
    # ABI calls use actual live allocations. Pass invalid domain values only.
    for at in [1,3,5,7]:
        args=list(s.arguments)
        args[at]-=1
        assert fn(*args,1,1)==1
    assert s.lookup(1,(1,11,1))==(3,4)
    modes=[SessionTheta(clock,g,k) for k in range(4)]
    result=[m.lookup(1,(1,11,1)) for m in modes]
    assert result==[(3,4),(3,),(4,),()]
    reject(SessionTheta,clock,g,5)
    modes[0].work[12]=5
    assert clock(*modes[0].arguments,1,1)==1
    full=Matrix.compile(MAX,((1,4,k) for k in range(1,MAX+1)))
    largest=Session(fn,full)
    top=largest.lookup(1,(4,))
    assert top==tuple(range(2,MAX+1)) and not largest.lookup(MAX,(4,))
    return dict(maximum=len(top),edit_trace=trace,profile_demo=list(map(len,result)),invalid_abi_or_program=11,
                duplicate_witness=True,restored=True,bad_versions=4,invalid_host=11)
def run(deps):
    f,r=build(deps)
    g,u=build(deps,True)
    print(json.dumps(dict(build=r,timed=u,closed=exhaustive(f,g),checks=boundaries(f,g),theta=verify()),
                     sort_keys=True,separators=(',',':')))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(Path(sys.argv[1]).resolve())
