"""Replay composed state and validate a price edit through next use."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from . import provider as p


def posterior(b,a,o):
    k=.5+(.1,1.)[a];steady=.5/k
    prediction=steady+(b-steady)*math.exp(-k*(.4,.8)[a])
    l0,l1=((.85,.2),(.15,.8))[o]
    return prediction*l1/((1-prediction)*l0+prediction*l1)


def mutation(r,name,op,payload):
    return dict(op=op,request_id=name,expected_revision=r['revision'],expected_generation=r['generation'],payload=payload)


def encode(r,name,a,o):
    x=[round(v*p.Q) for v in (a,o,(.4,.8)[a],(0.,5.)[a],(0.,3.02)[a],8.)]
    return mutation(r,name,'encode',dict(input_features_q24=x,input_digest=p.input_digest(x),
        encoder_digest=r['model_identity'],bridge_request_id=name))


def qualify(out):
    out.mkdir(parents=True,exist_ok=False);db=out/'state.sqlite'
    provider=p.Provider(db);scope=dict(principal='local-provider',run='qualified',cell='shared')
    r=provider.initialize(scope);identity=r['model_identity'];prior=.4;error=0.
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    command=[sys.executable,'-m','tools.hcsn.direct_programmed_stem_20261227.r2.provider','--db',str(db),'--scope','qualified']
    for i in range(24):
        a,o=(i//2)%2,(i*i+i//3)%2;request=encode(r,f'event:{i}',a,o)
        r=provider.mutate(request,scope);prior=posterior(prior,a,o)
        error=max(error,abs(prior-r['posterior'][1]));assert error<2e-14
        cold=subprocess.run(command,input=p.journal.canonical({'op':'read'})+'\n',text=True,capture_output=True,env=env,timeout=30)
        assert cold.returncode==0,(cold.stdout,cold.stderr)
        restored=p.strict_json(cold.stdout)
        assert all(restored[k]==r[k] for k in ('posterior','feature_vector_q24','spent_utility','generation','revision'))
    old=r;proposal=provider.mutate(mutation(r,'propose','propose_cost',{'coefficients':[0.,.1,.02,.5]}),scope)
    assert not proposal['adopted'] and provider.read(scope)['feature_vector_q24']==old['feature_vector_q24']
    adopted=provider.mutate(mutation(proposal,'adopt','adopt',{'candidate_id':proposal['candidate_id']}),scope)
    assert adopted['generation']==2 and adopted['model_identity']!=identity
    assert adopted['posterior']==old['posterior'] and adopted['spent_utility']==old['spent_utility']
    assert adopted['root_values']!=old['root_values']
    used=provider.mutate(encode(adopted,'use-edited',1,1),scope)
    rolled=provider.mutate(mutation(used,'rollback','rollback',{'target_revision':24}),scope)
    assert rolled['generation']==3 and rolled['model_identity']==identity
    assert rolled['posterior']==used['posterior'] and rolled['spent_utility']==used['spent_utility']
    assert provider.mutate(request,scope)==old
    bad=encode(rolled,'bad-id',0,0);bad['payload']['bridge_request_id']='other'
    head=provider.store.read(scope)
    try:provider.mutate(bad,scope)
    except ValueError:pass
    else:raise AssertionError('mismatched inner identity accepted')
    assert provider.store.read(scope)==head
    result=dict(schema='hepta.hcsn.provider-requalification.v1',passed=True,source_contract=p.source_contract(),
        model_identity=identity,independent_posterior_events=24,cold_process_restores=24,max_posterior_error=error,
        generations=[1,2,3],weight_rollback_preserves_current_state_and_cost=True,historical_retry_exact=True,
        mismatched_inner_request_rejected=True,audit=provider.store.audit(scope),
        prior_execution='Earlier five-group local run passed; files lost during scratch cleanup. This is a fresh retained run.')
    provider.close();(out/'QUALIFICATION.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',required=True)
    result=qualify(Path(parser.parse_args().out));print(json.dumps({'passed':result['passed']}))
