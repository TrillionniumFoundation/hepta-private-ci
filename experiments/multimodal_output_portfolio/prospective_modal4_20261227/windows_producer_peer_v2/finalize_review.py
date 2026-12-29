"""Close independent metadata/source review; no candidate import or data access."""
from pathlib import Path
import hashlib
import json
import os

HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/29c21622cfa1/ndu_modal4_prospective_pipeline_v2')


def pin(p):
    raw = Path(p).read_bytes()
    return {'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def write(name, value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    path=HERE/name
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=raw:raise OSError('Review full readback')
    return pin(path)


initial=json.loads((HERE/'IDENTITY_AND_TEMPLATE_CHECKS.json').read_bytes())
failed=[x for x in initial['items'] if not x['passed']]
assert len(initial['items'])==244 and [x['name'] for x in failed]==['actual_source_environment_pin']
projection=json.loads((SOURCE/'metadata/CODEC_ENVIRONMENT_PROJECTION.json').read_bytes())['source']
original=json.loads((SOURCE/'source/vendor_window/CODEC_INPUT_original.json').read_bytes())['window_input']['environment']['environment']
same={k:projection[k] for k in ('path','bytes','sha256')}==original
host=projection['host']=='desktop'
assert same and host
correction=write('REVIEWER_METADATA_CORRECTION.json',{
    'schema':'repo_audit.reviewer-metadata-shape-correction.v1',
    'initial_report':pin(HERE/'IDENTITY_AND_TEMPLATE_CHECKS.json'),
    'initial_script':pin(HERE/'verify_source_metadata.py'),
    'initial_failed_check':'actual_source_environment_pin',
    'reason':'Reviewer compared a provenance projection including host with a three-field external file descriptor.',
    'actual_projection':projection,'original_external_descriptor':original,
    'corrected_exact_path_bytes_sha_equal':same,'explicit_provenance_host_desktop':host,
    'source_defect':False,'candidate_mutation':False,'candidate_imports_or_calls':0,
    'initial_false_report_preserved':True})
mf=json.loads((SOURCE/'SOURCE_MANIFEST.json').read_bytes())
assert len(mf['files'])==25
for name,expected in mf['files'].items():
    actual=pin(SOURCE/name)
    assert {k:actual[k] for k in ('bytes','sha256')}==expected
final_identity=write('FINAL_IDENTITY_REVIEW.json',{
    'schema':'repo_audit.modal4.prospective-pipeline-final-identity.v2','passed':True,
    'initial_checks':244,'initial_passed':243,'initial_failed_due_reviewer_shape_only':1,
    'corrected_identity_checks':2,'combined_supported_checks':245,
    'original_report':pin(HERE/'IDENTITY_AND_TEMPLATE_CHECKS.json'),'correction':correction,
    'all_25_candidate_members_unchanged_at_close':True,'source_manifest':pin(SOURCE/'SOURCE_MANIFEST.json'),
    'candidate_imports':0,'candidate_calls':0,'remote_STARTs':0,'Git_writes':0,
    'new_CSV_media_target_F32_or_model_reads':0})
review=write('INDEPENDENT_REVIEW.json',{
    'schema':'repo_audit.modal4.prospective-pipeline-source-review.v2',
    'decision':'NO_DEFINITE_SOURCE_BLOCKER_IN_REVIEWED_SCOPE',
    'candidate_root':str(SOURCE),'candidate_handoff':pin(SOURCE/'HANDOFF.json'),
    'source_manifest':pin(SOURCE/'SOURCE_MANIFEST.json'),'delivery_manifest':pin(SOURCE/'DELIVERY_MANIFEST.json'),
    'full_source_text_members':25,'new_python_modules':7,'inherited_original_members':12,
    'source_python_AST_parse_only':16,'candidate_imports':0,'candidate_calls':0,
    'new_CSV_media_target_F32_model_reads':0,'remote_STARTs':0,'Git_writes':0,
    'source_binding_and_actual_success_distinct':True,
    'findings':[
        {'id':'PVP-01','status':'SOURCE_PATH_CONFIRMED','scope':'Actual export/normal/archive/checkpoint/desktop transport gate precedes every select/HEAD/window operation.'},
        {'id':'PVP-02','status':'SOURCE_PATH_CONFIRMED','scope':'Seven fixed videos; single post-freeze earliest eligible action selection; no replacement or quality-driven selection.'},
        {'id':'PVP-03','status':'EXACT_INHERITANCE_CONFIRMED','scope':'Original Fraction PTS, mask, pack/decode and Range file-like ABI; old P25 selector/recovery entry not called.'},
        {'id':'PVP-04','status':'ABI_CONFIRMED','scope':'Captures names, tuple/list structure, eight codec returns and CODEC_AFTER are matched by the consumer.'},
        {'id':'PVP-05','status':'SOURCE_PATH_CONFIRMED','scope':'Complete archive errors must fail; normal, source-after, expanded members and all seven typed/payload products required.'},
        {'id':'PVP-06','status':'SCOPE_BOUNDARY','scope':'Collect privately verifies stored target bytes but exports only observed payloads; it grants no N7 target release.'},
        {'id':'PVP-07','status':'SCOPE_BOUNDARY','scope':'GPU28 F32 actual producer/normal/model/environment and N7 execution are separate, currently unreviewed in this source.'},
        {'id':'PVP-08','status':'STATISTICAL_SCOPE_CONFIRMED','scope':'Equal two-participant mixture, seven fixed videos, known CSV exposure and unknown older/pretraining overlap retained.'},
        {'id':'PVP-09','status':'REVIEWER_CORRECTION_PRESERVED','scope':'One review-only environment dictionary equality corrected by exact descriptor projection; source unchanged.'}
    ],
    'blocking_findings':[],
    'actual_execution_prerequisites_not_asserted_by_this_review':[
        'Root admission of actual B2 and successful complete checkpoint/mode export',
        'Create-only desktop transport of original exporter archive, receipt, expanded members and normal originals',
        'Source preparation/publication and exact actual root authorization per role',
        'Actual HEAD/window/codec/environment success under fixed caps with all-seven completion',
        'Separate GPU model/environment/full-return admission and N7 generation-before-target gate'
    ],
    'normal_templates_reviewed':10,'fixed_role_sequence':['select','head','window00..06','collect'],
    'planned_totals':{'HEAD':7,'windows':7,'container_opens':14,'codec_decodes':56,
                      'observed_payloads':28,'private_target_payloads':28,'encoder_pairs_in_this_profile':0},
    'actual_results_not_read':['B2 full public result','prospective data or future encoder returns'],
    'read_list':pin(HERE/'READ_LIST.json'),'identity_result':final_identity,
    'narrative':pin(HERE/'REVIEW_ZH.md'),
    'supersedes_candidate_or_prior_review':False})
handoff=write('HANDOFF.json',{
    'schema':'repo_audit.modal4.prospective-pipeline-peer-handoff.v2',
    'status':'SOURCE_REVIEW_COMPLETE_NO_DEFINITE_BLOCKER',
    'root':str(HERE),'source_root':str(SOURCE),
    'source_manifest_sha256':'afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003',
    'candidate_handoff':pin(SOURCE/'HANDOFF.json'),
    'source_members_full_text_read':25,'new_python':7,'inherited_members':12,
    'combined_metadata_identity_template_checks':245,
    'original_review_only_shape_failure_retained':True,
    'files':{n:pin(HERE/n) for n in ('INDEPENDENT_REVIEW.json','REVIEW_ZH.md','READ_LIST.json',
              'IDENTITY_AND_TEMPLATE_CHECKS.json','REVIEWER_METADATA_CORRECTION.json','FINAL_IDENTITY_REVIEW.json',
              'verify_source_metadata.py','finalize_review.py')},
    'zero_candidate_imports_science_targets_remote_START_Git':True,
    'GPU_actual_profile_and_N7_are_separate':True,
    'no_B2_result_read_or_duplicate_B_admission':True})
ready=write('READY.json',{'schema':'repo_audit.peer-ready.v1','handoff':handoff,
    'source_review_complete':True,'actual_execution_authorized_by_this_file':False})
print(json.dumps({'handoff':handoff,'ready':ready,'review':review,'identity':final_identity},sort_keys=True))
