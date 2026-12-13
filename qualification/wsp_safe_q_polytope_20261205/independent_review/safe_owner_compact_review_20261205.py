"""Read-only independent arithmetic audit of two existing compact receipts.

Does not import producer, forward a model, or reread large native transcripts.
"""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path('/tmp/neuron_audit_safe_action_20261204_archive')
PATHS = [ROOT/'owner_qualification/RESULT.json', ROOT/'native_qualification/RESULT.json']
EXPECTED = ['0ebb1be4f201351a76911285fdacea30bf87542dc43835c617986d6ef844c2a7',
            '0e9d4518b737c27c7b7c38fcc6f1760d52b85aa0e8039bd1cb4e47e2ce732290']
blobs = [p.read_bytes() for p in PATHS]
assert [hashlib.sha256(x).hexdigest() for x in blobs] == EXPECTED
owner, native = [json.loads(x) for x in blobs]
quality = owner['quality']
worlds = quality['worlds']
assert len(worlds) == len(native['worlds']) == 64
assert len({w['world_id'] for w in worlds}) == 64
assert {w['ordinal'] for w in native['worlds']} == set(range(64))
assert all(json.dumps(w, sort_keys=True) == json.dumps(n['native_quality'], sort_keys=True)
           for w, n in zip(worlds, native['worlds']))
assert all(w['accepted'] and w['certified_negative_states'] == w['unresolved_states'] == 0
           and w['states_checked'] == w['states_enumerated'] for w in worlds)
states = sum(w['states_checked'] for w in worlds)
changes = sum(w['changed_actions'] for w in worlds)
assert states == quality['states_enumerated'] == owner['expected_states'] == 29215
assert changes == 1131
means = [sum((F(w['root_gross_gain'][side]) for w in worlds), F(0))/64
         for side in ('lo', 'hi')]
assert means == list(map(F, owner['exact_mean_of_native_world_bounds']))
assert means == list(map(F, native['native_mean_gain']))
bound = quality['uniform_cohort_mean_gross_gain']
assert F(bound['lo']) <= means[0] <= means[1] <= F(bound['hi'])
assert bound['lo'] > 0
assert quality['uniform_cohort_mean_net_gain'] == bound
assert quality['declared_edit_cost'] == quality['minimum_net_gain'] == 0
assert quality['all_state_net_noninferiority_claimed'] is False
assert quality['market_noninferiority'] is False
assert quality['environment_changed_by_candidate'] is False
assert quality['environment_reference_sha256'] == native['environment_reference_sha256']
assert sum(w['root_gross_gain']['lo'] > 0 for w in worlds) == 20
assert sum(w['root_gross_gain']['lo'] == w['root_gross_gain']['hi'] == 0 for w in worlds) == 44
assert len(owner['checks']) == 158 and all(x['passed'] for x in owner['checks'])
assert owner['cleanup']['reaped'] and owner['cleanup']['returncode'] == 0
assert owner['inputs_unchanged'] and not owner['active_model_modified'] and not owner['production_adoption']
assert owner['new_draws'] == owner['model_refits'] == 0 and not owner['fresh64_accessed']
assert owner['restored_overlay_sha256'] == owner['overlay']['sha256']
assert owner['owner_tool_calls'] == 1 and owner['rpc_count'] == 3
report = {
 'schema':'hepta.independent-compact-safe-owner-review.v1', 'status':'PASS',
 'finished_utc':datetime.now(timezone.utc).isoformat(),
 'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 'inputs':[{'path':str(p),'bytes':len(b),'sha256':h} for p,b,h in zip(PATHS,blobs,EXPECTED)],
 'scope':'Existing compact receipt arithmetic and field identity only; no native transcript/source replay, no model forward or fitting.',
 'worlds':64,'states':states,'changed_actions':changes,'positive_roots':20,'zero_roots':44,
 'exact_native_world_mean':list(map(str,means)),
 'owner_outward_mean':bound,'native_world_quality_field_identity':True,
 'qualified_cost_scope':'Uniform fixed TRAIN64 gross gain; edit cost declared zero. Action fees remain. No market or all-state net claim.',
 'restore_claim_scope':'Compared recorded inverse SHA to recorded original overlay SHA; did not reread remote inverse bytes.',
 'owner_checks_passed':158,'new_model_calls':0,'new_optimizations':0,'new_draws':0
}
out = Path(__file__).with_suffix('.RESULT.json')
with out.open('x') as f:
 json.dump(report,f,indent=2,ensure_ascii=False); f.write('\n')
print(json.dumps(report,ensure_ascii=False))
