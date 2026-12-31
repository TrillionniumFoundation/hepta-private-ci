"""Independent dispatch from the frozen unlabelled input. No prediction or solution access."""
import os
for env in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[env]='1'
from pathlib import Path
from collections import Counter
from fractions import Fraction
import json,sys,tempfile
from physical import F,ROOT,FractionCell,KINDS,sha
from validate import bind,semantic,refined,composition
from split import pack
import old,roles

ARMS=('parent','early','revised','main','single','no_secondary','no_mask','direct')
MODES=('integer','terminal','rational','unrestricted')


def programs(raw,parser,arm):
    if arm=='parent':plan,key=old.old(raw,parser),'parent'
    elif arm=='early':plan,key=semantic.extract(raw),'first'
    elif arm=='revised':plan,key=refined.refine(raw),'revised'
    else:plan,key=composition.shared(raw,parser,arm!='no_secondary'),'final'
    code=[(int(i),int(j)&~32 if arm=='no_mask' else int(j),a,b) for i,j,a,b in plan.events]
    if arm=='single' and len(code)>1:code=[]
    for k,(r,j,a,b) in enumerate(code):
        assert 0<=a<len(plan.values)+k and 0<=b<len(plan.values)+k and 0<=r<11 and 0<=j<128
    return plan,key,code


def needs_integer(arm,row,col):
    if arm=='parent':return True
    if arm=='early':return False
    return (row==7 and not col&32) or (row==9 and col==12)


def math_check(op,x,y):
    left,right=Fraction(x),Fraction(y)
    if op=='add':return left+right
    if op=='diff':return abs(left-right)
    if op=='mul':return left*right
    if op=='div':return max(left,right)/min(left,right) if left and right else None
    raise ValueError("unexpected action")


def within_finite(f):
    if f is None:return None
    n=10**63*f
    if n.denominator!=1:return None
    raw=str(n.numerator).zfill(64)
    answer=(raw[:-63]+'.'+raw[-63:]).rstrip('0').rstrip('.')
    return answer if len(answer.replace('.',''))<=64 else None


def finite(p,code,arm,reader,ids):
    data=list(p.values)
    visits=[];values=[]
    answer=None
    status='no_program'
    for row,col,i,j in code:
        x,y=data[i],data[j]
        op,z,status=reader.forward(row,col,x,y)
        assert op==KINDS[ids[row,col]]
        if arm=='direct':assert op==composition.finalrule(row,col)
        visits.append([row,col,op])
        if op!='stop':assert z==within_finite(math_check(op,x,y))
        if z is None:break
        if needs_integer(arm,row,col) and '.' in z:
            status='whole_required'
            break
        values.append(z)
        data.append(z)
    else:
        if code:answer=data[-1]
    return [answer,p.name,visits],status,values


def exact(p,code,arm,ids,cell):
    # One maximal trace per plan. Other policies use only the prefix before their own first veto.
    data=list(p.values)
    trace=[]
    for row,col,i,j in code:
        op=KINDS[ids[row,col]]
        if op=='stop':
            trace.append((None,None,'stop',False))
            break
        x,y=data[i],data[j]
        action=op
        if op=='div':
            direction=cell.run('sub',x,y)
            assert direction is not None
            if direction.startswith('-'):action='rdiv'
        z=cell.run(action,x,y)
        status=cell.last_status
        truth=math_check(op,x,y)
        assert z==(None if truth is None else str(truth))
        if z is None:
            trace.append((None,None,status,False))
            break
        finite_display=cell.as_decimal(z)
        assert finite_display==within_finite(truth)
        trace.append((z,finite_display,status,needs_integer(arm,row,col)))
        data.append(z)
    return trace


def apply(trace,mode):
    if not trace:return None,'no_program',0
    for i,(z,display,status,whole) in enumerate(trace,1):
        if z is None:return None,status,i
        if '/' in z:
            if mode=='integer':return None,'noninteger',i
            if mode!='unrestricted' and whole:return None,'whole_required',i
        if mode=='finite_audit' and display is None:return None,'no_display',i
    if mode in ('terminal','finite_audit') and display is None:return None,'no_display',i
    return z,'ok',i


def replay(texts,parser,arm,reader,ids,cell):
    reader.reset()
    facts=Counter()
    stream=[];other={k:[] for k in MODES};receipts=[];codes=[]
    outcomes=Counter();multi=Counter();reasons={k:Counter() for k in MODES}
    for s in texts:
        p,key,code=programs(s,parser,arm)
        line,status,accepted=finite(p,code,arm,reader,ids)
        trace=exact(p,code,arm,ids,cell)
        compare,why,used=apply(trace,'finite_audit')
        assert (compare is None)==(line[0] is None)
        assert compare is None or Fraction(compare)==Fraction(line[0])
        assert used==len(line[2])
        assert status==why or status in ('capacity','remainder') and why in ('no_display','whole_required')
        for q,(v,_,_,_) in zip(accepted,trace):
            assert v is not None and Fraction(v)==Fraction(q)
        for mode in MODES:
            alt,flag,n=apply(trace,mode)
            other[mode].append(alt)
            reasons[mode][flag]+=1
        outcomes[status]+=1
        facts['programs']+=int(bool(code))
        facts['planned_events']+=len(code)
        facts['executed_events']+=len(line[2])
        facts['emitted']+=int(line[0] is not None)
        facts['exact_events_including_relaxed']+=len(trace)
        if len(code)>1:
            multi[status]+=1
            facts['multi_planned']+=1
            facts['multi_two_or_more_readouts']+=int(len(line[2])>1)
            facts['multi_emitted']+=int(line[0] is not None)
            facts['multi_original_nodes']+=len(line[2])
            facts['multi_exact_nodes_including_relaxed']+=len(trace)
            facts['multi_fraction_intermediate']+=int(any('/' in (x[0] or '') for x in trace[:len(code)-1]))
            facts['multi_nondisplayable_intermediate']+=int(any(x[0] and not x[1] for x in trace[:len(code)-1]))
        codes.append((p.values,code,accepted,trace))
        stream.append(line)
        receipts.append([len(code),status])
    assert reader.calls==facts['executed_events']
    summary=dict(facts=facts,finite=outcomes,multi=multi,candidates=reasons,frame=reader.stats(),
                 events=sha(pack(stream)),numeric_trace=sha(pack(codes)),
                 candidate_streams={k:sha(pack(v)) for k,v in other.items()})
    payload=dict(events=stream,receipts=receipts,alternatives=other)
    return summary,payload


def run(work,output):
    inp=(work/'frames/input').read_bytes()
    spec=json.loads((F/'INPUTS.json').read_bytes())
    assert sha(inp)==spec['input']
    texts=json.loads(inp)
    assert len(texts)==spec['n'] and all(type(t) is str and len(t)<=20000 for t in texts)
    with tempfile.TemporaryDirectory() as folder:
        readers,ids,model=bind(work,Path(folder))
    summaries={};streams={}
    original=roles._native_lerp
    try:
        roles._native_lerp=lambda:readers['final'].machine.clock
        parser=roles.Roles()
    finally:
        roles._native_lerp=original
    with FractionCell(work/'deps',work/'tiers/1B') as cell:
        # Exact engine contains the same ten active source rows of all 18 numerical planes.
        import numpy as np
        q=np.frombuffer(readers['final'].payload,'<u4').reshape(23,11,128)
        assert sha(q[5:,:10].tobytes())==cell.identity['model']
        for arm in ARMS:
            stage={'early':'first','revised':'revised','parent':'parent'}.get(arm,'final')
            summaries[arm],streams[arm]=replay(texts,parser,arm,readers[stage],ids[stage],cell)
        assert streams['main']==streams['direct']
        assert cell.stats()['native']==0
        report=dict(input=sha(inp),size=len(texts),clock_calls=parser.calls,model=model,
            exact=dict(identity=cell.identity,stats=cell.stats()),arms=summaries)
    packed=pack(dict(arms=streams,input=sha(inp)))
    with output.open('xb') as destination:destination.write(packed)
    report['sealed']=sha(packed)
    report['source']={k:sha((ROOT/k).read_bytes()) for k in
        ('PLAN_ZH.md','physical.py','validate.py','infer.py','score.py')}
    print(json.dumps(report,indent=1,sort_keys=True))


if __name__=='__main__':
    if not __debug__:raise RuntimeError("checks required")
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
