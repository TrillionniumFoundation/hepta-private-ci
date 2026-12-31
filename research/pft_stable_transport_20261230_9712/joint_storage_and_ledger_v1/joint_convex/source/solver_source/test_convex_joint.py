"""Synthetic controls: independent vector values plus legacy full enumeration."""
from fractions import Fraction as F
import copy,json,random,sys,time
from pathlib import Path
import convex_joint as new
import frozen_scalar as old

records=[]
def gram(vectors):return [[sum((x*y for x,y in zip(a,b)),F(0)) for b in vectors] for a in vectors]
def direct(vectors,w,columns,u):
    a0,a1,v=vectors;c=sum((x*x for x in w),F(0));vv=sum((x*x for x in v),F(0))
    a=[x+u*y for x,y in zip(a0,a1)];q=sum((x*y for x,y in zip(a,v)),F(0))
    k=[max([F(0)]+[x+y*u for x,y in lines]+([-wj*q/vv] if vv else [])) for wj,lines in zip(w,columns)]
    return sum(((a[i]*w[j]+v[i]*k[j])**2 for i in range(len(a)) for j in range(len(w))),F(0))+c*(1/u-1)**2
def run(name,vectors,w,columns,umin=None,minimum=None,point=None,legacy=False):
    before=copy.deepcopy((vectors,w,columns));g=gram(vectors);tr={}
    entry=dict(name=name,status='running',trace=tr);records.append(entry)
    answer=new.solve(g,w,columns,umin,trace=tr)
    assert before==(vectors,w,columns) and tr['completed']
    assert answer['global_lower']<=answer['global_upper']
    assert direct(vectors,w,columns,answer['u'])==answer['global_upper']
    assert answer['work']['segments_completed']==1
    if minimum is not None:assert answer['global_lower']<=minimum<=answer['global_upper']
    if point is not None:assert answer['u']==point
    checked=0
    for i in range(1,65):
        u=F(i,64)
        if answer['domain']['u_min']<=u:
            assert answer['global_lower']<=direct(vectors,w,columns,u)
            checked+=1
    entry['independent_vector_grid_values']=checked
    if legacy:
        expanded=[]
        for wj,col in zip(w,columns):
            ell=[(-wj*g[0][2]/g[2][2],-wj*g[1][2]/g[2][2])] if g[2][2] else []
            expanded.append(list(col)+ell)
        lt={};ref=old.solve(g,w,expanded,answer['domain']['u_min'],trace=lt)
        assert max(answer['global_lower'],ref['global_lower'])<=min(answer['global_upper'],ref['global_upper'])
        entry['legacy_trace']=lt;entry['legacy_result']=ref
    entry.update(status='passed',result=answer)
    return answer

def reject(name,args,kind=Exception,kwargs=None):
    tr={};entry=dict(name=name,status='running',trace=tr);records.append(entry)
    try:new.solve(*args,trace=tr,**(kwargs or {}))
    except kind as exc:
        assert tr['status']=='failed' and not tr['completed']
        entry.update(status='expected_rejection',error_type=type(exc).__name__)
        return tr
    raise AssertionError('expected rejection missing: '+name)

def main(out):
    started,cpu=time.perf_counter(),time.process_time()
    q=lambda x:F(x)
    run('head_only_zero_v',[[q(0)],[q(0)],[q(0)]],[q(1)],[[]],minimum=q(0),point=q(1),legacy=True)
    vec=[[q(1)],[q(2)],[q(0)]]
    run('known_half_root_exact',vec,[q(1)],[[(q(7),q(3))]],F(1,3),q(5),F(1,2),True)
    run('known_half_root_non_dyadic_bracket',vec,[q(1)],[[]],minimum=q(5),legacy=True)
    left=F(3,4)
    run('left_endpoint',vec,[q(1)],[[]],left,direct(vec,[q(1)],[[]],left),left,True)
    run('singleton',vec,[q(1)],[[]],q(1),q(9),q(1),True)
    run('strict_kink',[[q(0)],[q(0)],[q(1)]],[q(1)],[[(q(1),q(0)),(F(-3,2),q(5))]],minimum=q(2),point=F(1,2),legacy=True)
    run('old_selector_nonconvex',[[q(-1)],[q(-4)],[q(1)]],[q(1)],[[(q(-6),q(12))]],legacy=True)
    run('non_dyadic_energy_line',[[q(-1)],[q(0)],[q(3)]],[q(1)],[[]],minimum=q(0),point=q(1),legacy=True)
    run('simultaneous_columns_zero_w',[[q(0)],[q(0)],[q(1)]],[q(1),q(0)],
        [[(q(1),q(0)),(F(-3,2),q(5))],[(q(-1),q(2))]],minimum=q(2),point=F(1,2),legacy=True)
    for seed in range(12):
        rng=random.Random(77100+seed)
        draw=lambda:F(rng.randint(-3,3),rng.randint(1,5))
        vectors=[[draw() for _ in range(2)] for _ in range(3)]
        w=[draw(),draw()]
        if not any(w):w[0]=q(1)
        cols=[[(draw(),draw()) for _ in range(3)] for _ in w]
        run('seed_'+str(seed),vectors,w,cols,legacy=True)
    g=gram([[q(0)],[q(0)],[q(1)]])
    bad=copy.deepcopy(g);bad[2][2]=q(-1)
    reject('negative_PSD',(bad,[q(1)],[[]]),ValueError)
    bad=copy.deepcopy(g);bad[0][0]=0.0
    reject('non_Fraction',(bad,[q(1)],[[]]),ValueError)
    reject('zero_head',(g,[q(0)],[[]]),ValueError)
    reject('c_mismatch',(g,[q(1)],[[]]),ValueError,{'c':q(2)})
    tr=reject('expanded_line_cap',(g,[q(1)],[[(q(0),q(0))]*43]),old.LimitError)
    assert tr['work']['energy_lines_attempted']==1 and tr['work']['energy_lines_completed']==0
    reject('zero_domain',(g,[q(1)],[[]],q(0)),ValueError)
    tr=reject('intermediate_bit_cap',(g,[q(1)],[[(F(1,2**8191),q(0))]]),old.LimitError)
    assert tr['work']['maximum_fraction_bits_observed']>old.MAX_BITS
    assert tr['work']['fraction_arithmetic_calls']>tr['work']['fraction_arithmetic_completed']
    preserved={'original':True};before=copy.deepcopy(preserved)
    try:new.solve(g,[q(1)],[[]],trace=preserved)
    except ValueError:
        assert preserved==before
        records.append(dict(name='nonempty_trace_preserved',status='expected_rejection',original_dict_preserved=True))
    else:raise AssertionError('nonempty trace accepted')
    return dict(status='passed',records=records,control_cases=len(records),
        success_cases=sum(x['status']=='passed' for x in records),
        expected_rejections=sum(x['status']=='expected_rejection' for x in records),
        math_only=True,actual_npz_reads=0,actual_model_forwards=0,
        actual_candidate_constructions=0,actual_problem_solves=0,
        wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu)

def encode(value):
    if type(value) is F:return dict(numerator_hex=hex(value.numerator),denominator_hex=hex(value.denominator))
    if type(value) is dict:return {k:encode(v) for k,v in value.items()}
    if type(value) in (list,tuple):return [encode(x) for x in value]
    return value

if __name__=='__main__':
    try:result=main(sys.argv[1])
    except BaseException as exc:
        result=dict(status='failed',error_type=type(exc).__name__,error=str(exc),records=records)
        Path(sys.argv[1]).write_text(json.dumps(encode(result),indent=2,sort_keys=True)+'\n')
        raise
    Path(sys.argv[1]).write_text(json.dumps(encode(result),indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='records'}))
