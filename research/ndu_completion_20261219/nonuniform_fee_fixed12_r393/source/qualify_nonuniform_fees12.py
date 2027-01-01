"""SOURCE_ONLY: fixed nonuniform-fee and three/four-event qualification.

No candidate or reference is invoked at import. The sole future entry is
qualify(fresh_journal). All twelve finite laws and expected bounds are fixed.
"""
from fractions import Fraction as F
from itertools import product as bits_product

from signed_fee_transport import FeeEvent, Transport, transport_gain
from variance_history_types import Band, wire

Z, O = F(0), F(1)


def fixed(value):
    return Band(value, value)


def recipe(name, p, baseline, gains, fees, delta, bound, exact_gain, vertices,
           domain=(-1, 0), beta=F(1, 4), boxes=None, roots=(F(1), F(5, 4))):
    p, baseline, gains, fees = [tuple(map(F, x)) for x in (p, baseline, gains, fees)]
    boxes = tuple(fixed(x) for x in p) if boxes is None else boxes
    value = Transport(beta, Band(*map(F, domain)), F(2), F(2), fixed(Z), tuple(
        FeeEvent('event-' + str(i), boxes[i], fixed(O), fixed(gains[i]), fixed(fees[i]))
        for i in range(len(p))))
    return dict(id=name, probability=p, baseline=baseline, gains=gains, fees=fees,
                delta=delta, expected=Band(*bound), exact_gain=exact_gain,
                expected_vertices=vertices, roots=roots, transport=value)


def recipes():
    half=(F(1, 2),)*2;third=(F(1, 3),)*3;quarter=(F(1, 4),)*4
    return [
        recipe('N01',half,(0,0),(0,0),(1,0),F(4,9),
               (F(-5,16),F(-3,16)),F(-19,72),2),
        recipe('N02',half,(1,0),(0,0),(1,0),F(4,9),
               (F(-5,16),F(-3,16)),F(-17,72),2,domain=(0,1),roots=(F(5,4),O)),
        recipe('N03',half,(0,0),(F(3,4),F(1,4)),(F(1,4),0),F(1,36),
               (F(11,64),F(13,64)),F(215,1152),2,domain=(0,1)),
        recipe('N04',(0,F(1,2),F(1,2)),(0,0,0),(0,0,0),(1,0,0),O,
               (Z,Z),Z,2,roots=(O,O)),
        recipe('N05',third,(0,0,0),(0,0,0),(1,0,0),F(32,81),
               (F(-5,24),F(-1,8)),F(-29,162),6),
        recipe('N06',(F(1,2),F(1,3),F(1,6)),(0,0,0),(0,0,0),(0,1,0),F(32,81),
               (F(-5,24),F(-1,8)),F(-29,162),4),
        recipe('N07',third,(0,0,0),(0,0,F(1,2)),(1,0,0),F(56,81),
               (F(-39,128),F(3,32)),F(-17,162),3,domain=(-1,F(1,2)),
               boxes=(Band(F(1,4),F(1,2)),)*3),
        recipe('N08',quarter,(0,0,0,0),(0,0,0,0),(1,0,0,0),F(1,3),
               (F(-5,32),F(-3,32)),F(-13,96),6),
        recipe('N09',quarter,(0,0,0,0),(0,0,0,0),(1,F(1,2),0,0),F(11,36),
               (F(-15,64),F(-9,64)),F(-227,1152),6),
        recipe('N10',quarter,(0,0,0,0),(0,0,0,F(1,2)),(1,F(1,2),0,0),F(5,9),
               (F(-19,64),F(3,64)),F(-59,432),12,domain=(-1,F(1,2)),beta=F(1,6),
               boxes=(Band(F(1,8),F(3,8)),)*4),
        recipe('N11',quarter,(0,0,0,0),(0,0,0,0),(F(1,8),)*4,O,
               (F(-1,16),F(-1,16)),F(-1,16),4,domain=(F(-1,8),0),beta=O,
               boxes=(Band(Z,O),)*4,roots=(O,O)),
        recipe('N12',quarter,(0,0,0,0),(0,0,0,1),(1,0,0,0),F(8,9),
               (F(-1,4),F(1,4)),F(-1,18),6,domain=(-1,1),beta=F(1,2)),
    ]


def transport_input(value):
    return dict(beta=wire(value.beta),payoff=wire(value.payoff),
        slopes=wire((value.lower_slope,value.upper_slope)),local_advantage=wire(value.local_advantage),
        events=[dict(label=e.label,probability=wire(e.probability),discount=wire(e.discount),
                     child_gain=wire(e.child_gain),extra_fee=wire(e.extra_fee)) for e in value.events])


def reference_vertices(case,record):
    value=case['transport'];n=len(value.events)
    radius=value.beta*(value.payoff.hi-value.payoff.lo)
    boxes=[((1-radius)*e.probability.lo,min(O,(1+radius)*e.probability.hi)) for e in value.events]
    increments=[g-e for g,e in zip(case['gains'],case['fees'])]
    record.update(status='STARTED',weights=wire(boxes),increments=wire(increments),attempts=[],vertices=[],current=None)
    points=set()
    for free in range(n):
        fixed_indices=[i for i in range(n) if i!=free]
        for sides in bits_product((0,1),repeat=n-1):
            attempt=dict(free=free,sides=list(sides),status='STARTED',point=None,feasible=None)
            record['attempts'].append(attempt);record['current']=len(record['attempts'])-1
            point=[Z]*n
            for i,side in zip(fixed_indices,sides):point[i]=boxes[i][side]
            point[free]=O-sum(point,Z)
            feasible=all(lo<=p<=hi for p,(lo,hi) in zip(point,boxes))
            if feasible:points.add(tuple(point))
            attempt.update(point=wire(point),feasible=feasible,status='COMPLETE')
            record['vertices']=wire(sorted(points));record['current']=None
    assert points and len(points)==case['expected_vertices']
    low=min(sum((p*d for p,d in zip(point,increments)),Z) for point in points)
    high=max(sum((p*d for p,d in zip(point,increments)),Z) for point in points)
    result=Band(low/2,high/2)
    record.update(status='COMPLETE',attempted_vertices=len(record['attempts']),
                  F_difference=wire(Band(low,high)),total_gain=wire(result))
    return result


def exact_risk(p,y,beta,delta,root,record):
    record.update(status='STARTED',probability=wire(p),payoff=wire(y),beta=wire(beta),
                  delta=wire(delta),root=wire(root))
    mean=sum((a*b for a,b in zip(p,y)),Z)
    variance=sum((a*(b-mean)**2 for a,b in zip(p,y)),Z)
    record.update(mean=wire(mean),variance=wire(variance))
    assert root>=O and root*root==1+variance/delta
    risk=mean-beta*delta*(root-1)
    record.update(status='COMPLETE',root_identity_checked=True,value=wire(risk))
    return mean,variance,risk


def qualify(journal):
    assert type(journal) is dict and not journal
    journal.update(schema='hepta.nonuniform-fees.fixed12.v1',status='STARTED',rows=[],
        calls_entered=0,calls_returned=0,expected_refusals=0,current_case=None,first_error=None,
        reference_vertices=[],reference_vertices_entered=0,reference_vertices_returned=0,
        exact_risk_pairs=[],exact_risk_entered=0,exact_risk_returned=0,
        h_calls=0,model_calls=0,provider_calls=0)
    try:
        for case in recipes():
            name=case['id'];value=case['transport'];p=case['probability'];y0=case['baseline']
            journal['current_case']=name
            y1=tuple(a+g-e for a,g,e in zip(y0,case['gains'],case['fees']))
            row=dict(id=name,status='STARTED',input=transport_input(value),
                probability=wire(p),baseline=wire(y0),candidate=wire(y1),delta=wire(case['delta']),
                expected=wire(case['expected']),expected_exact_gain=wire(case['exact_gain']),
                expected_vertices=case['expected_vertices'],calls=[])
            journal['rows'].append(row)
            assert 2<=len(p)<=4 and sum(p,Z)==O and case['delta']>Z
            assert len(p)==len(y0)==len(y1)==len(value.events)
            assert all(e.probability.lo<=a<=e.probability.hi for a,e in zip(p,value.events))
            assert all(value.payoff.lo<=y<=value.payoff.hi for y in y0+y1)
            assert value.beta*(value.payoff.hi-value.payoff.lo)<=O
            inner={};row['calls'].append(dict(mode='CONTINUE',input=row['input'],journal=inner))
            journal['calls_entered']+=1
            result=transport_gain(value,inner)
            journal['calls_returned']+=1
            assert result==case['expected'] and inner['status']=='COMPLETE'
            ref=dict(case=name,status='STARTED',input=row['input'])
            journal['reference_vertices'].append(ref);journal['reference_vertices_entered']+=1
            reference=reference_vertices(case,ref)
            journal['reference_vertices_returned']+=1
            assert reference==result
            pair=dict(case=name,status='STARTED',baseline={},candidate={})
            journal['exact_risk_pairs'].append(pair)
            outputs=[]
            for arm,y,root in [('baseline',y0,case['roots'][0]),('candidate',y1,case['roots'][1])]:
                journal['exact_risk_entered']+=1
                outputs.append(exact_risk(p,y,value.beta,case['delta'],root,pair[arm]))
                journal['exact_risk_returned']+=1
            (mu0,v0,f0),(mu1,v1,f1)=outputs
            d=tuple(b-a for a,b in zip(y0,y1));mud=sum((a*b for a,b in zip(p,d)),Z)
            vd=sum((a*(b-mud)**2 for a,b in zip(p,d)),Z)
            cov=sum((a*(b-mu0)*(c-mud) for a,b,c in zip(p,y0,d)),Z)
            assert mu1-mu0==mud and v1-v0==vd+2*cov
            exact=(f1-f0)/2
            assert exact==case['exact_gain'] and result.lo<=exact<=result.hi
            pair.update(status='PASS',mean_difference=wire(mud),variance_difference=wire(v1-v0),
                increment_variance=wire(vd),baseline_increment_covariance=wire(cov),
                exact_affine_H_difference=wire(exact),mean_only_H_difference=wire(mud/2))
            if name=='N01':assert exact<mud/2 and (v0,v1)==(Z,F(1,4))
            if name=='N02':assert exact>mud/2 and (v0,v1)==(F(1,4),Z)
            assert all(inner[k]==0 for k in ('isqrt_started','isqrt_returned','h_calls',
                'model_calls','provider_calls','budget_mutations'))
            row['status']='PASS'
        assert [r['id'] for r in journal['rows']]==['N'+str(i).zfill(2) for i in range(1,13)]
        assert journal['calls_entered']==journal['calls_returned']==12
        assert journal['expected_refusals']==0
        assert journal['reference_vertices_entered']==journal['reference_vertices_returned']==12
        assert journal['exact_risk_entered']==journal['exact_risk_returned']==24
        assert sum(x['attempted_vertices'] for x in journal['reference_vertices'])==220
        assert sum(len(x['vertices']) for x in journal['reference_vertices'])==55
        assert sum(len(r['calls'][0]['journal']['lp']) for r in journal['rows'])==24
        journal.update(status='PASS',current_case=None,actual_generator_admitted=False,
            physical_fee_calibration_established=False,global_optimum_claimed=False)
        return journal
    except BaseException as error:
        journal.update(status='FAILED',first_error=dict(type=type(error).__name__,message=str(error)))
        raise
