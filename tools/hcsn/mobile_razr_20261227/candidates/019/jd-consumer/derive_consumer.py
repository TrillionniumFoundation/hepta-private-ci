from pathlib import Path
import argparse, ast, hashlib, json, difflib

parser=argparse.ArgumentParser(description='Derive the exact consumer from the frozen018 source.')
parser.add_argument('--out',type=Path,help='Create a new independent reproduction directory; omit only while editing the candidate.')
args=parser.parse_args()

ROOT = Path(__file__).resolve().parent
PARENT = ROOT / 'reference/controller018/ordinary_hcsn_jd_workflow.py'
EXPECTED = 'cf864e61f4f970dd5b8b08af15ee4c3de96cc30d0ce9812ce5de3def76984bb0'
raw = PARENT.read_bytes()
assert hashlib.sha256(raw).hexdigest() == EXPECTED
source = raw.decode()

def replace(old, new):
    global source
    assert source.count(old) == 1, old[:100]
    source = source.replace(old, new)

helper = (ROOT / 'new_round_helpers.pyfrag').read_text()
replace('def _policy(data,base,b,terminal,w,query,observe):', helper + '\n\ndef _policy(data,base,b,terminal,w,query,observe):')
replace("if e.get('kind') in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded'):",
        "if e.get('kind') in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded',\n          'unclaimed_home_proposal_retired_for_new_round'):")
replace('home_recovery=None;home_discards=0;authentication_attempts=0;authentication_commits=0',
        'home_recovery=None;home_discards=0;authentication_attempts=0;authentication_commits=0\n    new_home_round=None;home_retirements=0;last_commit=None')
replace("            winner=_group(block,state,ax,query,w['owner_request'],terminal.get('max_model_rounds'),actions,commits,w.get('error'))",
        "            if new_home_round is not None and new_home_round['stage'] in ('retired','read'):\n                _home_new_round_numeric(new_home_round,block,ax,b)\n            winner=_group(block,state,ax,query,w['owner_request'],terminal.get('max_model_rounds'),actions,commits,w.get('error'))")
replace("        if kind in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded'):\n            need(home_discards==0 and returned is None,'JD_HOME_ONE_UNCLAIMED_DISCARD')",
        "        if kind=='unclaimed_home_proposal_retired_for_new_round':\n            need(home_recovery is None and home_discards==0 and home_retirements==0 and returned is None,\n              'JD_HOME_ONE_DISTINCT_RETIREMENT')\n            new_home_round=_home_retired_proposal(data,base,b,pending,e,observe,state,decisions,actions,commits,last_commit)\n            home_retirements=1;pending=None;seen_roles.remove('OPEN_SEARCH');next_role='OPEN_SEARCH'\n        elif kind=='fresh_home_new_round_read':\n            need(pending is None and returned is None,'JD_NEW_HOME_READ_WITHOUT_PENDING_INPUT')\n            _home_new_round_read(new_home_round,e,observe,w['owner_request'],state,decisions,actions,commits)\n            if not new_home_round['ready_flag']:\n                need(index==len(events) and w.get('error') is not None,'JD_NEW_HOME_UNREADY_TERMINATES')\n        elif kind=='new_home_round_proposal_selected':\n            need(returned is None,'JD_NEW_HOME_SELECTION_BEFORE_RETURN')\n            _home_new_round_selected(new_home_round,e,pending,b,state,decisions,actions,commits)\n        elif kind=='new_home_round_dispatch_admitted':\n            need(returned is None,'JD_NEW_HOME_ADMISSION_BEFORE_RETURN')\n            _home_new_round_admitted(new_home_round,e,pending,b)\n        elif kind in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded'):\n            need(new_home_round is None and home_discards==0 and returned is None,'JD_HOME_ONE_UNCLAIMED_DISCARD')")
replace("need(pending is None and returned is None and actions==0 and commits==0,",
        "need(new_home_round is None and pending is None and returned is None and actions==0 and commits==0,")
replace("            _home_return_deadline(home_recovery,pending[0]['role'],returned[1])",
        "            _home_return_deadline(home_recovery,pending[0]['role'],returned[1])\n            _home_new_round_returned(new_home_round,pending,returned)")
replace("            commits+=1\n            if winner['role']=='DISMISS_AUTHENTICATION':",
        "            annotated='verified_effect_attempt_id' in e\n            if annotated:need(e['verified_effect_attempt_id']==returned[1]['attempt_id'],'JD_VERIFIED_EFFECT_ATTEMPT_JOIN')\n            last_commit={'role':winner['role'],'observation_id':last_read[0]['observation_id'],\n              'attempt_id':returned[1]['attempt_id'],'state_sha256':float_hash(state),'annotated':annotated}\n            commits+=1\n            if new_home_round is not None and winner['role']=='OPEN_SEARCH':\n                need(new_home_round['stage']=='returned','JD_NEW_HOME_COMMIT_AFTER_ORIGINAL_RETURN')\n                new_home_round['stage']='committed'\n            if winner['role']=='DISMISS_AUTHENTICATION':")
replace("decisions<=3+home_discards+authentication_attempts,'JD_ORIGINAL_PARENT_COUNTERS')",
        "decisions<=3+home_discards+home_retirements+authentication_attempts,'JD_ORIGINAL_PARENT_COUNTERS')")
replace("        need(actions==decisions-home_discards and commits==decisions-home_discards-1 and w.get('status')=='partial' and w.get('error') is None,'JD_COMPLETE_QUERY_PARTIAL_RESULT_COUNTS')",
        "        need(actions==decisions-home_discards-home_retirements and commits==decisions-home_discards-home_retirements-1 and w.get('status')=='partial' and w.get('error') is None,'JD_COMPLETE_QUERY_PARTIAL_RESULT_COUNTS')\n        if new_home_round is not None:need(new_home_round['stage']=='committed','JD_NEW_HOME_RESULT_REQUIRES_ORIGINAL_COMMIT')")
replace("    else:need(w.get('result_candidate') is None,'JD_NO_UNJOINED_RESULT_CANDIDATE')",
        "    else:need(w.get('result_candidate') is None,'JD_NO_UNJOINED_RESULT_CANDIDATE')\n    if new_home_round is not None and result_ax is None:\n        need(w.get('error') is not None,'JD_NEW_HOME_INCOMPLETE_SEQUENCE_REQUIRES_FAILURE')")
replace("      'original_home_read_deadline_elapsed_ms':None if home_recovery is None else home_recovery['deadline'],",
        "      'original_home_read_deadline_elapsed_ms':None if home_recovery is None else home_recovery['deadline'],\n      'unclaimed_home_retirement_count':home_retirements,\n      'new_home_round_reads':0 if new_home_round is None else new_home_round['reads'],\n      'new_home_round_preparation_deadline_elapsed_ms':None if new_home_round is None else new_home_round.get('admission_deadline'),")
replace("              'JD_HOME_ONE_DISTINCT_RETIREMENT')\n            new_home_round=",
        "              'JD_HOME_ONE_DISTINCT_RETIREMENT')\n            need(integer(terminal.get('max_model_rounds')) and decisions<terminal['max_model_rounds'],\n              'JD_NEW_HOME_ORIGINAL_MODEL_ROUND_AVAILABLE')\n            new_home_round=")

ast.parse(source)
old_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
new_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
changed=[k for k in old_funcs if old_funcs[k]!=new_funcs[k]]
assert changed==['paths_for','_policy'], changed
destination=ROOT if args.out is None else args.out.resolve()
if args.out is not None:destination.mkdir(parents=False)
out=destination/'candidate/source/ordinary_hcsn_jd_workflow.py'
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(source)
(destination/'candidate.diff').write_text(''.join(difflib.unified_diff(raw.decode().splitlines(True),source.splitlines(True),fromfile='frozen018',tofile='candidate019-newround')))
report={'parent_sha256':EXPECTED,'candidate_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
        'changed_existing_functions':changed,'new_functions':sorted(set(new_funcs)-set(old_funcs)),
        'legacy_recovery_functions_ast_unchanged':all(old_funcs[k]==new_funcs[k] for k in old_funcs if k.startswith('_home_')),
        'phone_calls':0,'candidate_only':True}
(destination/'DERIVATION.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
