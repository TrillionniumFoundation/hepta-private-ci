"""Verify the retained inconclusive result without running a model or LP."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'MANIFEST.json').read_text())
    for e in manifest['files']:
        b=(root/e['path']).read_bytes()
        assert len(b)==e['bytes'] and hashlib.sha256(b).hexdigest()==e['sha256'],e['path']
    result=json.loads((root/'RESULT.json').read_text())
    plan=(root/'PLAN.json').read_bytes()
    assert result['plan_sha256']==hashlib.sha256(plan).hexdigest()
    assert result['status']=='COMPLETED' and result['optimizer_calls']==1
    assert result['model_calls']==result['owner_calls']==result['new_draws']==0
    assert not result['fresh64_accessed'] and result['inputs_unchanged']
    assert result['forced_states']==394 and result['action_constraints']==631
    assert result['minimax']['status']==0 and result['minimax']['objective']==0
    assert not result['native_fixed_b_root_optimality_impossible']
    assert 'uniform_root_regret_lower_exact' not in result and not result['candidate_created']
    certificate=json.loads((root/'NATIVE_CERTIFICATE.json').read_text())
    assert not certificate['action_support']
    assert all(F(x)==0 for x in certificate['stationarity'])
    assert F(certificate['strict_contradiction'])==0
    assert not certificate['certified_native_q_target_impossible']
    prefixes=json.loads((root/'FORCED_PREFIXES.json').read_text())
    states=prefixes['states'];assert len(states)==394 and len(prefixes['descriptions'])==631
    locations={(x['ordinal'],x['native_state_index']):x for x in states.values()}
    assert len(locations)==394
    for sid,node in states.items():
        assert int(sid)==node['global_state_index']
        path=node['canonical_path']
        assert path[0]==0 and path[-1]==node['native_state_index'] and len(path)==len(set(path))
        assert 0<F(node['canonical_probability_lower'])<=1
        if node['decision_capable']:assert F(node['strict_optimal_gap'])>0
        if len(path)==1:assert node['canonical_parent'] is None
        else:assert node['canonical_parent']==path[-2]
        for state in path:assert (node['ordinal'],state) in locations
    for d in prefixes['descriptions']:assert str(d[0]) in states
    print(json.dumps({'status':'PASS','files':len(manifest['files']),
        'forced_states':394,'action_constraints':631,'native_contradiction':'0',
        'root_impossibility_proved':False,'root_feasibility_proved':False,
        'new_model_calls':0,'new_optimizer_calls':0,'full_graph_independent_replay':False}))


if __name__=='__main__':main()
