"""Index source-level assertions and generate an illustrative test lattice. No Rust execution."""
import json, re, sys
from pathlib import Path
from audit import SRC, run, data, check

def build(root, static):
    summary, rows = run(root, static)
    table = json.loads(data(static))
    src = data(root/(SRC+'cell_update_typed_journal_tests.rs')).decode()
    names = {x['name'].split('::')[-1] for x in summary['core_checks']}
    def part(a, b):
        check(a in src and b in src.split(a,1)[1], 'boundary')
        return src.split(a,1)[1].split(b,1)[0]
    def contains(fragment, *fields):
        check(all(field in fragment for field in fields), 'assertion or test shape')
    helper = part('fn exercise_proposals', 'fn exercise_typed')
    direct = part('fn exercise_typed', 'fn temporal_v2_update')
    typed = part('fn role_bound_v2_update', 'fn exercise_inference_only')
    deny = part('fn exercise_inference_only', 'fn inference_only_v2')
    mixed = src.split('fn mixed_update_proposals_preserve', 1)[1]
    capture = part('fn capture', 'fn update_request')
    contains(capture,'specs: owner.specs.clone()', 'owner.pending_inference', 'owner.snapshot',
        'owner.header.clone()', 'owner.head', 'owner.witness.current()', 'owner.length', 'owner.healthy',
        'journal_bytes: checked(std::fs::read', 'witness_bytes: checked(std::fs::read')
    req = re.findall(r'^ +\("([^"]+)", (\w+), \|r\|', helper, re.M)
    cand = re.findall(r'^ +\("([^"]+)", \|c\|', helper, re.M)
    check(len(req)==len(dict(req))==18 and len(cand)==len(set(cand))==14,'case inventory')
    contains(helper,'Ok(outcome)', 'for (name, error, change) in request_cases',
        'assert!(learner.requests.is_empty(), "{name}")', 'Err(error.clone())',
        'changed_definition.max_input_bytes -= 1', 'Err(IncompatibleBundle)',
        'for (name, change) in candidate_cases', 'assert_eq!(learner.requests, vec![request.clone()], "{name}")',
        'for bit in 0..8', 'Reply::AuthorityWire(grants)', 'Err(AuthorityPostureError::GrantRequested)')
    check(helper.count('capture(fixture, file_name, owner), before')==5,'durable checks')
    contains(mixed,'for spec in &table {', 'exercise_proposals(', 'crossed.scope = table[1].scope.clone()',
        'Err(CellExecutionError::ScopeMismatch)', 'assert!(learner.requests.is_empty())')
    contains(direct, 'exercise_proposals(', 'drop(owner)', 'let reopened = checked(open_typed',
        'assert_eq!(capture(&fixture, JOURNAL_FILE, &reopened), before)')
    check(direct.count('exercise_proposals(')==1 and direct.index('exercise_proposals(')<direct.index('drop(owner)'),'no reopened positive dispatch')
    contains(typed,'CellRoleV1::Predictor', 'CellFamilyV1::Prediction', 'exercise_typed(definition')
    modes = re.findall(r'CellUpdateModeV1::(\w+)', typed)
    check(['InferenceOnly']+modes==table['modes'],'modes')
    contains(deny,'for _ in 0..2', 'CellUpdateOutcomeV1::NoUpdate', 'CellUpdateOutcomeV1::Candidate',
        'assert!(learner.requests.is_empty())', 'owner = checked(open_typed', 'Err(CellExecutionError::InvalidInput)')
    check(deny.index('for _ in 0..2') < deny.index('propose_cell_update(') < deny.index('drop(owner)'),'denial loop')
    check(all(any(x.startswith(prefix) for x in names) for prefix in
        ('role_bound_v2_update','inference_only_v2','inference_only_mixed','mixed_update_proposals_preserve')),'PASS join')
    # Dimensions enumerate source scenarios, not observed runtime events or an admission requirement.
    groups=[]
    for row in table['matrix']:
        for role in row['roles']:
            for mode in table['modes']:
                block=mode=='InferenceOnly'
                predicted=row['family']=='Prediction' and role=='Predictor'
                states=['direct_before_reopen','direct_after_reopen','mixed_before_reopen','mixed_after_reopen']
                present=(states if block else states[:1]) if predicted else []
                groups.append(dict(family=row['family'], role=role, mode=mode,
                    expected_learner_calls_per_valid_request=int(not block),
                    typed_v2_assertions=present, typed_v2_unasserted=[x for x in states if x not in present]))
    check(len(groups)==68 and sum(len(x['typed_v2_assertions']) for x in groups)==7,'group count')
    return dict(source_assertions_only=True, runtime_event_counts_observed=False, required_for_adoption=False,
        hcsn_kernel_tested=False, reply_kinds=['NoUpdate','Candidate'],
        valid_request_cases=groups,
        helper_cases=dict(before_dispatch=dict(request_changes=dict(req), definition_change='IncompatibleBundle'),
             after_dispatch=dict(candidate_changes=cand, single_grant_bits=8),
             crossed_mixed_partition='ScopeMismatch', durable_capture_includes_journal_and_witness_bytes=True),
        pass_rows_read=len(rows))
if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]).absolute(),Path(sys.argv[2]).absolute()),indent=2,sort_keys=True))
