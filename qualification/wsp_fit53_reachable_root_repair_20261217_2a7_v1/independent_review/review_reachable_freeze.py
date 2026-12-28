"""Static and byte-identity review; never imports any scientific phase module."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path('/tmp/hepta-reachable-root-repair-2a7-v1')
OUT = Path('/tmp/hepta-literature-postcutoff-20261217/reachable_freeze_review')
EXPECTED = '202bec78bee62913d845d619fb31fd7c11870f3749053a422d84037f0ea34e91'


def sha(value):
    return hashlib.sha256(value).hexdigest()


def main():
    ledger = []
    def load(name):
        raw = (ROOT/name).read_bytes()
        ledger.append({'path':name,'bytes':len(raw),'sha256':sha(raw)})
        return raw
    raw = load('PROTOCOL_FROZEN.json')
    assert sha(raw) == EXPECTED
    p = json.loads(raw)
    assert p['new_alpha'] == p['new_worlds'] == p['new_entropy'] == 0
    assert p['arms'] == ['root_selected','saved_gate']
    mraw = load('INPUT_MANIFEST.json')
    assert sha(mraw) == p['input_manifest_sha256']
    manifest = json.loads(mraw)
    assert len(manifest['files']) == 287
    for row in manifest['files']:
        path = Path(row['path'])
        assert not path.is_absolute() and '..' not in path.parts
        b = load(row['path'])
        assert (len(b),sha(b)) == (row['bytes'],row['sha256'])
    trees = {}
    for name,pin in p['source_pins'].items():
        raw = load(name)
        assert sha(raw) == pin
        trees[name] = ast.parse(raw,filename=name)
    assert len(trees) == 15
    declared = [('WORLD_SCOPE.json','world_scope_sha256'),
        ('NUMERIC_PROFILE_FROZEN.json','numeric_profile_sha256'),
        ('CONTROL_QUALIFICATION.json','control_qualification_sha256'),
        ('ROOT_REPAIR_PROOF_ZH.md','proof_sha256'),('DESIGN_REVIEW_ZH.md','design_sha256'),
        ('RESOURCE_DECISION.json','resource_decision_sha256')]
    for name,key in declared:
        assert sha(load(name)) == p[key]
    scope = json.loads((ROOT/'WORLD_SCOPE.json').read_bytes())
    worlds = scope['worlds']
    assert len(worlds) == 161 and len({w['key'] for w in worlds}) == 161
    assert sum(w['states'] for w in worlds) == 71433
    assert sum(w['states'] for w in worlds if w['stratum'] == 'new128') == 57981
    offset = 0
    for w in worlds:
        assert w['offset'] == offset and 0 <= w['root'] < w['states']
        offset += w['states']
    limits = p['limits']
    assert limits['candidates_per_arm'] == 4 and limits['solver_calls'] == 8
    assert limits['candidate_actor_calls'] == 71433*8 == 571464
    assert limits['total_actor_calls'] == 71433*9 == 642897
    assert limits['direct_representation_calls'] == 71433
    assert limits['value_passes'] == 161*2*8 == 2576
    assert limits['value_updates'] == 71433*2*8 == 1142928
    assert limits['comparison_constraints']+2*limits['groups_per_problem']+1 == limits['total_constraints'] == 28673
    for name in ['evidence_io.py','reach_constraints.py','replay.py','run_once.py','solver_worker.py',
                 'supervise_once.py','prepare_protocol.py','qualify_controls.py']:
        assert not any(isinstance(n,ast.ImportFrom) and n.module == '__future__'
                       for n in ast.walk(trees['source/'+name]))
    checks = json.loads((ROOT/'CONTROL_QUALIFICATION.json').read_bytes())
    assert checks['status'] == 'PASS' and checks['scientific_attempt'] is False
    for name,pin in checks['source_pins'].items():
        assert p['source_pins']['source/'+name] == pin
    report = {'schema':'independent-root-repair-freeze-review-v1',
        'status':'PASS_CONDITIONAL_STATIC_REVIEW','protocol_sha256':EXPECTED,
        'verified_input_files':287,'AST_parsed_frozen_source_files':15,
        'frozen_worlds':161,'frozen_states':71433,'declared_actor_cap':642897,
        'candidate_actor_cap':571464,'separate_representation_cap':71433,
        'mathematical_findings':[
            'Per-law A selects a single whole baseline value vector by root maximum; it is not a statewise maximum envelope.',
            'B uses saved common policy values; same-state safe nonemptiness does not imply hidden/mask alias or fixed-head feasibility.',
            'Candidate-own occupancy identity is valid on the exact normalized finite DAG; nonnegative teacher advantages on own reach are sufficient, not necessary.',
            'Both-law reach union and fixed witnesses are additional conservative restrictions; their failure does not prove the root objective impossible.',
            'Same hidden49 bytes and legal mask determine final score order for this fixed Actor; different legal masks are kept separate.',
            'STOP cannot have a positive margin over both legal unsafe opposite terminal scores; zero-logit first-index ties can still select STOP.',
            'Convex polynomial feasibility is checked with exact rational coefficients; float solver status and dual residuals are not infeasibility theorems.',
            'F32 storage is frozen once before full original FP64 Actor evaluation; ideal cast bound does not replace actual score-margin checks.',
            'Every measured candidate is evaluated at all 161 by 2 roots; nonroot regressions and local negative advantages remain separately reportable.',
            'Complete parent fallback restores only parent values and cannot be described as passing the stronger root floor.',
            'Old33 FP64 parent values are valid for F32 parent only through verified identical saved actions and exact Bellman substitution.',
            'Unreplayed finite endpoints after continuous or rounded failure have unknown model quality; failure is not evidence of poor task utility.'
        ],
        'resource_and_integrity_findings':[
            'Finite two-arm budget, create-only launch and claim, source/input/declaration checks before and after execution, separate original numeric profile.',
            'Supervisor monitors one owned process group at 0.1 second intervals; resource peaks are sampled, not an instantaneous hardware proof.',
            'One solver per allowed round; no timeout retry, trust/radius relaxation, additional world or candidate selection against fresh data.'
        ],
        'not_certified':['Global feasibility or optimality of neural root-value improvement',
            'Generalization to an unknown law or unseen market data','Full-F32 inference arithmetic',
            'General recursive NDU monotonicity or production admission','Cross-host request ownership or adversarial same-UID isolation'],
        'new_scientific_process_imports':0,'new_Actor':0,'new_represent':0,'new_solver':0,
        'new_policy_DP':0,'new_worlds_or_entropy':0,'notes':'Proof review is independent reasoning; byte/AST checks do not constitute a formal proof assistant.'}
    OUT.mkdir(exist_ok=False)
    for name,value in [('REVIEW.json',report),('READ_LEDGER.json',{'files':ledger,
        'audit_source_sha256':sha(Path(__file__).read_bytes()),'original_code_imported':False})]:
        (OUT/name).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'protocol':EXPECTED,'files_hashed':len(ledger),
                      'input_files':287,'sources':15,'new_Actor':0,'new_solver':0}))


if __name__ == '__main__':
    main()
