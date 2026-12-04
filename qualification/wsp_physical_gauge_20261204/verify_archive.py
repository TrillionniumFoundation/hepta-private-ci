"""Verify the portable published identities and diagnosis summaries."""
import hashlib
import json
from pathlib import Path


def sha(b):return hashlib.sha256(b).hexdigest()


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'MANIFEST.json').read_bytes())
    for item in manifest['files']:
        b=(root/item['path']).read_bytes()
        assert len(b)==item['bytes'] and sha(b)==item['sha256'],item['path']
    a=json.loads((root/'primary/RESULT.json').read_bytes())
    b=json.loads((root/'independent/output/RESULT.json').read_bytes())
    assert a['plan_sha256']==sha((root/'primary/PLAN.json').read_bytes())
    assert b['plan_sha256']==sha((root/'independent/PLAN.json').read_bytes())
    assert b['primary_result_sha256']==sha((root/'primary/RESULT.json').read_bytes())
    assert a['status']=='PASS' and a['assertions']==a['passed']==139
    assert b['status']=='PASS' and b['assertions']==b['passed']==238
    assert all(x['passed'] for x in a['checks'])
    assert len(a['interventions'])==len(b['interventions'])==48
    assert len(a['gauge_samples'])==len(b['gauge_samples'])==6
    assert len(a['invariant_coordinates'])==len(b['invariant_coordinates'])==7
    assert sum(len(x['prior_outcomes']) for x in a['interventions'])==144
    for active in ('learned','reference'):
        for reset in ('learned','reference'):
            rows=[x for x in a['interventions'] if x['active']==active and x['reset']==reset]
            assert len(rows)==12
            tv=max(x['normalized_max_row_tv'] for x in rows)
            assert abs(tv-b['normalized_row_tv_maxima'][active+'/'+reset])<1e-11
    assert b['maximum_intervention_scalar_difference']<1e-11
    assert b['imports_primary_or_original_law'] is False
    assert b['imports_scipy_or_torch'] is False
    assert b['outward_machine_error_proof_claimed'] is False
    assert b['policy_calls']==b['optimizer_calls']==b['new_scenario_draws']==b['checkpoint_edits']==0
    assert a['effects']['policy_forwards']==a['effects']['optimizer_calls']==a['effects']['new_random_draws']==0
    assert a['effects']['fresh_model_pool_changed'] is False
    print(json.dumps({'status':'passed','manifest_files':len(manifest['files']),
        'primary_checks':139,'independent_checks':238,'hybrid_cases':48,
        'raw_private_input_replay':False,'new_policy_calls':0},sort_keys=True))


if __name__=='__main__':main()
