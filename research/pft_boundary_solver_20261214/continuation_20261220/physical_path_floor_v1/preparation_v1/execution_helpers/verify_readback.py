from pathlib import Path
import base64,hashlib,json,math,struct
root=Path('/dev/shm/pft-aa90530a-physical-floor-v1/preparation_v1')
load=lambda name:json.loads((root/name).read_text())
sha=lambda raw:hashlib.sha256(raw).hexdigest()
manifest,identity,controller=load('RUN_MANIFEST.json'),load('PROBLEM_IDENTITY.json'),load('PREPARE_CONTROLLER.json')
records=[]
def check(name,value):
    records.append({'name':name,'passed':bool(value)})
    if not value:raise AssertionError(name)
check('terminal_prepare_complete_and_integrity_clean',controller['complete'] is True and controller['prepared'] is True and controller['integrity_errors']==[])
check('source_commit_fixed',manifest['source_commit']==controller['source_commit']=='4e434a54af16801763835e65979decbad6fe69e0')
check('authoritative_source_freeze_fixed',manifest['source_freeze_sha256']==controller['source_freeze_sha256']=='2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc')
check('manifest_raw_hash',sha((root/'RUN_MANIFEST.json').read_bytes())==controller['manifest_sha256']=='7e8ab14685844515f63c0f1037822397043933ef0e71a8c0df1e59fc398fb15a')
problem_sha=sha((root/'PROBLEM_IDENTITY.json').read_bytes())
check('problem_raw_hash',problem_sha==manifest['problem_identity_sha256']==controller['problem_identity_sha256']=='ea8db2f2d162e3175cca4c40e62428c1968deb529b8643c91687084ad5092a5c')
source_binding=identity['registered_fresh_identity']
check('fixed_fresh_source',source_binding['source_commit']=='e398b3b60d008d7ec281a48577fdc805ed896707' and source_binding['source_freeze_sha256']=='9ce711d8cd7f2f2a43486d9767d23c9cb8709c5112846bd753e276cfcc3b2ccb')
check('fixed_fresh_design_hashes',identity['fresh_design']==source_binding['expected_design'])
check('head_and_state_identity',identity['parent_full_head_sha256']==source_binding['parent_full_head_sha256'] and identity['parent_state_sha256']==source_binding['parent_state_sha256'])
check('strict_rho_metric_no_cached_Z',identity['rho']==.95 and identity['metric']=='identity' and identity['old_cached_features_or_Z_used'] is False)
check('owners_exact',manifest['owners']=={'owner_0':'ai395','owner_1':'pocket4'})
decoded={}
for j in (0,1):
    owner='owner_'+str(j);packet=load(owner+'/INPUT.json');request=load(owner+'/phase_1_request.json')
    for name in ('INPUT.json','phase_1_request.json'):
        rel=owner+'/'+name
        check('original_hash:'+rel,sha((root/rel).read_bytes())==manifest['local_bindings'][rel]==controller['output_bindings'][rel])
    check(owner+':packet_identity',packet['schema']=='pft.physical-path-floor.stdlib.v1' and packet['case']=='case_03' and packet['run_id']==manifest['run_id'] and packet['owner_id']==owner and packet['source_commit']==manifest['source_commit'] and packet['problem_identity_sha256']==problem_sha and packet['feature_columns']==[64*j,64*(j+1)])
    check(owner+':request_identity',request['schema']==packet['schema'] and request['run_id']==packet['run_id'] and request['owner_id']==owner and request['phase']==1 and request['previous_receipt_sha256'] is None and request['input_sha256']==manifest['local_bindings'][owner+'/INPUT.json'] and request['worker_sha256']==packet['worker_sha256']==manifest['registered_source_and_input_hashes']['files']['owner_worker.py'])
    decoded[owner]={}
    for name,rows in [('H',33),('P',16)]:
        matrix=packet[name]
        raw=base64.b64decode(matrix['data_base64'],validate=True)
        check(owner+':'+name+'_shape_and_bytes',matrix['shape']==[rows,64] and matrix['dtype']=='<f8' and len(raw)==rows*64*8 and sha(raw)==matrix['sha256'])
        check(owner+':'+name+'_finite',all(math.isfinite(x[0]) for x in struct.iter_unpack('<d',raw)))
        decoded[owner][name]=raw
for name,rows,key in [('H',33,'hidden_sha256'),('P',16,'protection_sha256')]:
    raw=b''.join(decoded[owner][name][i*512:(i+1)*512] for i in range(rows) for owner in ('owner_0','owner_1'))
    check('owner_'+name+'_concatenation_matches_fresh_V3',sha(raw)==identity['fresh_design'][key])
counts=manifest['preparation_counts']
check('four_fresh_members_zero_reference_U_reads',counts['fresh_design_members_read']==4 and counts['reference_update_members_read']==0 and counts['old_candidate_or_cached_Z_members_read']==0)
check('one_head_product_no_model_or_remote',counts['checkpoint_head_reads']==counts['parent_f64_full_head_products']==1 and counts['model_loads']==counts['model_forwards']==0 and manifest['scientific_remote_dispatches_during_preparation']==0)
info=load('COORDINATOR_INPUT_ARCHIVE_STATUS.json')
check('large_archive_exact_file_hash_bound',info['sha256']==manifest['local_bindings']['COORDINATOR_INPUTS.npz']==controller['output_bindings']['COORDINATOR_INPUTS.npz'] and info['size']==12340029)
check('large_archive_not_falsely_published',info['git_archived'] is False and info['raw_original_retained_on_operator_host'] is True)
check('reference_raw_copy_exact',manifest['local_bindings']['REFERENCE_INPUTS.npz']==source_binding['files']['fresh_case03_inputs/NUMERICAL_REFERENCES.npz']==controller['output_bindings']['REFERENCE_INPUTS.npz'])
status=load('OPERATOR_TERMINAL_RECEIPTS.json')
check('all_three_jobs_terminal_success',all(x['authoritative_status']['state']=='succeeded' and x['authoritative_status']['exit_code']==0 and not x['authoritative_status']['timed_out'] and x['authoritative_status']['terminal_publication_confirmed'] for x in status['stages']))
check('preparation_once_and_no_owners',status['preparation_executions']==1 and status['owner_dispatches']==0 and status['no_automatic_or_manual_retries'])
report={'schema':'pft.physical-path-floor.preparation-readback-verification.v1','all_passed':True,'count':len(records),'records':records,
 'method':'Independent stdlib-only raw text/hash/binary packet decoding; concatenate the two owner row slices to verify exact original fresh H/P hashes. No numerical solver, NPZ member opening, Z reconstruction or model calls.',
 'additional_real_npz_members_read':0,'reference_U_members_read':0,'solver_calls':0,'model_calls':0,'owner_dispatches':0,
 'stored_Z_member_independently_reopened':False,'Z_evidence_scope':'Frozen prepare executed its strict V3 Z hash gate; exact COORDINATOR_INPUTS file hash independently read from ROG. Full archive remains operator-retained pending later Git preservation.'}
(root/'READBACK_VERIFICATION.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'all_passed':True,'count':len(records),'prepare_counts':counts,'controller_wall_seconds':controller['wall_seconds']}))
