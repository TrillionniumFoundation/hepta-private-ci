"""Verify compact comparison evidence; does not rerun models or fit weights."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
PINS={
    'training_evidence/PLAN.json':'17375b844c994c5f275cca87df849d24d4fc6a148a9c76c427a7021ac5445f87',
    'training_evidence/RESULT.json':'3bc9b4be1273412e0aa722ddfbb9c1efa0b892c9d7eb762cd24c6b0e64f8274e',
    'native_evidence/PLAN.json':'491c9aa67ecd1a71f2acda8b84f61e3292d9d0633cdc82fdce5e6b406a9badb5',
    'native_evidence/RESULT.json':'e5a9eb2c6a4ad670beec0b123e5cac7ae5d80f9f0cb4e9a31251b9b667111fff',
}
data={}
for name,digest in PINS.items():
    raw=(HERE/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==digest
    data[name]=json.loads(raw)
training=data['training_evidence/RESULT.json'];native=data['native_evidence/RESULT.json']
assert training['status']=='COMPLETED_REQUIRES_NATIVE_COMPARISON'
assert native['status']=='COMPLETE_BOTH_CANDIDATES_RETAINED' and native['native_calls']==64
assert native['inputs_unchanged'] and not native['fresh64_accessed']
assert native['new_optimizer_calls']==native['new_draws']==0
for method,negative,unresolved,violations in [('fista',101,15,58),('adam',125,11,74)]:
    t=training['methods'][method];r=native['methods'][method];worlds=r['worlds'];s=r['summary']
    assert t['steps']==50000 and t['stop']=='MAX_STEPS'
    assert t['initial_displacement_zero'] and not t['lp_solution_or_candidate_read']
    e=t['serialized_exact_check'];assert e['changed_words']==147 and e['protected_words']==4177
    assert e['budget_exact'] and e['exact_constraints']==31040 and e['exact_violations']==violations
    assert e['all_non_network_fields_fixed'] and not e['final_exact_gate']
    assert len(r['calls'])==32 and len(worlds)==64
    assert [w['ordinal'] for w in worlds]==list(range(64)) and sum(w['states'] for w in worlds)==29215
    for key in ('lo','hi'):
        assert sum((F(w['native']['root_gross_gain'][key]) for w in worlds),F())/64==F(s['native_mean_root_gain'][key])
        assert sum((F(w['independent_root_gain'][key]) for w in worlds),F())/64==F(s['independent_mean_root_gain'][key])
    assert sum(w['native']['certified_negative_states'] for w in worlds)==s['native_negative_states']==negative
    assert sum(w['native']['unresolved_states'] for w in worlds)==s['native_unresolved_states']==unresolved
    assert sum(w['independent_negative_states'] for w in worlds)==s['independent_negative_states']==negative
    assert sum(w['independent_unresolved_states'] for w in worlds)==s['independent_unresolved_states']==unresolved
    assert not s['all_state_retention']
    assert sum(w['changed_actions'] for w in worlds)==s['changed_actions']
    assert all(c['exit_code']==0 and c['child_reaped'] for c in r['calls'])
print(json.dumps({'status':'PASS_COMPACT_EVIDENCE_AND_AGGREGATES','fixed_files':len(PINS),
                  'worlds':128,'model_calls':0,'optimizer_calls':0,
                  'full_graph_reexecution_claimed':False},sort_keys=True))
