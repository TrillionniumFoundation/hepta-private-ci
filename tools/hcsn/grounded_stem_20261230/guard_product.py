"""Disjoint weight edits versus joint trace semantics. No external actions."""
from collections import deque
from hashlib import sha256
from itertools import product
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard_graph import execute,require
from meta_source import SourceSet

def bind(root):
    package=root/'tools/hcsn/program_cell_20261231'
    pins={"numeric.py":"e3994c2d358685c922520b721c6e8ce4944f5a3501270920898fc8128d87bf52","compiler.py":"e036fc272c68fa2132035682318e7657186ed679fe2778d1a876a820ce08c9ee","repair.py":"2896a18a3289ca68c750150d29817328c67c166125e4eb022a84b320358a1f08"}
    for n,pin in pins.items():
        require(sha256((package/n).read_bytes()).hexdigest()==pin,n)
    require(not (package/'__init__.py').exists(),'use pinned three-file staging directory')
    sys.path.insert(0,str(package.parent))
    from program_cell_20261231 import numeric,compiler,repair
    for m in (numeric,compiler,repair):
        require(Path(m.__file__).resolve()==package/(m.__name__.split('.')[-1]+'.py'),'path')
    return numeric,compiler,repair

EVENTS=['stage','matched','clear','inspect']
def program():
    def rule(i,e,lits,write,outputs=()):
        return dict(id='row'+str(i),event=EVENTS[e],when=lits,set=write,emit=list(outputs))
    return dict(schema='hepta.program-cell.source.v1',state=['pending','seen'],events=EVENTS,
        outputs=['valid'],initial=[0,0],rules=[
          rule(0,0,{},dict(pending=True,seen=False)),
          rule(1,1,{},dict(pending=False,seen=True)),
          rule(2,2,{},dict(pending=False,seen=False)),
          rule(3,3,dict(seen=True,pending=False),{},['valid']),
          rule(4,3,dict(seen=True),{})])

def direct(s,e):
    # Reference for the parent, without the compiler.
    if e<3:return ((1,0),(0,1),(0,0))[e],(0,)
    return s,(int(s==(0,1)),)

def check_language(table):
    start=((0,0),False)
    paths={start:()}
    todo=deque([start])
    errors=[]
    while todo:
        state,current=todo.popleft()
        for e in range(4):
            new,y=table[state,e]
            label=(current and e==3)
            path=paths[state,current]+(e,)
            if int(label)!=y:errors.append(dict(trace=[EVENTS[t] for t in path],expected=int(label),observed=y))
            updated=(new,current if e==3 else e==1)
            if updated not in paths:
                paths[updated]=path
                todo.append(updated)
    return dict(product_states=len(paths),edges=4*len(paths),failures=errors,accepted=not errors)

def inspect(vm,w,numeric,parent):
    call,stats=execute(vm,w)
    table={}
    for s in product(range(2),repeat=2):
        for e in range(4):
            h=numeric.forward(w,s,e)
            if parent:require((h.state,h.output)==direct(s,e),'parent')
            result=call((*s,e))
            require(result==h.state+h.output+h.guards+h.active,'transition')
            table[s,e]=(result[:2],result[2])
    for i in range(3):
        for x in (-1,4 if i==2 else 2):
            v=[0,0,0]
            v[i]=x
            call(v,True)
    return dict(sha256=w.identity,parameters=w.parameter_count,vm=stats,language=check_language(table))

def run(root):
    numeric,compiler,m=bind(root)
    source=SourceSet(HERE.parents[2])
    vm=source.bind()
    base=compiler.compile_program(program()).weights
    A=m.Obligation((0,1),0,(1,1),(0,),'retain historical match indicator')
    B=m.Obligation((1,1),3,(1,1),(1,),'interpret an otherwise unreachable status')
    a=m.propose(base,[A],[0])
    b=m.propose(base,[B],[4])
    ab=m.merge_disjoint(base,[a,b])
    require(ab==m.merge_disjoint(base,[b,a]),'commutation')
    require(m.protected_columns_equal(base,ab,[1,2,3]),'protection')
    for op in [lambda:m.merge_disjoint(base,[a,a]),lambda:m.propose(base,[B],[0]),
               lambda:m.propose(base,[B,m.Obligation((1,1),3,(1,1),(0,),'conflict')],[4])]:
        try:op()
        except m.RepairRejected:pass
        else:raise ValueError('missing rejection')
    reports={}
    for key,w in [('base',base),('A',a.candidate),('B',b.candidate),('AB',ab)]:
        require(numeric.Weights.from_bytes(w.canonical_bytes())==w,'encoding')
        reports[key]=inspect(vm,w,numeric,key=='base')
    require([v['language']['accepted'] for v in reports.values()]==[True,True,True,False],'language')
    require(reports['AB']['language']['failures'][0]==dict(trace=['matched','stage','inspect'],
            expected=0,observed=1),'negative control')
    # Single-position inverse of B. Prefer A when retaining its extra state is desired.
    fix=m.propose(ab,[m.Obligation((1,1),3,(1,1),(0,),'invalidate after stage')],[4])
    require(fix.candidate==a.candidate and len(fix.changed_parameters)==1,'minimal repair')
    source.check()
    return dict(source=program(),parent=base.to_dict(),edits=[v.report() for v in [a,b,fix]],
                reports=reports,local_rejections=3,merge_accepted=False,repaired=fix.candidate.identity,
                external_actions=0,native_emitter=False)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
