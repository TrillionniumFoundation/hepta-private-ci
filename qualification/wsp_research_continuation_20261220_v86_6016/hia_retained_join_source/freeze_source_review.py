"""Create-only source review and targeted qualification plan. Dispatch nothing."""
from pathlib import Path
import hashlib,json,difflib,re

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
WORKSPACE=Path('/workspace/scratch/601614ff46a5')

def pin(path):
    raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def save(path,value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as f:f.write(raw)

v83_path=BASE/'descriptor_shape_compat_v83/review_package/BUILD_PROTOCOL_FROZEN.json'
v83=json.loads(v83_path.read_bytes())
assert len(v83['candidate_files'])==14
overlays=[]
for item in v83['candidate_files']:
    name=Path(item['overlay_path']).name
    if name in {'server.rs','weight_artifact.rs'}:
        p=ROOT/'candidate'/name
    elif name in {'weight_tensor_cohort3072_v1.rs','weight_artifact_cohort3072_v1_tests.rs'}:
        p=BASE/'descriptor_shape_compat_v83/candidate'/name
    elif item['source_path'].startswith('src/mcp/runtime/'):
        p=BASE/'audit_name_compat_v81/candidate'/name
    else:
        p=BASE/'candidate'/name
    identity=pin(p)
    if name not in {'server.rs','weight_artifact.rs'}:
        assert (identity['bytes'],identity['sha256'])==(item['bytes'],item['sha256'])
    overlays.append({**identity,'source_path':item['source_path'],'previous_v83_sha256':item['sha256']})
for p in sorted((ROOT/'candidate').glob('*.rs')):
    if p.name not in {'server.rs','weight_artifact.rs'}:
        overlays.append({**pin(p),'source_path':'src/mcp/'+p.name})
assert len(overlays)==20 and len({x['source_path'] for x in overlays})==20

original_provider=WORKSPACE/'neuron_semantic_main_delta_v73/hia_native_interface_review_v76/source/hia_provider.rs'
assert pin(original_provider)['bytes']==90902
source_manifest={'schema':'wsp601614.hia-retained-word-join.source.v1',
    'status':'SOURCE_ONLY_NOT_BUILT_OR_EXECUTED',
    'base_commit':v83['base_commit'],'base_tree':v83['base_tree'],
    'main_source_review_commit':'145dc5b89ad35018f47c6c0c045d3888d6876192',
    'main_source_review_tree':'58cf53f800528f1bdd9326d9bfdf7d1922535e2b',
    'v83_protocol':pin(v83_path),'overlay_files':overlays,
    'additional_existing_base_files':[{'source_path':'src/mcp/hia_provider.rs',**pin(original_provider)}],
    'prior_native_result':pin(BASE/'analytic_lifecycle_v84/actual_execute/retained/RESULT.json'),
    'prior_native_retention':pin(BASE/'analytic_lifecycle_v84/actual_retention/ACTUAL_RETENTION_VERIFIED.json'),
    'prior_gap_binding':pin(BASE/'hia_integration_gap_v84/SOURCE_AND_SCOPE_BINDING.json'),
    'additional_reader':pin(ROOT/'primary/rea_files.rs'),
    'old_source_tests_binary_config_writes':0,'new_hia_calls':0,'new_model_calls':0,
    'new_builds':0,'new_tests_executed':0,'new_native_transactions':0}
save(ROOT/'SOURCE_MANIFEST.json',source_manifest)

test_sources=[
 ('hia_weight_origin_v1.rs','mcp::hia_provider::weight_origin_v1::tests::'),
 ('weight_hia_measurements_v1_tests.rs','mcp::weight_artifact::hia_measurements_v1::tests::'),
 ('weight_artifact_hia_cohort_v1_tests.rs','mcp::weight_artifact::hia_cohort_v1::tests::')]
groups=[]
for name,prefix in test_sources:
    p=ROOT/'candidate'/name
    names=re.findall(r'#\[test\]\s*fn\s+(\w+)',p.read_text())
    groups.append({'source':pin(p),'exact_test_names':[prefix+n for n in names],
        'command_argv':['/home/qian-qi/.cargo/bin/cargo','test','--locked','--offline','--jobs','2','--lib',prefix,'--','--test-threads=1']})
assert [len(g['exact_test_names']) for g in groups]==[1,8,4]
plan={'schema':'wsp601614.hia-retained-word-join.qualification-plan.v1',
    'status':'PROPOSED_NOT_EXECUTED','source_manifest':pin(ROOT/'SOURCE_MANIFEST.json'),
    'selected_tests':13,'groups':groups,
    'build_binary_argv':['/home/qian-qi/.cargo/bin/cargo','build','--locked','--offline','--jobs','2','--bin','hepta-runtime'],
    'build_limits':v83['build_limits'],'cargo_network':v83['cargo_network'],
    'compiler_and_sparse_include_closure':'same exact Cargo/rustc 1.95.0, Cargo.lock and 84 external include files as V83',
    'requires_separate_frozen_driver_and_process_request':True,
    'installation_authorized':False,'runtime_lifecycle_authorized':False,
    'tests_use_only_bounded_synthetic_documents':True,'actual_owner_authentication_qualified':False,
    'old_412_hia_cases_not_rerun':True,'old_16_descriptor_cases_not_rerun':True,
    'old_6_audit_cases_not_rerun':True,'provider_dispatches':0,'fault_injection':False,
    'future_actual_acceptance':{
        'requires_original_configured_controller_authority':True,
        'caller_digest_or_downloaded_receipt_not_owner_authority':True,
        'normal_new_hia_evaluation_only_if_separately_authorized':True,
        'exact_workload_word_mapping_and_complete_evidence':True,
        'one_forward_and_one_complete_inverse_after_separate_review':True,
        'word_provenance_not_parameter_localization_or_optimizer':True,
        'effective_parent_and_behavior_quality_not_claimed':True}}
save(ROOT/'TARGETED_QUALIFICATION_PLAN.json',plan)

collect_paths=[WORKSPACE/'hia_private_upload_observation_v75/candidate/job/remote_runner.py',
    WORKSPACE/'hia_private_upload_observation_v75/candidate/job/hepta_colab.py',
    WORKSPACE/'hia_private_upload_observation_v75/integration/router/hepta_compute_base.py']
save(ROOT/'COLLECTOR_REVIEW_CORRECTION.json',{
    'schema':'wsp601614.collector-source-review-correction.v1',
    'superseded_claim':'legacy max_artifact_bytes=32MiB was incorrectly described as aggregate',
    'corrected':'legacy max_artifact_bytes is per file; collect aggregate is explicit max_bytes, default 64MiB',
    'artifact_aggregate_includes':'all intent.artifacts including both official receipts',
    'logs':'stdout/stderr are individually bounded; excluded from artifact aggregate',
    'experiment_32MiB_self_cap':'permitted stricter experiment cap, not profile aggregate',
    'sources':[pin(p) for p in collect_paths],'new_runtime_or_scientific_calls':0})

# Regenerate only the review diff of newly written files, never historical source.
for name,original in [
 ('hia_provider.rs',original_provider),
 ('server.rs',BASE/'candidate/server.rs'),
 ('weight_artifact.rs',BASE/'candidate/weight_artifact.rs'),
 ('weight_artifact_hia_cohort_v1.rs',BASE/'candidate/weight_artifact_cohort3072_v1.rs')]:
    candidate=ROOT/'candidate'/name
    raw=''.join(difflib.unified_diff(original.read_text().splitlines(True),candidate.read_text().splitlines(True),
        fromfile='retained/'+original.name,tofile='candidate/'+name)).encode()
    diff=ROOT/'diffs'/(name+'.diff')
    assert diff.read_bytes()==raw

files=[p for sub in ('candidate','diffs','primary') for p in sorted((ROOT/sub).iterdir()) if p.is_file()]
files += [ROOT/name for name in ['derive_isolated_sources.py','freeze_source_review.py','DERIVATION_RESULT.json',
    'SOURCE_REVIEW_GUIDE_ZH.md','SOURCE_MANIFEST.json','TARGETED_QUALIFICATION_PLAN.json','COLLECTOR_REVIEW_CORRECTION.json']]
save(ROOT/'review_package/READY_FOR_ROOT_SOURCE_REVIEW.json',{
    'schema':'wsp601614.hia-retained-word-join.ready.v1','status':'SOURCE_AND_TEST_PLAN_ONLY',
    'source_files':8,'new_modules_and_test_files':5,'host_registration_files':3,
    'targeted_tests_not_run':13,'overlay_files_in_proposed_build':20,
    'files':[pin(p) for p in files],
    'review_before_build':True,'prior_v84_frozen_and_unmodified':True,
    'new_remote_actions':0,'new_native_or_hia_calls':0})
print(json.dumps(pin(ROOT/'review_package/READY_FOR_ROOT_SOURCE_REVIEW.json'),sort_keys=True))
