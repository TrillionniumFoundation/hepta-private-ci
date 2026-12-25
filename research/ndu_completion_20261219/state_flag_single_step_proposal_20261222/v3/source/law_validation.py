"""Actual Pstar and qplus on one complete 320-leaf tree; same saved terminal reward."""
from fractions import Fraction as F
import math
import numpy as np
from interval_math import Interval as I,total,exact_record,bounded_exact_record
from proposal_math import reference,reference_tv_upper,exact_law_ce
from model_bridge import need
from path_law import (Q,DENOMINATOR,ARMS,paths,pstar_input,compile_input,
                      conditional_total,layout,FLOAT_TOLERANCE)

COLUMNS=('ce5','quality','macs','return_from_saved_reward')


def exact_paths(nodes,arm,work):
    out=[]
    for edges in paths(nodes,arm):
        n=d=1
        for node,slot in edges:n*=node.weights[slot];d*=node.total
        out.append(F(n,d));work.count('actual_edited_Pstar_leaves')
    need(len(out)==320 and sum(out,F(0))==1,'edited_exact_Pstar_total')
    return tuple(out)


def q_paths(nodes,arm,pstar,work):
    values=[];numerator=0;alpha=DENOMINATOR
    for index,edges in enumerate(paths(nodes,arm)):
        pn=qn=an=1
        for node,slot in edges:pn*=node.weights[slot];qn*=node.counts[slot];an*=node.alpha
        qn*=Q**(4-len(edges));an*=Q**(4-len(edges))
        need((pn>0)==(pstar[index]>0)==(qn>0),'exact_path_support')
        values.append(F(qn,DENOMINATOR));numerator+=qn
        if pn>0:alpha=min(alpha,an)
        work.count('exact_path_pairs')
    tv=1-F(alpha,DENOMINATOR)
    need(len(values)==320 and numerator==DENOMINATOR and 0<=tv<=F(25,Q),'qplus_mass_and_domination')
    return tuple(values),F(728,5)*tv,dict(total_numerator=str(numerator),denominator=str(DENOMINATOR),
        alpha=exact_record(F(alpha,DENOMINATOR)),TV_upper=exact_record(tv),support_equal=True)


def f64_metrics(law,value,quality,cost):
    mass=tuple(float(p) for p in law);r=tuple(float(x) for x in value.reward)
    shift=max(-5*x for x in r)
    moment=math.fsum(p*math.exp(-5*x-shift) for p,x in zip(mass,r))
    need(math.isfinite(moment) and moment>0,'F64_positive_moment')
    out=[-(shift+math.log(moment))/5]
    out.extend(math.fsum(p*float(x) for p,x in zip(mass,v)) for v in (quality,cost,r))
    need(all(math.isfinite(x) for x in out),'F64_metrics_finite')
    return out


def float_evidence(law,nodes,arm,attr,interval,metrics):
    converted=np.asarray([float(p) for p in law],dtype=np.float64)
    layout_error=float(np.abs(converted-layout(nodes,arm,attr)).max())
    need(layout_error<=FLOAT_TOLERANCE,'independent_floating_leaf_layout')
    cast=max(abs(F.from_float(float(p))-p) for p in law)
    reported=F.from_float(metrics[0]);distance=max(F(0),interval.lower()-reported,reported-interval.upper())
    return dict(layout_max_abs=layout_error,cast_max_abs=exact_record(cast),
        fsum_residual=abs(math.fsum(converted)-1),positive_cast_underflows=int(sum(p>0 and v==0 for p,v in zip(law,converted))),
        F64_CE_distance_to_interval=exact_record(distance))


def evaluate_input(data,row,value,quality,cost,proposal_exp,work,observe,save_pstar):
    nodes=pstar_input(data,row,work)
    for arm in ARMS:conditional_total(nodes,arm)
    with work.phase('actual_Pstar_paths_and_interval_score'):
        # Baseline bits were checked before this call; its exact law/CE are reused.
        laws=(value.law,exact_paths(nodes,'edited',work))
        intervals=(value.ce0,exact_law_ce(laws[1],value))
        reference_law,reference_ce=reference(value,proposal_exp)
        deviation=reference_tv_upper(laws[1],reference_law)
    with work.phase('Pstar_F64_reporting'):
        metrics=[f64_metrics(law,value,quality,cost) for law in laws]
        numeric=[float_evidence(law,nodes,arm,'p_float',ci,m)
                 for law,arm,ci,m in zip(laws,ARMS,intervals,metrics)]
    p_record=dict(Pstar_CE=[x.record() for x in intervals],Pstar_F64=metrics,
        reference_CE=reference_ce.record(),reference_gain=(reference_ce-value.ce0).record(),
        actual_reference_TV_upper=exact_record(deviation),numeric=numeric,exact_Pstar_total='1/1')
    save_pstar(p_record)
    with work.phase('qplus_compile_and_checks'):
        qnodes,hits,distinct=compile_input(data,row,work,observe)
    with work.phase('qplus_paths_and_interval_score'):
        qr=[q_paths(qnodes,arm,p,work) for arm,p in zip(ARMS,laws)]
        qi=[exact_law_ce(q[0],value) for q in qr]
    with work.phase('qplus_F64_reporting'):
        qm=[f64_metrics(q[0],value,quality,cost) for q in qr]
        qnumeric=[float_evidence(q[0],qnodes,arm,'q_float',ci,m)
                  for q,arm,ci,m in zip(qr,ARMS,qi,qm)]
    record=dict(**p_record,qplus_CE=[x.record() for x in qi],qplus_F64=qm,
        qplus_bounds=[dict(**q[2],CE_absolute_upper=exact_record(q[1])) for q in qr],
        qplus_numeric=qnumeric,qplus_distinct_tables=distinct,complete=True)
    return record,dict(reference_gain=reference_ce-value.ce0,Pstar_gain=intervals[1]-intervals[0],
        qplus_gain=qi[1]-qi[0],deviation=deviation,q_bound=sum((q[1] for q in qr),F(0)),
        Pstar_F64_gain=metrics[1][0]-metrics[0][0],qplus_F64_gain=qm[1][0]-qm[0][0])


def acceptance(proposal,rows):
    need(len(rows)==512,'complete_acceptance_inputs')
    means={name:total(r[name] for r in rows).over(512)
           for name in ('reference_gain','Pstar_gain','qplus_gain')}
    error=F(728,5)*sum((r['deviation'] for r in rows),F(0))/512
    qbound=sum((r['q_bound'] for r in rows),F(0))/512
    lower=F(proposal['LB']);transferred=lower-error-qbound
    floats={name:math.fsum(r[name] for r in rows)/512 for name in ('Pstar_F64_gain','qplus_F64_gain')}
    tests=dict(nonzero=proposal['c']!=0,positive_LB=lower>0,
        reference_lower_confirms_LB=means['reference_gain'].lower()>=lower,
        positive_transferred_q_LB=transferred>0,Pstar_interval_gain=means['Pstar_gain'].lo>0,
        qplus_interval_gain=means['qplus_gain'].lo>0,**{name:v>0 for name,v in floats.items()})
    return dict(accepted=all(tests.values()),c_proposed=proposal['c'],c_accepted=proposal['c'] if all(tests.values()) else 0.0,
        tests=tests,paired_mean_intervals={k:v.record() for k,v in means.items()},
        actor_rounding_CE_error_upper=bounded_exact_record(error),qplus_two_endpoint_CE_error_upper=exact_record(qbound),
        LB=exact_record(lower),transferred_LB_q=bounded_exact_record(transferred),paired_F64_mean= floats,
        reference_relation='contradiction' if means['reference_gain'].upper()<lower else
            ('proved' if means['reference_gain'].lower()>=lower else 'unresolved'),
        rule='All fixed strict gates; no epsilon, reselection, deployment or old c_accept mutation.')
