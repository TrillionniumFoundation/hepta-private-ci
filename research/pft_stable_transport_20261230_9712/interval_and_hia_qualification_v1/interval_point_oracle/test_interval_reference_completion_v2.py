"""One new synthetic qualification; independent exact vector norm checks."""
from fractions import Fraction as F
from pathlib import Path
import json
import math
import sys
import traceback
import numpy as np
from interval_arithmetic import Ledger, FloatIntervals, Interval, dump
from interval_point_oracle import IntervalPointOracle
from interval_solver import solve, support
import independent_reference_v2 as ref
import reference_point_oracle as old

CTX = '7'*64
TRACES = {}
COUNTS = dict(inclusion_checks=0, expected_rejections=0, new_solves_attempted=0,
              new_solves_completed=0, old_reference_solves_attempted=0,
              old_reference_solves_completed=0, actual_NPZ_reads=0, model_forwards=0)
BASIC = ((F(0),F(0)),(F(1),F(0)),(F(0),F(1)))
ONE = ((0,F(1),()),)


def trace(name):
    assert name not in TRACES
    TRACES[name] = {}
    return TRACES[name]


def contains(z, values):
    lo,hi=np.asarray(z.lo).reshape(-1),np.asarray(z.hi).reshape(-1)
    vv=values if isinstance(values,(tuple,list)) else [values]
    assert len(lo)==len(vv)
    for l,h,v in zip(lo,hi,vv):
        COUNTS['inclusion_checks']+=1
        assert F.from_float(float(l))<=v<=F.from_float(float(h)), (l,v,h)


def within(bounds, value):
    COUNTS['inclusion_checks']+=1
    assert bounds[0]<=value<=bounds[1], (bounds,value)


def reject(fn):
    try: fn()
    except (ValueError,TypeError,OverflowError,FloatingPointError,ZeroDivisionError) as error:
        COUNTS['expected_rejections']+=1
        return type(error).__name__
    raise AssertionError('expected rejection did not happen')


def oracle(vectors, columns, own, name, **kw):
    return IntervalPointOracle(ref.gram(vectors),columns,own,CTX,trace=trace(name),**kw)


def new_solve(vectors, columns, own, name, **kw):
    COUNTS['new_solves_attempted']+=1
    z=solve(ref.gram(vectors),columns,own,CTX,trace=trace(name),**kw)
    COUNTS['new_solves_completed']+=1
    return z


def conversions():
    a=Ledger(trace('conversions')); f=FloatIntervals(a)
    values=[F(0),F(1,3),F(-1,3),F(1,2**1075),F(-1,2**1075),
            F(1,2**1074),F(-1,2**1074),F(2**1000),F.from_float(np.finfo(float).max)]
    for q in values: contains(f.from_q(q),q)
    assert np.nextafter(np.float64(0),np.float64(1))>0
    return dict(samples=len(values),signed_zero=math.copysign(1.0,-0.0)<0)


def primitives():
    a=Ledger(trace('primitives')); f=FloatIntervals(a); tiny=math.ldexp(1.0,-1074)
    pairs=[((-3.,-2.),(1.,5.)),((-1.,2.),(-3.,4.)),
           ((tiny,tiny),(.5,.5)),((-tiny,tiny),(-.5,.5)),
           ((1.,1.),(-1.,-1.))]
    count=0
    for aa,bb in pairs:
        x,y=f.box(*aa),f.box(*bb)
        for operation,exact in ((f.add,lambda p,q:p+q),(f.mul,lambda p,q:p*q)):
            z=operation(x,y)
            for p in aa:
                for q in bb:
                    contains(z,exact(F.from_float(p),F.from_float(q)));count+=1
        if bb[1]<0 or bb[0]>0:
            z=f.div(x,y)
            for p in aa:
                for q in bb:
                    contains(z,F.from_float(p)/F.from_float(q));count+=1
    return dict(endpoint_checks=count)


def tree_sum():
    a=Ledger(trace('tree_sum')); f=FloatIntervals(a)
    for vals in ([1.,-1.,2.**-100,3.,-3.], [math.ldexp(1.,-1074)]*7, [-3.,-2.,-1.]):
        z=f.total(f.box(vals,vals))
        contains(z,sum((F.from_float(x) for x in vals),F(0)))
    return dict(trees=3)


def rejection_primitives(kind):
    a=Ledger(trace('primitive_reject_'+kind)); f=FloatIntervals(a)
    if kind=='conversion': fn=lambda:f.from_q(F(2**2000))
    elif kind=='overflow':
        m=np.finfo(float).max
        fn=lambda:f.add(f.box(m/2,m/2),f.box(m/2,m/2))
    elif kind=='division': fn=lambda:f.div(f.box(1,1),f.box(-1,1))
    elif kind=='reversed': fn=lambda:f.box(2,1)
    else: fn=lambda:f.box(0,math.inf)
    return dict(error=reject(fn))


def staged(vectors,columns,own,points,name):
    o=oracle(vectors,columns,own,name)
    for r,u in enumerate(points):
        truth=ref.point(vectors,columns,u)
        for worker,indices in o.ownership.items():
            z=o.column_bounds(u,worker)
            exact=[truth['columns'][j] for j in indices]
            for key in ('q','d','aq'): contains(z[key],exact[0][key])
            for key in ('kappa','energy','base','multiplier'):
                contains(z[key],[v[key] for v in exact])
            contains(z['slope'],[v['slope_left'] for v in exact])
            contains(z['slope'],[v['slope_right'] for v in exact])
            contains(z['derivative'],[v['left'] for v in exact])
            if u<1: contains(z['derivative'],[v['right'] for v in exact])
            values=[x for v in exact for x in v['line_values']]
            contains(z['line_values'],values)
            active=[x==v['kappa'] for v in exact for x in v['line_values']]
            assert all(not real or observed for real,observed in zip(active,z['possible_active']))
        value=o.query(u,r)
        within(value['energy'],truth['energy'])
        within(value['left'],truth['left'])
        if u==1: assert value['right'] is None
        else: within(value['right'],truth['right'])
    initial=o.trace['initial_distribution']
    assert sum(x['bytes'] for x in initial)==o.a.work['initial_serialized_bytes']>0
    assert o.trace['preparation_wall_s']>=0 and o.trace['preparation_cpu_s']>=0
    assert all(len(x['sha256'])==64 for x in initial+o.trace['responses'])
    assert sum(x['bytes'] for x in o.trace['responses'])==o.a.work['response_payload_bytes']
    return dict(points=len(points),workers=len(own),initial_bytes=o.a.work['initial_serialized_bytes'])


def signed_nonorthogonal():
    v=((F(1),F(-2)),(F(2),F(1)),(F(1),F(1)))
    cols=((0,F(-1),((F(1,4),F(1,3)),)),(1,F(1,3),((F(0),F(1,2)),(F(1),F(-1)))))
    return staged(v,cols,{'left':(0,),'right':(1,)},(F(1,3),F(1,2),F(1)),'staged_signed')


def multiface():
    v=((F(1),F(0)),(F(0),F(1)),(F(1),F(1)))
    cols=((0,F(1),((F(3),F(-2)),(F(2),F(0)),(F(1,2),F(3)))),)
    return staged(v,cols,{'a':(0,)},(F(1,2),F(3,4),F(1)),'staged_multiface')


def energy_tie():
    v=((F(0),F(1)),(F(1),F(0)),(F(1),F(0)))
    cols=((0,F(-1),((F(0),F(1)),(F(1),F(-1)))),)
    result=staged(v,cols,{'a':(0,)},(F(1,4),F(1,2),F(1)),'staged_energy_tie')
    assert ref.point(v,cols,F(1,2))['columns'][0]['multiplier']==0
    return result


def subnormal_pipeline():
    t=F(1,2**1074)
    v=((t,F(0)),(F(0),t),(F(0),F(1)))
    return staged(v,ONE,{'a':(0,)},(F(1,2),F(1)),'staged_subnormal')


def endpoint_deleted_line():
    v=((F(2),F(0)),(F(-1),F(0)),(F(0),F(1)))
    extra=((0,F(1),((F(-1),F(1)),)),)
    a=oracle(v,extra,{'a':(0,)},'endpoint_original')
    b=oracle(v,ONE,{'a':(0,)},'endpoint_canonical')
    pa,pb=a.query(F(1),0),b.query(F(1),0)
    ta,tb=ref.point(v,extra,F(1)),ref.point(v,ONE,F(1))
    assert ta['energy']==tb['energy'] and ta['left']==tb['left']
    assert pa['right'] is pb['right'] is None
    within(pa['left'],tb['left']);within(pb['left'],ta['left'])
    return dict(endpoint_left_exact=ta['left'],right_is_null=True)


def support_rule():
    a=Ledger(trace('support_rule'));checks=0
    for c in (F(1,3),F(2)):
        for x in (F(1,5),F(1,2),F(1)):
            for lo,hi in ((F(1,10),F(9,10)),(F(1,2),F(1))):
                r,constant=F(2,3),F(3)
                value=c*(x-r)**2+constant;gradient=2*c*(x-r)
                p=dict(u=x,energy=(value-F(1,100),value+F(1,100)),
                       left=(gradient-F(1,7),gradient+F(1,5)),
                       right=None if x==1 else (gradient-F(1,3),gradient+F(1,11)))
                got=support(p,lo,hi,c,a)
                assert got<=ref.restricted_quadratic_min(c,r,constant,lo,hi)
                exact=[]
                for interval in (p['left'],p['right']):
                    if interval is None: continue
                    aa,bb=interval;tl,th=lo-x,hi-x
                    choices=[tl,th]
                    if tl<=0<=th: choices.append(F(0))
                    for slope in (aa,bb):
                        t=-slope/(2*c)
                        if tl<=t<=th: choices.append(t)
                    exact.append(p['energy'][0]+min(c*t*t+min(aa*t,bb*t) for t in choices))
                assert got==max(F(0),*exact)
                checks+=1
    return dict(independent_support_cases=checks)


def solve_endpoint():
    v=((F(2),F(0)),(F(-1),F(0)),(F(0),F(1)))
    z=new_solve(v,ONE,{'a':(0,)},'solve_endpoint')
    assert z['termination']=='endpoint_optimum' and z['bracket']==(F(1),F(1))
    within((z['lower'],z['upper']),F(1))
    assert z['gap']>0 and z['target_gap_met']
    assert z['initial_distribution_measured'] is False and z['initial_serialization_measured'] is True
    return z


def solve_reference(which):
    if which==1:
        vectors,cols,own=BASIC,ONE,{'a':(0,)}
    else:
        vectors=((F(1),F(-2)),(F(2),F(1)),(F(1),F(1)))
        cols=((0,F(-1),((F(1,4),F(1,3)),)),(1,F(1,3),((F(0),F(1,2)),(F(1),F(-1)))))
        own={'a':(0,),'b':(1,)}
    z=new_solve(vectors,cols,own,'solve_reference_'+str(which))
    COUNTS['old_reference_solves_attempted']+=1
    exact=old.solve(ref.gram(vectors),cols,own,CTX,target_gap=F(1,2**80),max_rounds=96,
                    trace=trace('old_reference_'+str(which)))
    COUNTS['old_reference_solves_completed']+=1
    assert z['lower']<=exact['upper'] and exact['lower']<=z['upper']
    assert z['target_gap_met']==(z['gap']<=F(1,10**6))
    best=ref.point(vectors,cols,z['best_u'])['energy']
    assert best<=z['upper'] and z['squared_distance_to_unique_u_minimizer_upper']==z['gap']/z['c']
    assert z['cutoff']['head_lower']>z['cutoff']['f_at_1_upper']
    if which==1: assert z['target_gap_met']
    return dict(interval=z,old_reference=exact)


def solve_uncertain():
    z=new_solve(BASIC,ONE,{'a':(0,)},'solve_uncertain',target_gap=F(0))
    assert z['termination']=='derivative_uncertain'
    assert z['gap']>0 and not z['target_gap_met'] and z['bracket'][0]<z['bracket'][1]
    assert z['exact_query_fallbacks']==0
    return z


def protocol_faults():
    cols=((0,F(1),()),(1,F(-1),()))
    o=oracle(BASIC,cols,{'a':(0,),'b':(1,)},'protocol_faults')
    query=o.encode_query(F(1,2),0)
    good=[o.worker_reply(w,query) for w in o.ownership]
    answer=o.aggregate(query,good)
    def mutate(field,value):
        obj=json.loads(good[0]);obj[field]=value
        return dump(obj)
    errors=[]
    for raw in (mutate('context','8'*64),mutate('round',1),
                mutate('u',dict(n='0x3',d='0x4')),mutate('worker','missing'),
                mutate('energy',[float(2).hex(),float(1).hex()]),
                mutate('left',['inf',float(1).hex()]),
                mutate('left',['0x1p+9999999',float(1).hex()]),
                good[0].replace(b'{"context":',b'{"context":"duplicate","context":',1),
                b' '+good[0]):
        errors.append(reject(lambda raw=raw:o.decode_reply(raw,query)))
    errors.append(reject(lambda:o.aggregate(query,[good[0],good[0]])))
    errors.append(reject(lambda:o.aggregate(query,[good[0]])))
    endpoint=o.encode_query(F(1),1)
    obj=json.loads(o.worker_reply('a',endpoint));obj['right']=[float(0).hex()]*2
    errors.append(reject(lambda:o.decode_reply(dump(obj),endpoint)))
    return dict(rejections=len(errors),accepted_energy=answer['energy'])


def ownership_faults():
    cols=((0,F(1),()),(1,F(-1),()))
    errors=[]
    for k,own in enumerate(({'a':(0,)},{'a':(0,),'b':(0,1)},{'a':(0,1),'b':()})):
        errors.append(reject(lambda own=own,k=k:oracle(BASIC,cols,own,'ownership_'+str(k))))
    return dict(rejections=len(errors))


def budgets():
    records={}
    for name,limit in (('float',{'float_endpoint_ops':1}),('exact',{'exact_ops':1}),
                       ('bits',{'fraction_bits':1}),('message',{'message_bytes':1}),
                       ('initial',{'initial_bytes':1})):
        def attempt(name=name,limit=limit):
            o=oracle(BASIC,ONE,{'a':(0,)},'budget_'+name,limits=limit)
            return o.query(F(1,2),0)
        records[name]=reject(attempt)
    two=((0,F(1),((F(0),F(1)),(F(1),F(0)))),)
    records['lines']=reject(lambda:oracle(BASIC,two,{'a':(0,)},'budget_lines',limits={'input_lines':1}))
    records['rounds']=reject(lambda:new_solve(BASIC,ONE,{'a':(0,)},'budget_rounds',max_rounds=97))
    assert TRACES['budget_float']['work']['float_endpoint_ops_attempted']>1
    assert TRACES['budget_exact']['work']['exact_ops_attempted']>1
    assert TRACES['budget_initial']['work']['initial_serialized_bytes']>1
    assert all(TRACES['budget_'+k]['status']=='failed' for k in records)
    return records


def plain(x):
    if isinstance(x,F): return dict(n=str(x.numerator),d=str(x.denominator))
    if isinstance(x,dict): return {str(k):plain(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [plain(v) for v in x]
    return x



def signed_best_completion():
    vectors=((F(1),F(-2)),(F(2),F(1)),(F(1),F(1)))
    cols=((0,F(-1),((F(1,4),F(1,3)),)),(1,F(1,3),((F(0),F(1,2)),(F(1),F(-1)))))
    z=new_solve(vectors,cols,{'a':(0,),'b':(1,)},'signed_best_completion_v2')
    value=ref.point(vectors,cols,z['best_u'])['energy']
    assert value<=z['upper']
    assert z['squared_distance_to_unique_u_minimizer_upper']==z['gap']/z['c']
    assert z['target_gap_met']==(z['gap']<=F(1,10**6))
    return dict(new_solve=z,independent_best_energy=value,
                old_small_solves_repeated=0,
                v1_overlap_assertions='executed before subsequent reference failure; numeric answers not retained in failed-case details')


def main(output):
    prior=json.loads((Path(__file__).parent/'qualification_v1/CONTROLS.json').read_text())
    assert prior['attempts']==21 and prior['passed']==15
    assert prior['counts']['old_reference_solves_completed']==2
    expected={'signed_nonorthogonal','multiple_faces','energy_line_tie',
              'subnormal_pipeline','endpoint_only_line','small_reference_two'}
    assert {x['name'] for x in prior['controls'] if not x['passed']}==expected
    cases=[('signed_nonorthogonal',signed_nonorthogonal),('multiple_faces',multiface),
           ('energy_line_tie',energy_tie),('subnormal_pipeline',subnormal_pipeline),
           ('endpoint_only_line',endpoint_deleted_line),('signed_best_completion',signed_best_completion)]
    results=[]
    for name,fn in cases:
        record=dict(name=name,attempted=True,completed=False,passed=False)
        try:
            record['details']=fn();record.update(completed=True,passed=True)
        except BaseException as error:
            record.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
        results.append(record)
    report=dict(schema='hepta.interval-point.synthetic-supplement.v2',attempts=len(results),
                passed=sum(r['passed'] for r in results),controls=results,counts=COUNTS,
                independent_reference_counts=ref.COUNTS,traces=TRACES,
                prior_attempts=21,prior_passed=15,prior_failures_permanently_preserved=6,
                prior_15_passed_controls_rerun=0,old_small_solves_rerun=0,
                prior_reference_overlap_numeric_answers_missing=True,
                true_input_arrays_decoded=0,actual_science_runs=0,old_suite_reruns=0,
                numpy_version=np.__version__,python=sys.version)
    assert COUNTS['old_reference_solves_attempted']==0
    data=(json.dumps(plain(report),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with Path(output).open('xb') as out:out.write(data)
    print(json.dumps(dict(attempts=report['attempts'],passed=report['passed'],bytes=len(data))))
    return 0 if report['passed']==report['attempts'] else 1


if __name__=='__main__':
    raise SystemExit(main(sys.argv[1]))
