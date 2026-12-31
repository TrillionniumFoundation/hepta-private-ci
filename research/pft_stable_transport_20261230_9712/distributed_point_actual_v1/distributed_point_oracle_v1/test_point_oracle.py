"""Synthetic independent vector/one-sided-quadratic and protocol qualification."""
from fractions import Fraction as F
import hashlib
import importlib
import json
from pathlib import Path
import resource
import sys
import time
import point_oracle as sut

ROOT=Path(__file__).resolve().parent
REF=ROOT.parent/'joint_convex_readonly_v1/solver_source'
CONTEXT='a'*64
COUNTS={}
TRACES=[]


def count(key):
    COUNTS[key]=COUNTS.get(key,0)+1


def gram(vectors):
    return tuple(tuple(sum((x*y for x,y in zip(a,b)),F(0)) for b in vectors) for a in vectors)


def columns(items):
    return tuple((i,F(w),tuple((F(a),F(b)) for a,b in lines)) for i,(w,lines) in enumerate(items))


MIXED_V=((F(1),F(-2)),(F(2),F(1)),(F(1),F(1)))
MIXED_C=columns([(-2,[(F(1,2),0),(0,1)]),(1,[(F(1,3),F(1,2)),(F(2,3),F(-1,2))]),(0,[(-1,2)])])
MIXED_O={'alpha':(0,2),'beta':(1,)}
SMOOTH_V=((F(0),F(0)),(F(1),F(0)),(F(0),F(1)))
SMOOTH_C=columns([(1,[])])
SMOOTH_O={'only':(0,)}


def prepare(vectors=MIXED_V,cols=MIXED_C,owners=MIXED_O,**kwargs):
    trace={};TRACES.append({'operation':'prepare/query','trace':trace})
    count('oracle_preparations_attempted')
    obj=sut.PointOracle(gram(vectors),cols,owners,CONTEXT,trace=trace,**kwargs)
    count('oracle_preparations_completed');return obj


def solve(vectors,cols,owners,**kwargs):
    trace={};TRACES.append({'operation':'new_solve','trace':trace})
    count('new_solver_calls_attempted')
    answer=sut.solve(gram(vectors),cols,owners,CONTEXT,trace=trace,**kwargs)
    count('new_solver_calls_completed');return answer


def vector_body(vectors,cols,u):
    count('independent_vector_body_attempted')
    a0,a1,v=vectors;g=sum((x*x for x in v),F(0))
    a=tuple(x+u*y for x,y in zip(a0,a1)); dot=sum((x*y for x,y in zip(a,v)),F(0))
    total=F(0)
    for _,w,lines in cols:
        k=max((F(0),-w*dot/g)+tuple(alpha+beta*u for alpha,beta in lines))
        z=tuple(w*x+k*y for x,y in zip(a,v))
        total+=sum((x*x for x in z),F(0))
        count('independent_kappa_coordinates')
    count('independent_vector_body_completed');return total


def vector_value(vectors,cols,u):
    c=sum((w*w for _,w,_ in cols),F(0))
    return vector_body(vectors,cols,u)+c*(1/u-1)**2


def one_sided(vectors,cols,u):
    """Three body samples per side: exact for local quadratic, independent of SUT derivatives."""
    a0,a1,v=vectors;g=sum((x*x for x in v),F(0))
    d0=sum((x*y for x,y in zip(a0,v)),F(0));d1=sum((x*y for x,y in zip(a1,v)),F(0))
    distances=[u]
    if u<1:distances.append(1-u)
    for _,w,lines in cols:
        lines=((F(0),F(0)),(-w*d0/g,-w*d1/g))+lines
        for i,(a,b) in enumerate(lines):
            for x,y in lines[i+1:]:
                if b!=y:
                    knot=(x-a)/(b-y)
                    if 0<=knot<=1 and knot!=u:distances.append(abs(knot-u))
    step=min(distances)/4
    f0=vector_body(vectors,cols,u)
    left=(3*f0-4*vector_body(vectors,cols,u-step)+vector_body(vectors,cols,u-2*step))/(2*step)
    right=None if u==1 else (-3*f0+4*vector_body(vectors,cols,u+step)-vector_body(vectors,cols,u+2*step))/(2*step)
    c=sum((w*w for _,w,_ in cols),F(0));head=2*c*(u-1)/u**3
    return left+head,None if right is None else right+head


def rejects(fn):
    try:fn()
    except (ValueError,ZeroDivisionError):return
    raise AssertionError('required rejection did not occur')


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()


def qrecord(q):
    q=F(q);return {'n':hex(q.numerator),'d':hex(q.denominator)}


def value_and_derivatives():
    p=prepare()
    for i,u in enumerate((F(1,4),F(1,2),F(3,4),F(1))):
        ans=p.query(u,i)
        assert ans['energy']==vector_value(MIXED_V,MIXED_C,u)
        assert (ans['left'],ans['right'])==one_sided(MIXED_V,MIXED_C,u)
    # At 1/2 the negative-w column's energy line ties two constraints: t=0.
    assert p.trace['work']['queries_completed']==4


def constraint_kink():
    c=columns([(1,[(1,-1),(0,1)])]);p=prepare(SMOOTH_V,c,SMOOTH_O)
    ans=p.query(F(1,2),0)
    assert ans['energy']==vector_value(SMOOTH_V,c,F(1,2))
    assert (ans['left'],ans['right'])==one_sided(SMOOTH_V,c,F(1,2))
    assert ans['right']-ans['left']==2


def endpoint_deletion():
    v=((F(0),F(1)),(F(1),F(0)),(F(0),F(1)))
    raw=prepare(v,columns([(1,[(-1,1)])]),SMOOTH_O)
    deleted=prepare(v,columns([(1,[])]),SMOOTH_O)
    a,b=raw.query(F(1),0),deleted.query(F(1),0)
    assert a==b and a['right'] is None and a['left']==2
    assert a['left']==one_sided(v,columns([(1,[(-1,1)])]),F(1))[0]


def exact_optima():
    zero=((F(0),F(0)),(F(0),F(0)),(F(1),F(0)))
    ans=solve(zero,SMOOTH_C,SMOOTH_O)
    assert ans['lower']==ans['upper']==0 and ans['best_u']==1 and ans['query_count']==1
    kink=((F(0),F(0)),(F(0),F(0)),(F(3),F(0)))
    c=columns([(1,[(F(1,2),0),(F(-1,10),F(11,10))])])
    ans=solve(kink,c,SMOOTH_O)
    assert ans['termination']=='subgradient_optimum' and ans['query_count']==2
    assert ans['best_u']==F(6,11) and ans['lower']==ans['upper']==F(53,18)


def cross_reference():
    expected={'convex_joint.py':'c6b4f0ec1d439e7569255a30e8c5eaf7ffb93f93c67378361684274bd8b76657',
              'frozen_scalar.py':'df2fd2127c6f87bbcaeabdda0aef0ea1859cc3db4f04d62ca0b3f58f117f60f9'}
    for name,sha in expected.items():assert hashlib.sha256((REF/name).read_bytes()).hexdigest()==sha
    sys.path.insert(0,str(REF));reference=importlib.import_module('convex_joint')
    for vectors,cols,owners in [(SMOOTH_V,SMOOTH_C,SMOOTH_O),(MIXED_V,MIXED_C,MIXED_O)]:
        answer=solve(vectors,cols,owners,max_rounds=24,target_gap=F(0))
        trace={};TRACES.append({'operation':'old_full_piece_reference','trace':trace})
        count('old_reference_calls_attempted')
        old=reference.solve(gram(vectors),tuple(x[1] for x in cols),tuple(x[2] for x in cols),trace=trace)
        count('old_reference_calls_completed')
        assert answer['lower']<=old['global_upper'] and old['global_lower']<=answer['upper']
        assert vector_value(vectors,cols,answer['best_u'])==answer['upper']
        assert old['domain']['full_positive_domain_covered']


def exhausted_budget():
    ans=solve(SMOOTH_V,SMOOTH_C,SMOOTH_O,max_rounds=0,target_gap=F(0))
    assert ans['termination']=='round_budget' and ans['target_gap_met'] is False
    assert ans['gap']>0 and ans['query_count']==1


def response_order():
    p=prepare();q=p.encode_query(F(2,3),7)
    replies=[p.worker_reply(w,q) for w in p.ownership]
    assert p.aggregate(q,replies)==p.aggregate(q,list(reversed(replies)))


def fault(mutator,u=F(1,2)):
    p=prepare();q=p.encode_query(u,2)
    replies=[p.worker_reply(w,q) for w in p.ownership]
    mutated=mutator(replies)
    rejects(lambda:p.aggregate(q,mutated))
    assert p.trace['status']=='failed'


def change(replies,key,value):
    out=list(replies);obj=json.loads(out[0]);obj[key]=value;out[0]=canonical(obj);return out


def duplicate_key(replies):
    out=list(replies)
    out[0]=b'{"context":"'+b'a'*64+b'",'+out[0][1:]
    return out


def arithmetic_cap():
    trace={}
    rejects(lambda:sut.PointOracle(gram(SMOOTH_V),SMOOTH_C,SMOOTH_O,CONTEXT,limits={'arithmetic':10},trace=trace))
    assert trace['status']=='failed' and trace['work']['arithmetic_attempted']==11
    assert trace['work']['arithmetic_completed']==10
    TRACES.append({'operation':'arithmetic_cap','trace':trace})


def bit_cap():
    trace={};bad=((F(2**8192),F(0),F(0)),(F(0),F(1),F(0)),(F(0),F(0),F(1)))
    rejects(lambda:sut.PointOracle(bad,SMOOTH_C,SMOOTH_O,CONTEXT,trace=trace))
    assert trace['work']['fraction_checks_attempted']==1 and trace['work'].get('fraction_checks_completed',0)==0
    TRACES.append({'operation':'fraction_bit_cap','trace':trace})


def response_cap():
    p=prepare(limits={'response_bytes':200});q=p.encode_query(F(1,2),0)
    rejects(lambda:p.worker_reply('alpha',q))
    assert p.trace['work']['response_serialized_bytes']>200
    assert p.trace['work'].get('response_payload_bytes',0)==0


def identities():
    result={}
    for p in [ROOT/'point_oracle.py',Path(__file__),REF/'convex_joint.py',REF/'frozen_scalar.py']:
        b=p.read_bytes();result[p.name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    return result


def main():
    start,cpu=time.monotonic(),time.process_time();before=identities();cases=[]
    tests=[('independent_vectors_and_local_quadratic_derivatives',value_and_derivatives),
        ('positive_coefficient_constraint_kink',constraint_kink),
        ('canonical_endpoint_only_line_deletion',endpoint_deletion),
        ('exact_endpoint_and_interior_optima',exact_optima),
        ('two_old_full_piece_cross_checks',cross_reference),
        ('round_budget_not_precision_claim',exhausted_budget),
        ('response_arrival_order',response_order),
        ('reject_missing_worker',lambda:fault(lambda r:r[:-1])),
        ('reject_duplicate_worker',lambda:fault(lambda r:[r[0],r[0]])),
        ('reject_unknown_worker',lambda:fault(lambda r:change(r,'worker','unknown'))),
        ('reject_context',lambda:fault(lambda r:change(r,'context','b'*64))),
        ('reject_round',lambda:fault(lambda r:change(r,'round',3))),
        ('reject_u',lambda:fault(lambda r:change(r,'u',qrecord(F(1,3))))),
        ('reject_endpoint_right',lambda:fault(lambda r:change(r,'right',qrecord(0)),F(1))),
        ('reject_interior_right_null',lambda:fault(lambda r:change(r,'right',None))),
        ('reject_negative_energy',lambda:fault(lambda r:change(r,'energy',qrecord(-1)))),
        ('reject_noncanonical_fraction',lambda:fault(lambda r:change(r,'energy',{'n':'0x2','d':'0x2'}))),
        ('reject_duplicate_json_key',lambda:fault(duplicate_key)),
        ('reject_noncanonical_json',lambda:fault(lambda r:[b' '+r[0],r[1]])),
        ('reject_duplicate_ownership',lambda:rejects(lambda:prepare(owners={'alpha':(0,1),'beta':(1,2)}))),
        ('reject_missing_ownership',lambda:rejects(lambda:prepare(owners={'alpha':(0,2)}))),
        ('reject_nonconsecutive_column',lambda:rejects(lambda:prepare(cols=((1,F(1),()),)))),
        ('reject_negative_full_Gram_determinant',lambda:rejects(lambda:sut.PointOracle(((1,0,1),(0,1,1),(1,1,1)),SMOOTH_C,SMOOTH_O,CONTEXT))),
        ('reject_zero_v',lambda:rejects(lambda:prepare(vectors=((0,0),(1,0),(0,0)),cols=SMOOTH_C,owners=SMOOTH_O))),
        ('reject_zero_c',lambda:rejects(lambda:prepare(cols=columns([(0,[])]),owners=SMOOTH_O))),
        ('arithmetic_budget_partial_trace',arithmetic_cap),('fraction_budget_partial_trace',bit_cap),
        ('reject_input_line_budget',lambda:rejects(lambda:prepare(limits={'input_lines':1}))),
        ('reject_worker_budget',lambda:rejects(lambda:prepare(limits={'workers':1}))),
        ('reject_round_limit',lambda:rejects(lambda:solve(SMOOTH_V,SMOOTH_C,SMOOTH_O,max_rounds=129))),
        ('response_byte_budget_partial_trace',response_cap)]
    for name,test in tests:
        count('cases_attempted')
        try:test();case={'name':name,'status':'passed'};count('cases_completed');count('cases_passed')
        except BaseException as error:case={'name':name,'status':'failed','error_type':type(error).__name__,'error':str(error)}
        cases.append(case)
    after=identities();unchanged=after==before
    result={'schema':'hepta.distributed-point-oracle.synthetic-controls.v1','status':'passed' if unchanged and all(x['status']=='passed' for x in cases) else 'failed',
        'cases':cases,'counts':COUNTS,'traces':TRACES,'source_before':before,'source_after':after,'source_identities_unchanged':unchanged,
        'scope':'new synthetic suite only; two explicitly counted old reference solves; no old suite or actual input',
        'NPZ_reads':0,'model_forwards':0,'candidate_constructions':0,'actual_solver_runs':0,
        'physical_network_measured':False,'initial_distribution_measured':False,
        'inner_cost':{'wall_seconds':time.monotonic()-start,'process_cpu_seconds':time.process_time()-cpu,
            'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'nested qualification body; whole child in wrapper'}}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())

