"""Independent forward filtering and exact simplex-vertex utility audit."""
from collections import defaultdict
from decimal import Context, Decimal as D, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
DOWN=Context(prec=100,rounding=ROUND_FLOOR)
UP=Context(prec=100,rounding=ROUND_CEILING)
NAMES=('original','belief_only','q_only','joint','repair')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def exact(x):
    d=D.from_float(x) if isinstance(x,float) else D(x)
    return d,d
def plus(x,y):return DOWN.add(x[0],y[0]),UP.add(x[1],y[1])
def times(x,y):
    assert min(x+y)>=0
    return DOWN.multiply(x[0],y[0]),UP.multiply(x[1],y[1])
def summation(items):
    z=exact(0)
    for a in items:z=plus(z,a)
    return z
def quotient(x,y):
    assert y[0]>0
    return DOWN.divide(x[0],y[1]),UP.divide(x[1],y[0])
def complement(x):return DOWN.subtract(D(1),x[1]),UP.subtract(D(1),x[0])
def normalize(row):
    den=summation(row)
    return tuple(quotient(x,den) for x in row)
def advance(p,T):
    return tuple(summation(times(p[i],T[i][j]) for i in range(33)) for j in range(33))
def includes(outer,inner):
    assert D(outer[0])<=inner[0]<=inner[1]<=D(outer[1]),(outer,inner)
def iv(item):return F(item['lo']),F(item['hi'])


def main():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(60,60));signal.alarm(60)
    started,cpu=time.perf_counter(),time.process_time()
    plan=json.loads((HERE/'PLAN.json').read_bytes());result=json.loads((HERE/'RESULT.json').read_bytes())
    assert sha((HERE/'PLAN.json').read_bytes())==result['plan_sha256']
    inputs={}
    for k,p in plan['inputs'].items():
        raw=Path(p['path']).read_bytes();assert sha(raw)==p['sha256'] and len(raw)==p['bytes'];inputs[k]=raw
    ref=json.loads(inputs['environment_reference'])
    law=json.loads(gzip.decompress((HERE/'DERIVED_LAW.json.gz').read_bytes()))
    details=json.loads(gzip.decompress((HERE/'DETAILS.json.gz').read_bytes()))
    for name in ('DERIVED_LAW.json.gz','DETAILS.json.gz','NEGATIVE_CONTEXTS.json.gz'):
        raw=(HERE/name).read_bytes();assert sha(raw)==result[name]['sha256'];assert sha(gzip.decompress(raw))==result[name]['raw_sha256']
    responses={k:json.loads(gzip.decompress(inputs['combined' if k=='joint' else 'repair_native_response' if k=='repair' else k])) for k in NAMES}
    # Independent utility implementation already used in the preceding review;
    # it never imports the source evaluator or this experiment's generator.
    utility_path=Path('/workspace/scratch/764c601b28c4/analysis/ndu-policy-proof/independent_audit.py')
    spec=importlib.util.spec_from_file_location('independent_utility',utility_path)
    u=importlib.util.module_from_spec(spec);spec.loader.exec_module(u)
    Tmap={(t['dt'],t['drive']):tuple(normalize(tuple(exact(v) for v in r)) for r in t['matrix']) for t in ref['tables']}
    C=tuple(normalize(tuple(exact(v) for v in r)) for r in ref['confusion'])
    checks={'source_state_endpoints':0,'source_branch_probabilities':0,'unique_history_forward_runs':0,
            'utility_values':0,'utility_differences':0,'native_actions':0,'worlds':[]}
    counterexamples=[]
    for wi in (0,1):
        public=json.loads(inputs['public_'+('0000','0032')[wi]])
        rows=responses['original']['worlds'][wi]['rows'];n=len(rows)
        matrices=[Tmap[dt,d] for dt,d in zip(public['duration'],public['drive'])]
        emissions=[]
        for r in public['reliability']:
            a=exact(r);b=complement(a)
            emissions.append(tuple(tuple(plus(times((b,a)[int(x>0)],C[1][y]),
                                                 times((a,b)[int(x>0)],C[0][y])) for y in (0,1)) for x in ref['coordinates']))
        initial=[exact(0) for _ in range(33)]
        for distance in (-public['prior_distance'],public['prior_distance']):
            j=min(range(31),key=lambda i:(abs(F(ref['coordinates'][i])-F(distance)),i));initial[j]=plus(initial[j],exact(.5))
        histories={tuple((x['observation_tick'],x['observation']) for x in r['state']['history']) for r in rows}
        # Full six-step forward filtering per complete observed history. No
        # backwards endpoint vector or prefix cache from the main run is used.
        independent={}
        for history in histories:
            observations=dict(history);p=tuple(initial);pred={}
            for t in range(6):
                p=advance(p,matrices[t])
                pred[t]=tuple(summation(times(p[i],emissions[t][i][y]) for i in range(33)) for y in (0,1))
                if t+1 in observations:
                    y=observations[t+1]
                    p=normalize(tuple(times(p[i],emissions[t][i][y]) for i in range(33)))
            endpoint=summation(p[i] for i,x in enumerate(ref['coordinates']) if x>0)
            independent[history]=(endpoint,pred);checks['unique_history_forward_runs']+=1
        posterior=[];edges=[];actions={}
        for k in NAMES:
            ar=[]
            for r in responses[k]['worlds'][wi]['rows']:
                score=u.exact_float_words(r['candidate_scores_f64_le_hex'])
                chosen=max((a for a,b in enumerate(r['legal']) if b),key=lambda a:(score[a],-a));assert chosen==r['candidate_action'];ar.append(chosen);checks['native_actions']+=1
            actions[k]=ar
            assert ar==details[wi]['actions'][k]
        for i,(row,lr) in enumerate(zip(rows,law[wi]['rows'])):
            assert lr['state']==i and lr['state_sha256']==row['state_sha256']
            history=tuple((x['observation_tick'],x['observation']) for x in row['state']['history'])
            endpoint,pred=independent[history]
            includes(lr['endpoint_decimal_outward'],endpoint)
            p=u.mass(lr['endpoint_f64_le_hex'])
            assert F(p[0])<=F(endpoint[0])<=F(endpoint[1])<=F(p[1])
            posterior.append(p);checks['source_state_endpoints']+=1
            old={(b['action'],b['next_native_state_index'],b['fee_f64_le_hex']) for b in row['branches']}
            assert old=={(b['action'],b['child'],b['fee_f64_le_hex']) for b in lr['branches']}
            group=defaultdict(list)
            for b in lr['branches']:
                outcome=b['outcome'];fee,=u.exact_float_words(b['fee_f64_le_hex']);assert b['fee_raw']==round(fee*2**32)
                if outcome is None:
                    alt=exact(1)
                elif outcome=='failure':
                    alt=exact(public['failure_probability'])
                else:
                    alt=times(complement(exact(public['failure_probability'])),pred[row['state']['tick']][outcome])
                includes(b['probability_decimal_outward'],alt)
                pp=u.mass(b['normalized_probability_f64_le_hex']);assert pp[0]<=F(alt[0])<=F(alt[1])<=pp[1]
                group[b['action']].append((b['child'],b['fee_raw'],pp));checks['source_branch_probabilities']+=1
            edges.append(group)
        domain={(i,0) for i in range(n)};frontier=list(domain)
        for i,c in frontier:
            for branches in edges[i].values():
                for j,fee,_ in branches:
                    if (j,c+fee) not in domain:domain.add((j,c+fee));frontier.append((j,c+fee))
        ordered=sorted(domain,key=lambda x:(-rows[x[0]]['state']['tick'],x[0],x[1]));values={};deltas={}
        for name in NAMES:
            for i,c in ordered:
                a=actions[name][i]
                if a in (0,4,5):value=u.affine(posterior[i],*u.coefficients(a,c))
                else:
                    bs=edges[i][a];value=u.mix([p for _,_,p in bs],[values[name,j,c+fee] for j,fee,_ in bs])
                values[name,i,c]=value
        pairs=[(a,b) for b in ('original','belief_only','joint') for a in NAMES if a!=b]
        for new,old in pairs:
            for i,c in ordered:
                direct=u.minus(values[new,i,c],values[old,i,c]);an,ao=actions[new][i],actions[old][i]
                if an in (0,4,5) and ao in (0,4,5):
                    bn,sn=u.coefficients(an,c);bo,so=u.coefficients(ao,c);coupled=u.affine(posterior[i],bn-bo,sn-so)
                elif an==ao:
                    bs=edges[i][an];coupled=u.mix([p for _,_,p in bs],[deltas[new,old,j,c+fee] for j,fee,_ in bs])
                else:coupled=direct
                out=max(direct[0],coupled[0]),min(direct[1],coupled[1]);assert out[0]<=out[1];deltas[new,old,i,c]=out
        assert domain=={(r['state'],r['cost_raw']) for r in details[wi]['rows']}
        for rec in details[wi]['rows']:
            i,c=rec['state'],rec['cost_raw']
            for k in NAMES:assert iv(rec['values'][k])==values[k,i,c];checks['utility_values']+=1
            for a,b in pairs:assert iv(rec['deltas'][a+'-'+b])==deltas[a,b,i,c];checks['utility_differences']+=1
        negative_states=[i for i in range(n) if deltas['repair','belief_only',i,0][1]<0]
        negative_aug=[(i,c) for i,c in domain if deltas['repair','belief_only',i,c][1]<0]
        checks['worlds'].append({'world':wi,'repair_vs_belief_negative_states':negative_states,
            'repair_vs_belief_negative_augmented':len(negative_aug),
            'repair_vs_joint_all_nonnegative':all(deltas['repair','joint',i,c][0]>=0 for i,c in domain),
            'repair_vs_original_all_nonnegative':all(deltas['repair','original',i,c][0]>=0 for i,c in domain),
            'repair_vs_joint_root_exact_zero':deltas['repair','joint',0,0]==(F(0),F(0))})
        for i in negative_states:
            delta=deltas['repair','belief_only',i,0]
            counterexamples.append({'world':wi,'state':i,'full_state':rows[i]['state'],'state_sha256':rows[i]['state_sha256'],
                'actions':{k:actions[k][i] for k in NAMES},'cost_zero_delta':{'lo':str(delta[0]),'hi':str(delta[1]),'display':[float(x) for x in delta]},
                'negative_cost_contexts':sorted(c for j,c in negative_aug if j==i),
                'new_endpoint_decimal_outward':law[wi]['rows'][i]['endpoint_decimal_outward'],
                'old_stored_endpoint_f64_le_hex':rows[i]['verifier_endpoint_f64_le_hex']})
    checks.update({'schema':'hepta.ndu-independent-environment-audit.v1','status':'PASS',
        'result_sha256':sha((HERE/'RESULT.json').read_bytes()),'audit_script_sha256':sha(Path(__file__).read_bytes()),
        'independent_utility_script_sha256':sha(utility_path.read_bytes()),
        'law_check':'100-digit directed full forward filtering vs 80-digit directed prefix/backward filtering',
        'utility_check':'exact Fraction simplex vertex enumeration vs greedy mass allocation',
        'refit':False,'new_native_calls':0,'new_model_calls':0,
        'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-started})
    assert checks['cpu_seconds']<60 and checks['wall_seconds']<60
    (HERE/'INDEPENDENT_AUDIT.json').write_text(json.dumps(checks,sort_keys=True,indent=2)+'\n')
    (HERE/'COUNTEREXAMPLES.json').write_text(json.dumps(counterexamples,sort_keys=True,indent=2)+'\n')
    print(json.dumps(checks,indent=2))


if __name__=='__main__':main()
