"""Metadata-only finalization after preserving the ENOSPC zero-byte attempt."""
from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent
B=R.parent
def identity(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(name,o):
    with (R/name).open('xb') as f:f.write((json.dumps(o,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode())
files=json.loads((R/'FILE_IDENTITIES.json').read_bytes())
audit=json.loads((R/'SAVED_ARCHIVE_REVIEW.json').read_bytes())
published=json.loads((B/'root_full_ndu_plan_publication_v1/GIT_MANIFEST.json').read_bytes())
intersection=sorted({f['path'] for f in files['files']} & {f['path'] for f in published['files']})
assert not intersection and len(files['files'])==36 and audit['passed']
source=[r for r in files['files'] if r['relative'].startswith('source/')]
assert len(source)==13 and sum(r['our_original_same'] is True for r in source)==12
coverage=[]
for f in files['files']:
    n=f['relative']
    if n.endswith('.zip'):scope='complete ZIP bytes and every member SHA256/CRC/length/EOF; saved data only'
    elif n.endswith('ARCHIVE_REPORT.json'):scope='complete JSON parsed and every member independently verified against ZIP'
    elif n=='pre_freeze_resource_r0/run_once.py':scope='full current supervisor read, complete diff to preserved old version, full original byte identity'
    else:scope='complete text semantic read; exact bytes and Git blob verified'
    coverage.append(dict(f,review_scope=scope))
put('READ_COVERAGE.json',{'fixed_head':files['fixed_head'],'all_36_git_originals_read':True,'members':coverage,'additional_source_read':{
 'path':'experiments/multimodal_output_portfolio/four_modal_training_20261227/recovery_source_v2r2/source/core/modal_finite_objective.py',
 'bytes':11530,'sha256':'a096270455fcc76bf3c129ea142dd29d24467883d26085dca9746b952381e8f9',
 'semantic_scope':'fee_identity lines21-44 and aggregate lines138-178; pin matched frozen SOURCE_PINS'},
 'our_pending_publication_file_count':len(published['files']),'overlap_with_36_concurrent_paths':intersection})
put('CANONICAL_INDEX.proposed.json',{
 'schema':'ndu.full-pullback.canonical-locations.proposed.v1','root_decides_publication':True,
 'do_not_move_or_overwrite_originals':True,
 'canonical_final_theory_and_original_qualification':{
  'prefix':'experiments/multimodal_output_portfolio/positive_kernel_finite_horizon_v1/full_ndu_pullback_v1',
  'source_manifest_sha256':'9418cd0e759feff6ca87ee32eacedd28d0c78715d483e46ea8076376e3f3e113',
  'final_theory_sha256':'a00a272184ae1d70e6f6e1ca7be78acf20dba9abe80d96ac2ff5294f151f5be3',
  'actual_archive_sha256':'634431c9a4a5bd48213db6bdae48a8cdee2e835ecc552d41fae798283867aa31',
  'actual_supervisor_wall_seconds':17.299336525999024},
 'concurrent_fee_guard_and_distinct_qualification':{
  'prefix':'experiments/multimodal_output_portfolio/full_ndu_pullback_20261227','fixed_commit':files['fixed_head'],
  'source_manifest_sha256':'69c598a56272066c790f74b234f907730cf947507e7eafc674827a33aa643143',
  'failed_archive_relative':'ACTUAL.original.zip','failed_archive_sha256':'ff6656bd0ab41e3c2bda93cc5a9464640cf07bcb137dd4af8958ca65d0b7c644',
  'success_archive_relative':'pure_actual_v2/ACTUAL.original.zip','success_archive_sha256':'faf2f4036012a49b45cb799a3fcd4ef6ca4d80370c6a9b1b73dc552759b984ca',
  'actual_supervisor_wall_seconds':13.91492128200116,'theory_is_earlier_snapshot':True,
  'test_source_outside_13_member_manifest':True,'four_fee_tests_original_execution_controls_present':False},
 'future_merged_vector_revision':{'status':'NOT_CREATED_NOT_AUTHORIZED',
  'suggested_source_delta':'409-byte cross-row fee admission guard from concurrent mm4_live_reverse',
  'retain_original_final_theory_and_dependency_pins':True,'fresh_live_vector_qualification_still_required':True,
  'no_extra_pure_science_needed_to_resolve_directory_identity':True},
 'history_counts':{'successful_pure_child_runs':2,'concurrent_pre_child_disk_rejections':1,
  'cases_per_success':10,'checks_per_success':133,'named_requests_per_success':89,
  'complete_returns_per_success':80,'expected_rejections_per_success':9,
  'distinct_scientific_return_contents':2592,'actual_live_vector_runs_in_these_packages':0}})
put('REVIEW.json',{
 'schema':'repo-audit.concurrent-full-ndu.review.v1','fixed_base':files['fixed_base'],'fixed_head':files['fixed_head'],
 'fixed_commits':8,'files_fully_read':36,'bytes_in_git_originals':sum(f['bytes'] for f in files['files']),
 'determinate_blocker_to_preserving_and_merging_histories':False,
 'cross_row_fee_patch_recommended_for_next_isolated_revision':True,
 'sealed_originals_modified':False,'candidate_imports':0,'candidate_calls':0,'unit_test_runs':0,
 'new_scientific_runs':0,'H_calls':0,'Git_mutations':0,'later_concurrent_head_reviewed':False,
 'archive_review':identity(R/'SAVED_ARCHIVE_REVIEW.json'),'archive_checks':audit['check_count'],
 'findings':[
  {'id':'F01','kind':'beneficial_minimal_source_fix','detail':'Two full fee contracts and shared price-rule identities checked before native/terminal work; different realized row costs remain legal.'},
  {'id':'F02','kind':'execution_evidence_not_present','detail':'Four fee-prefix unittest source exists, but exact execution controls/logs absent in fixed36 or either concurrent archive. Pure133 does not import live source.'},
  {'id':'F03','kind':'documentation_snapshot','detail':'Concurrent THEORY equals earlier draft and omits three paragraphs present in final MF9418 documentation. Keep both; final theory remains canonical with guard addendum.'},
  {'id':'F04','kind':'metadata_ABI_change','detail':'source_count replaces count; several descriptive fields absent. Actual runner consumes members and succeeds; no blanket drop-in for external consumers.'},
  {'id':'F05','kind':'distinct_actual_provenance','detail':'Two successful pure child runs plus concurrent0childdiskfailure. All2592record bytes equal, but paths/source manifests/control/status/archive identities differ.'},
  {'id':'F06','kind':'future_live_admission_obligation','detail':'Equal rule SHA strings do not prove fees recomputed from frozen observations; original fee admission and fresh-session requirements remain.'}],
 'claims_excluded':['No full-vector qualification','No whole-model gradient or hard-codec derivative','No foundation encoder execution','No missing four-test execution promoted to pass','No review of9bb4aecb or later head'],
 'source_diff':identity(R/'diffs/source__mm4_live_reverse.py.patch'),'pending_parent_paths_overlap':intersection})
put('LOCAL_READ_EVENTS.json',{'source_only':True,'git_reads_fixed_commit_only':True,
 'read_parser_correction':{'original_error':'AttributeError: str object has no attribute get',
  'scope':'Initial metadata unwrapping assumed content list; nested Git connector content was JSON string.',
  'corrected_by':'Explicit string/list branch in extract_readonly.py; no original changed.'},
 'archive_readonly_execution':{'tool_session_id':51459,'exit_code':0,'passed':True,'checks':21571},
 'finalizer_write_failure':{'error':'workspace free0 ENOSPC','partial':'finalize_review.py','bytes':0,'preserved':True},
 'recovery':'Only derived check table compressed losslessly, validated all uncompressed bytes; no scientific source or evidence removed.',
 'no_candidate_or_unit_test_reexecution':True})
members=[{'name':p.relative_to(R).as_posix(),**identity(p)} for p in sorted(R.rglob('*')) if p.is_file()]
put('INDEX.json',{'schema':'repo-audit.concurrent-full-ndu.delivery-index.v1','members':members,'count':len(members)})
handoff={'schema':'repo-audit.concurrent-full-ndu.handoff.v1','root':str(R),
 'fixed_head':files['fixed_head'],'fixed_base':files['fixed_base'],
 'scope':'All36 concurrent Git files, full13 source review, exact original13-source comparison, both concurrent ZIPs and root original successful ZIP; no candidate calls.',
 'review':{'path':str(R/'REVIEW_ZH.md'),**identity(R/'REVIEW_ZH.md')},
 'structured_review':{'path':str(R/'REVIEW.json'),**identity(R/'REVIEW.json')},
 'saved_archive_review':{'path':str(R/'SAVED_ARCHIVE_REVIEW.json'),**identity(R/'SAVED_ARCHIVE_REVIEW.json')},
 'canonical_proposal':{'path':str(R/'CANONICAL_INDEX.proposed.json'),**identity(R/'CANONICAL_INDEX.proposed.json')},
 'index':{'path':str(R/'INDEX.json'),**identity(R/'INDEX.json')},
 'important_boundary':'133-check scalar qualification does not execute changed live fee guard; four unittest pass claim lacks original controls in fixed36.',
 'merge_recommendation':'Preserve both histories; zero path overlap with pending231. Future isolated vector revision may inherit guard with its own source/actual binding; do not overwrite either frozen package.',
 'candidate_runs':0,'new_H_or_Git_writes':0}
put('HANDOFF.json',handoff)
print(json.dumps({'HANDOFF':identity(R/'HANDOFF.json'),'INDEX':identity(R/'INDEX.json'),'indexed_files':len(members),'root_pending_files':len(published['files']),'path_overlap':intersection,'review':identity(R/'REVIEW_ZH.md')},indent=2))
