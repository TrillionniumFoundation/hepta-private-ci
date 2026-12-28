"""Qualify budget-constrained publication and read-only reconciliation."""
import argparse
import copy
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import traceback
from . import provider as p
from . import readback

MODULE='tools.hcsn.direct_programmed_stem_20261227.r2.provider'
READBACK='tools.hcsn.direct_programmed_stem_20261227.r2.readback'
ENV=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')


def scope(name):return dict(principal='local-provider',run=name,cell='shared')


def wire(r,name,a,o,budget,power=None,resource=None):
    profile=p.bf.action_profile(p.CONTRACT['action_profiles'][a])
    x=[a*p.Q,o*p.Q,round(profile[0]*p.Q),round((profile[1] if power is None else power)*p.Q),
       round((profile[2] if resource is None else resource)*p.Q),budget]
    return dict(schema=p.BRIDGE,request_id=name,generation=r['generation'],encoder_digest=r['model_identity'],
        input_digest=p.input_digest(x),input_features_q24=x,expected_revision=r['revision'])


def normalized(w):
    return dict(op='encode',request_id=w['request_id'],expected_generation=w['generation'],
        expected_revision=w['expected_revision'],payload=dict(input_features_q24=w['input_features_q24'],
        input_digest=w['input_digest'],encoder_digest=w['encoder_digest'],bridge_request_id=w['request_id']))


def mutation(r,name,op,payload):
    return dict(op=op,request_id=name,expected_revision=r['revision'],expected_generation=r['generation'],payload=payload)


def scalar_step(prior,a,o):
    k=.5+(.1,1.)[a];steady=.5/k;pred=steady+(prior-steady)*math.exp(-k*(.4,.8)[a])
    l0,l1=((.85,.2),(.15,.8))[o];z=(1-pred)*l0+pred*l1
    return pred*l1/z,z


def independent_values(prior,costs,remaining,h):
    if remaining<0:return [None,None,None]
    if h==0:return [None,None,0.]
    roots=[]
    for a in range(2):
        cost=Fraction.from_float(costs[a])
        if cost>remaining:roots.append(None);continue
        gross=((.02,.35),(0.,1.25))[a];future=0.
        for o in range(2):
            b,z=scalar_step(prior,a,o)
            future+=z*max(v for v in independent_values(b,costs,remaining-cost,h-1) if v is not None)
        roots.append((1-prior)*gross[0]+prior*gross[1]-costs[a]+math.exp(-.1*(.4,.8)[a])*future)
    return roots+[0.]


def process(module,db,name,request):
    return subprocess.run([sys.executable,'-m',module,'--db',str(db),'--scope',name],
        input=p.journal.canonical(request)+'\n',text=True,capture_output=True,env=ENV,timeout=30)


def crash_checks(provider,db,out,group):
    s=scope('crash');r=provider.initialize(s,budget_q24=8*p.Q)
    for mode,code in (('before',73),('after',74)):
        original=wire(r,'crash:'+mode,1,0,8*p.Q);file=out/(mode+'.json')
        file.write_text(p.journal.canonical(normalized(original)))
        cmd=[sys.executable,'-m',__package__+'.qualify_budget_provider','--fault',mode,
             '--db',str(db),'--scope',s['run'],'--request',str(file)]
        run=subprocess.run(cmd,text=True,capture_output=True,env=ENV,timeout=30)
        assert run.returncode==code,(run.returncode,run.stdout,run.stderr)
        result=readback.read_original(db,s,original)
        assert result['found']==(mode=='after') and not result['executed']
        assert provider.read(s)['revision']==r['revision']+int(mode=='after')
        next_result=provider.mutate(normalized(original),s)
        assert next_result['revision']==r['revision']+1
        assert provider.mutate(normalized(original),s)==next_result
        r=next_result
    group('actual_composed_crashes_and_read_only_lookup',exit_codes=[73,74],
          committed_events=provider.store.audit(s)['committed_events'],duplicate_updates=0)


def extra_checks(provider,db,out,group):
    s=scope('edit');r=provider.initialize(s,budget_q24=8*p.Q);identity=r['model_identity']
    original=wire(r,'original',0,1,8*p.Q);missing=out/'missing.sqlite'
    absent=process(READBACK,missing,s['run'],original)
    assert absent.returncode==0 and not p.strict_json(absent.stdout)['found'] and not missing.exists()
    absent=readback.read_original(db,s,original);assert absent==dict(found=False,executed=False)
    first=provider.mutate(normalized(original),s)
    before=provider.store.read(s)
    found=process(READBACK,db,s['run'],original);assert found.returncode==0,found.stdout
    recovered=p.strict_json(found.stdout)
    assert recovered['found'] and not recovered['executed']
    assert recovered['original_response']['feature_vector_q24']==first['feature_vector_q24']
    assert provider.store.read(s)==before
    changed=copy.deepcopy(original);changed['input_features_q24'][0]=False
    bad=process(READBACK,db,s['run'],changed);assert bad.returncode==2
    proposal=provider.mutate(mutation(first,'cost-proposal','propose_cost',{'coefficients':[0.,.2,.1,.4]}),s)
    assert provider.read(s)['feature_vector_q24']==first['feature_vector_q24']
    adopted=provider.mutate(mutation(proposal,'cost-adopt','adopt',{'candidate_id':proposal['candidate_id']}),s)
    assert adopted['generation']==2 and adopted['posterior']==first['posterior']
    assert adopted['spent_utility_exact']==first['spent_utility_exact']
    used=provider.mutate(normalized(wire(adopted,'edited-use',0,0,8*p.Q)),s)
    assert p.bp.exact(used['spent_utility_exact'])==p.bp.exact(first['spent_utility_exact'])+Fraction.from_float(used['observed_cost'])
    rolled=provider.mutate(mutation(used,'cost-rollback','rollback',{'target_revision':0}),s)
    assert rolled['generation']==3 and rolled['model_identity']==identity
    assert rolled['posterior']==used['posterior'] and rolled['spent_utility_exact']==used['spent_utility_exact']
    assert provider.mutate(normalized(original),s)==first
    again=readback.read_original(db,s,original);assert again==recovered
    group('read_only_original_reconciliation_and_cost_edit',missing_db_not_created=True,
          absent_request_not_executed=True,type_changed_request_rejected=True,generations=[1,2,3],past_cost_preserved=True)
    s=scope('observed-overspend');bq=round(.01*p.Q);r=provider.initialize(s,budget_q24=bq)
    assert r['selected_action_q24']=='stop'
    r=provider.mutate(normalized(wire(r,'already-observed',0,1,bq,power=8.,resource=8.)),s)
    assert r['budget_margin']<0 and r['selected_action_q24']=='stop'
    assert r['budget_decision']['already_overspent'] and not r['quantized_policy']['feasible']
    assert r['event_count']==1 and r['profile_mismatches']==1
    group('realized_profile_mismatch_and_negative_budget',observed_cost=r['observed_cost'],
          remaining_budget_exact=r['remaining_budget_exact'],retained_physical_event=True)
    crash_checks(provider,db,out,group)


def qualify(out):
    out.mkdir(parents=True,exist_ok=False)
    report=dict(schema='hepta.hcsn.budget-provider-qualification.v1',passed=False,
        contract=p.source_contract(),groups=[])
    provider=None
    def group(name,**fields):report['groups'].append(dict(name=name,passed=True,**fields))
    try:
        db=out/'provider.sqlite';provider=p.Provider(db)
        grids=0;error=0.;regret=0.;s=scope('grid')
        provider.initialize(s,budget_q24=8*p.Q)
        state=provider.store.read(s)['state'];bank,skill,session,policies=p._restore(state,s)
        costs=skill.generation.tensors['cost'].tolist()
        for budget in (0.,.01999998,.02,.02000004,.04,.06,.35,.37,.5,1.,8.):
            for prior in (0.,.01,.1,.3,.4,.5,.7,.9,.99,1.):
                query=p.dynamics.start_session(skill,prior,p.journal.digest(s))
                result=p.bf.features(query,policies,p.bp.rational_payload(0),0.,round(budget*p.Q)/p.Q,0,64)
                reference=independent_values(prior,costs,Fraction(round(budget*p.Q),p.Q),3)
                assert all(-8*p.Q<=4*result['feature_vector_q24'][i]<=8*p.Q for i in (3,4,5,8))
                for label,value in zip(p.bp.ACTIONS,reference):
                    actual=result['root_values'][label];assert (actual is None)==(value is None)
                    if value is not None:error=max(error,abs(actual-value))
                assert error<3e-13
                assert p.bp.exact(result['quantized_policy']['max_cost_exact'])<=p.bp.exact(result['remaining_budget_exact'])
                regret=max(regret,result['q24_utility_regret']);grids+=1
        group('independent_scalar_budget_recursion',cases=grids,max_error=error,max_q24_regret=regret)
        episodes=[]
        for j,budget in enumerate((0.,.05,.5,8.)):
            bq=round(budget*p.Q);s=scope(f'episode-{j}');r=provider.initialize(s,budget_q24=bq);spent=Fraction(0);steps=0
            while r['selected_action_q24']!='stop':
                a=p.bp.ACTIONS.index(r['selected_action_q24']);remaining=p.bp.exact(r['remaining_budget_exact'])
                assert Fraction.from_float(costs[a])<=remaining
                r=provider.mutate(normalized(wire(r,f'step:{steps}',a,int(steps%3==0),bq)),s)
                spent+=Fraction.from_float(r['observed_cost']);steps+=1
                assert spent==p.bp.exact(r['spent_utility_exact']) and spent<=Fraction(bq,p.Q)
                assert r['profile_mismatches']==0 and len(r['feature_vector_q24'])==9
                if steps%7==0:
                    cold=process(MODULE,db,s['run'],{'op':'read'});assert cold.returncode==0,cold.stdout
                    restored=p.strict_json(cold.stdout)
                    assert restored['feature_vector_q24']==r['feature_vector_q24'] and restored['spent_utility_exact']==r['spent_utility_exact']
                assert steps<=64
            if steps==64:assert r['planning_horizon']==0
            episodes.append(dict(budget_q24=bq,steps=steps,spent_exact=r['spent_utility_exact'],horizon=r['planning_horizon']))
        group('actual_rolling_episodes_and_event_cap',episodes=episodes,profile_costs_exact=True)
        extra_checks(provider,db,out,group)
        report['passed']=True
    except BaseException:
        report['failure']=traceback.format_exc();raise
    finally:
        if provider is not None:provider.close()
        (out/'QUALIFICATION.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out')
    parser.add_argument('--fault',choices=['before','after'])
    for name in ('db','scope','request'):parser.add_argument('--'+name)
    args=parser.parse_args()
    if args.fault:
        instance=p.Provider(args.db)
        if args.fault=='before':
            def crash(sql):
                if sql.strip().upper()=='COMMIT':os._exit(73)
            instance.store.connection.set_trace_callback(crash)
        result=instance.mutate(p.strict_json(Path(args.request).read_text()),scope(args.scope))
        if args.fault=='after':os._exit(74)
        raise AssertionError('fault injection did not terminate the process')
    result=qualify(Path(args.out));print(json.dumps(dict(passed=result['passed'],groups=len(result['groups']))))
