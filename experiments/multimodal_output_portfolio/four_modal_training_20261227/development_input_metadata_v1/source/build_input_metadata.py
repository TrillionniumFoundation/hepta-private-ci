"""Project only fixed saved metadata for development ordinals 2/3.

No payload, NPZ, target descriptor body, target payload, model or network is
opened. Outputs are proposed bindings, not execution or target-read authority.
"""
from pathlib import Path, PurePosixPath
import argparse
import ast
import hashlib
import json
import os
import stat

WORKSPACE = Path('/workspace/scratch/29c21622cfa1')
ORDINALS = (2, 3)
EPISODES = ('P18_08', 'P31_06')
GROUPS = ('participant:P18', 'participant:P31')
RESERVED = ('P17', 'P37')
PROPOSED_ROG_ROOT = '/home/qian-qi/work/ndu-four-modal-development-inputs-29c21622-20261226-v1'
ENCODER_JOB = '1a2b4e3cb43-d253-36c8a'
ENCODER_COMMIT = '201f25288362cef2a6ec49e26c77b6c68ea84289'
ENCODER_MF = 'b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1'
FAILED_ENCODER_JOB = '1a2b43f0eed-d253-34812'
VIDEO_COMMIT = '2b317f35dcaf48b5c85749ab0bda37f0338d1ac7'
VIDEO_MF = 'c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22'
BASE_OWNER = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
OWNER_NPZ = {'bytes': 6640040, 'sha256': '820e2228152e19ac8a56165f60d712255cc2f1a2472b0babcfe3553201aed5bd'}
KERNEL_NPZ = {'bytes': 6668430, 'sha256': 'baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff'}
KERNEL_ID = '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'

PINS = {
 'OBSERVED_MANIFEST.original.json': ('ndu_text_block_owner_v2_runner/source/bindings/OBSERVED_MANIFEST.original.json',10782,'3032ea5e97263948215fd9639447903c9538ca925a52c92e1e348e926698a3e8'),
 'EMBEDDING_MANIFEST.original.json': ('ndu_text_block_owner_v2_runner/source/bindings/EMBEDDING_MANIFEST.original.json',107592,'d3347e2e5885884b2f3297074e7a6ebce87c06aea7c211997d6f4ebc8f8a8a5c'),
 'PRIVATE_DESCRIPTOR_ADMISSION.original.json': ('ndu_text_block_owner_v2_runner/source/bindings/PRIVATE_DESCRIPTOR_ADMISSION.original.json',38663,'62fcc374a40d8be76146c2f297901d982f7f66e6b09ca3ab9607a4b71014f00c'),
 'OWNER_ARCHIVE_IDENTITIES.original.json': ('ndu_text_block_owner_v2_runner/source/bindings/OWNER_ARCHIVE_IDENTITIES.original.json',1705,'7c7466c08eb263abfd369ab0e55a20099d2ff5debdf2ff204e17b1291e690b08'),
 'SELECTED_METADATA.original.json': ('ndu_withheld_metadata_audit_v1/metadata_originals/SELECTED_METADATA.original.json',8351,'7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b'),
 'EXPOSURE_LEDGER.original.json': ('ndu_withheld_metadata_audit_v1/EXPOSURE_LEDGER.json',80271,'1c342a2855678c80b3e6a7f7cdf672214a608b2b7e15fda8ac4c1615983bfa5e'),
 'GENERATION_V3_INPUT_BINDING.original.json': ('root_generation_v3_actual/published_observation445/INPUT_BINDING.root.json',14714,'c55069cc2534f20bd865f00af96152663d0e02fda78952cf07623944bde270c1'),
 'OLD_T_INPUT_BINDING.proposed.original.json': ('ndu_text_block_owner_v2_runner/actual_binding_proposal/ROOT_COHORT_INPUT_BINDING.proposed.json',6628,'0d6b6d36b904ceea81638020c1ac9389967ba3387abb8f001010625e7ae04aba'),
 'tb2_contract.reference.py': ('ndu_text_block_owner_v2_runner/source/research/tb2_contract.py',3747,'97874c58a535bdd13387c059d999890aa46bd91b86d94f5bd779d422084d3be4'),
 'tb2_inputs.reference.py': ('ndu_text_block_owner_v2_runner/source/research/tb2_inputs.py',9535,'458cd1c5f8d4e52e87218f61ea9026880778a5e9345b972f0820f9bbb38c5088'),
 'natural400_media.reference.py': ('ndu_text_block_owner_v2_runner/source/vendor/natural400_media.py',4464,'6502f99ab3550cf5741b5cce79f2a2ea2744d27285554356bc39fec592a0a8fe'),
}

def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def pin(value):
    return {k:value[k] for k in ('bytes','sha256')}

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError('Duplicate JSON key')
        out[k]=v
    return out

def loads(raw):
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('ascii')

def rendered(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=True,indent=2,allow_nan=False)+'\n').encode('ascii')

def require(condition,label,checks):
    if condition is not True: raise ValueError(label)
    checks.append(label)

def project(workspace):
    checks=[]; originals={}; docs={}
    for name,(relative,size,sha) in PINS.items():
        p=workspace/relative
        require(stat.S_ISREG(p.lstat().st_mode) and not p.is_symlink(),'regular:'+name,checks)
        raw=p.read_bytes()
        require(identity(raw)=={'bytes':size,'sha256':sha},'original_identity:'+name,checks)
        originals[name]=raw
        if name.endswith('.json'): docs[name]=loads(raw)
    o=docs['OBSERVED_MANIFEST.original.json'];e=docs['EMBEDDING_MANIFEST.original.json']
    t=docs['PRIVATE_DESCRIPTOR_ADMISSION.original.json'];s=docs['SELECTED_METADATA.original.json']
    h=docs['EXPOSURE_LEDGER.original.json'];enc=docs['GENERATION_V3_INPUT_BINDING.original.json']['encoder']
    old=docs['OLD_T_INPUT_BINDING.proposed.original.json'];owner=docs['OWNER_ARCHIVE_IDENTITIES.original.json']['shared_all_paths']
    osha=PINS['OBSERVED_MANIFEST.original.json'][2];esha=PINS['EMBEDDING_MANIFEST.original.json'][2];ssha=PINS['SELECTED_METADATA.original.json'][2]
    require(o['schema']=='natural400.fresh-observed-media.v2' and e['schema']=='natural400.prefix-recovered-embeddings.v1' and t['schema']=='natural400.ranged-target-descriptor-identities.v1','original_schemas',checks)
    require(all(type(v) is list and len(v)==16 for v in (o['rows'],e['rows'],t['rows'],s['selected'])),'sixteen_original_rows',checks)
    require(o['selected_manifest_sha256']==e['selected_manifest_sha256']==ssha and e['observed_manifest_sha256']==osha,'manifest_links',checks)
    require(e['target_reads']==t['private_body_reads']==0 and o['target_path_or_annotation_in_manifest'] is False,'public_metadata_scope',checks)
    require(enc['source_commit']==e['source']['actual_source_commit']==ENCODER_COMMIT and enc['source_manifest_sha256']==e['source']['source_manifest_sha256']==ENCODER_MF and enc['normal']['job_id']==e['source']['normal_job']==ENCODER_JOB,'recovered_encoder_source',checks)
    require(e['source']['original_failed_normal_job']==FAILED_ENCODER_JOB and e['success_producer_is_independent_of_the_failed_original'] is True and e['actual_foundation_forwards']==64 and e['new_foundation_forwards']==34 and e['original_complete_forwards_reused']==30 and e['original_f32_pairs_reused']==29,'keep_original_failed_prefix',checks)
    require(all(enc['root_success_authority'][k] is True for k in ('complete_original_archive_verified','original_saved_returns_verified','all_sixteen_producers_independently_accepted')),'inherited_root_authority',checks)
    require(pin(enc['files']['OBSERVED_MANIFEST.json'])==identity(originals['OBSERVED_MANIFEST.original.json']) and pin(enc['files']['EMBEDDING_MANIFEST.json'])==identity(originals['EMBEDDING_MANIFEST.original.json']),'root_bound_manifest_bytes',checks)
    require(owner['owner_identity']==BASE_OWNER and owner['words']==829287 and len(owner['block_names'])==23 and pin(owner)==pin(old['owner_npz'])==OWNER_NPZ and pin(old['kernel_npz'])==KERNEL_NPZ and old['kernel_members']==['kernel_weight','kernel_bias'],'base23_and_kernel2',checks)
    constants={}
    for n in ast.parse(originals['tb2_contract.reference.py']).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('BASE_OWNER','OWNER_NPZ','KERNEL_NPZ','KERNEL_ID'):
            constants[n.targets[0].id]=ast.literal_eval(n.value)
    require(constants==dict(BASE_OWNER=BASE_OWNER,OWNER_NPZ=OWNER_NPZ,KERNEL_NPZ=KERNEL_NPZ,KERNEL_ID=KERNEL_ID),'contract_literals_no_import',checks)
    require(h['complete_for_all_historical_project_or_owner_data_access'] is False and h['unknown_history_is_not_unexposed'] is True and h['label_file_never_opened_claim'] is False and h['raw_annotation_file_reads_previously_reported'] is True,'exposure_history_limits',checks)
    history=[r for r in h['known_rows'] if r['cohort']=='range_development16' and r['ordinal'] in ORDINALS]
    require(tuple(r['ordinal'] for r in history)==ORDINALS,'exposure_original_order',checks)
    rows=[]; target_rows=[]; transfers=[]; basis_rows=[]
    for local,ordinal in enumerate(ORDINALS):
        a,b,c,d,history_row=o['rows'][ordinal],e['rows'][ordinal],t['rows'][ordinal],s['selected'][ordinal],history[local]
        require(a['ordinal']==b['ordinal']==c['ordinal']==history_row['ordinal']==ordinal and a['episode_id']==b['episode_id']==c['episode_id']==d['episode_id']==history_row['episode_id']==EPISODES[local] and a['group_id']==b['group_id']==c['metadata']['group_id']==d['group_id']==GROUPS[local],'row_mapping:%d'%ordinal,checks)
        require(d['participant_id'] not in RESERVED and c['metadata']['public_split']==d['public_split'] and c['metadata']['source_url']==d['source_url']==history_row['source_url'],'source_selection:%d'%ordinal,checks)
        require(c['observed_commitment']==a['private_target_commitment']==c['descriptor']['sha256']==history_row['private_target_commitment'],'target_commitment_metadata:%d'%ordinal,checks)
        require(c['source']['source_commit']==VIDEO_COMMIT and c['source']['source_manifest_sha256']==VIDEO_MF and c['normal']['exit_code']==0 and c['normal']['complete'] is True and c['normal']['durable'] is True and c['archive_authority']['normal_job_id']==c['normal']['job_id'] and c['archive_authority']['complete_archive_verified_by_root'] is True,'video_producer:%d'%ordinal,checks)
        require(len(a['inputs'])==len(b['modalities'])==len(c['targets'])==4 and history_row['observed_payload_descriptors']==a['inputs'],'four_modes:%d'%ordinal,checks)
        public=[];embeddings=[]
        for m in range(4):
            op,ep=a['inputs'][m],b['modalities'][m]
            require(op['name']=='observed/%02d/%d.raw'%(ordinal,m) and ep['file']['name']=='embeddings/%02d_%d.f32'%(ordinal,m) and ep['mode']==m and ep['index']==4*ordinal+m and ep['input_sha256']==op['sha256'] and ep['file']['bytes']==6144 and ep['all_processor_and_model_named_tensor_values_retained'] is True,'public_F32_link:%d:%d'%(ordinal,m),checks)
            require(ep['origin']['producer']=='original_failed_v3' and ep['origin']['normal_job']==FAILED_ENCODER_JOB and ep['origin']['name']=='encoder_f32_return_%03d'%ep['index'],'failed_origin_preserved:%d:%d'%(ordinal,m),checks)
            for role,desc,out in (('observed',op,public),('embedding',ep['file'],embeddings)):
                rel=desc['name']
                require(not PurePosixPath(rel).is_absolute() and '..' not in PurePosixPath(rel).parts,'relative_path:%d:%d:%s'%(ordinal,m,role),checks)
                source={'path':str(PurePosixPath(enc['root'])/rel),**pin(desc)}
                dest={'path':str(PurePosixPath(PROPOSED_ROG_ROOT)/'public'/rel),**pin(desc)}
                out.append({'mode':m,'source_host':'desktop','source_file':source,'proposed_host':'rog','proposed_file':dest})
                transfers.append({'local_row':local,'original_ordinal':ordinal,'role':role,'mode':m,'source_host':'desktop','source_file':source,'destination_host':'rog','destination_file':dest})
        rows.append({'local_row':local,'original_ordinal':ordinal,'episode_id':a['episode_id'],'group_id':a['group_id'],'participant_id':d['participant_id'],'public_split':d['public_split'],'selected_metadata':d,'observed_manifest_row':a,'embedding_manifest_row':b,'observed_files':public,'embedding_files':embeddings,'video_source':c['source'],'video_normal':c['normal'],'video_archive_authority':c['archive_authority']})
        target_rows.append({'local_row':local,'original_ordinal':ordinal,'episode_id':a['episode_id'],'group_id':a['group_id'],'source_host':'desktop','window_root':c['window_root'],'descriptor':{'path':str(PurePosixPath(c['window_root'])/c['descriptor']['name']),**pin(c['descriptor'])},'targets':[{'mode':m,'path':str(PurePosixPath(c['window_root'])/p['name']),**pin(p)} for m,p in enumerate(c['targets'])],'observed_commitment':a['private_target_commitment'],'destination_paths':None,'private_content_opened_in_this_task':False})
        basis_rows.append({'local_row':local,'original_ordinal':ordinal,'episode_id':a['episode_id'],'group_id':a['group_id'],'observed':a['inputs'],'embeddings':[v['file'] for v in b['modalities']],'private_target_commitment':a['private_target_commitment']})
    basis={'schema':'ndu.modal4.metadata-cohort-identity.v1','selected_manifest_sha256':ssha,'observed_manifest_sha256':osha,'embedding_manifest_sha256':esha,'rows':basis_rows}
    cohort=hashlib.sha256(b'ndu.modal4.metadata-cohort-identity.v1\0'+canonical(basis)).hexdigest()
    require(len(transfers)==16 and sum(v['source_file']['bytes'] for v in transfers)==144846 and len({v['destination_file']['path'] for v in transfers})==16,'sixteen_unique_files_144846_bytes',checks)
    require(set(RESERVED).isdisjoint(r['participant_id'] for r in s['selected']),'P17_P37_not_selected',checks)
    authority={'scope':'Inherited root acceptance from exact published metadata; no producer replay or current remote probe.',
      'encoder':{'root':enc['root'],'normal':enc['normal'],'source_commit':ENCODER_COMMIT,'source_manifest_sha256':ENCODER_MF,'root_success_authority':enc['root_success_authority'],'control_identities':enc['files']},
      'base':{'owner_identity':BASE_OWNER,'npz':old['owner_npz'],'archive_metadata':owner,'authority':old['owner_authority']},
      'kernel':{'identity':KERNEL_ID,'npz':old['kernel_npz'],'only_members_to_decode':['kernel_weight','kernel_bias'],'other_61_members_not_inputs':True}}
    outputs={
      'INPUT_SOURCE_BINDING.proposed.json':{'schema':'ndu.modal4.development-input-proposal.v1','status':'SOURCE_METADATA_READY_PUBLIC_STAGING_NOT_PERFORMED','execution_authorized':False,'cohort_identity':cohort,'cohort_identity_basis':basis,'cohort_identity_is_not_observed_packet_identity':True,'rows':rows,'inherited_authority':authority,'observation_identities':None,'observation_identities_resolution':'Obtain tuple(packet.identity for packet in actual fixed-order public admission); never substitute a digest of descriptors.','actual_actuator_or_critic_identity_not_yet_available':True,'new_payload_reads':0,'new_target_descriptor_reads':0,'new_target_payload_reads':0,'new_encoder_or_model_calls':0,'remote_staging_performed':False},
      'PUBLIC_TRANSFER_PLAN.proposed.json':{'schema':'ndu.modal4.public-transfer-plan.v1','status':'PROPOSED_NOT_EXECUTED','execution_authorized':False,'destination_root':PROPOSED_ROG_ROOT,'files':transfers,'file_count':16,'bytes_total':144846,'observed_files':8,'F32_raw_unit_pairs':8,'private_target_entries':0,'media_GET_or_encoder_calls':0,'must_use_normal_explicit_create_only_transfer':True,'must_rehash_each_source_and_saved_destination':True,'must_preserve_operator_requests_and_returns':True,'missing_source_or_mismatch_is_fatal_no_reselection':True,'output_paths_are_proposals_not_observed_existing_files':True,'requires_final_root_authorization_before_execution':True},
      'PRIVATE_SOURCE_BINDING.metadata.json':{'schema':'ndu.modal4.private-source-identities-metadata-only.v1','source_metadata_identity':identity(originals['PRIVATE_DESCRIPTOR_ADMISSION.original.json']),'rows':target_rows,'target_descriptor_reads_in_this_task':0,'target_payload_reads_in_this_task':0,'target_transfer_authorized':False,'target_read_authorized':False,'first_scientific_target_release':'Only frozen training wrapper may call load_once after full initial 192-payload cohort ACK and byte readback.','later_candidate_cache_reuse':'Reuse immutable load_once cache; each candidate output must be sealed and byte-verified before hard scoring. Direct has its own budget/capacity and 128 payloads.'},
      'EXPOSURE_BINDING.json':{'schema':'ndu.modal4.development-exposure.v1','cohort_identity':cohort,'fixed_original_ordinals':list(ORDINALS),'fixed_original_episodes':list(EPISODES),'selection_basis':'Parent preassigned next two original ordinals before this metadata work; no reward-based filtering, replacement or reordering.','all_16_previously_exposed':True,'not_new_holdout':True,'same_exposed_participant_data':True,'original_rows':history,'old_ordinal_0_1_negative_results_preserved':True,'old_ordinal_0_1_are_not_relabelled_unexecuted':True,'reserved_prospective_participants':list(RESERVED),'reservation_is_not_proof_labels_never_opened':True,**{k:h[k] for k in ('complete_for_all_historical_project_or_owner_data_access','foundation_pretraining_overlap','label_file_never_opened_claim','raw_annotation_file_reads_previously_reported','raw_annotation_history','unknown_history_is_not_unexposed')},'current_task_new_payload_reads':0,'current_task_new_scientific_calls':0},
      'RETENTION_INTERFACE.json':{'schema':'ndu.modal4.input-retention-interface.v1','cohort_identity':cohort,'base_identity':BASE_OWNER,'kernel_identity':KERNEL_ID,'row_map':[{'local_row':i,'original_ordinal':v,'episode_id':EPISODES[i],'group_id':GROUPS[i]} for i,v in enumerate(ORDINALS)],'phase_admission_required_fields':['cohort_identity','observation_identities','base_identity','actuator_identity','actuator_source_manifest_sha256'],'full_phase_additional_fields':['kernel_identity','critic_identity'],'observation_identities_type':'tuple of two actual ObservedPacket.identity strings in local row order; a JSON list does not relax the runtime tuple ABI.','not_yet_bound_actual_fields':['observation_identities','actuator_identity','actuator_source_manifest_sha256','critic_identity','operator_staging_receipt'],'do_not_use_pending_null_fields_as_admission':True,'original_ordinal_indexing':'Enumerate local row0/1 separately from original ordinal2/3; manifests indexed by original ordinal and EPISODES by local row.','embedding_indices':[[8,9,10,11],[12,13,14,15]],'embedding_conversion':'Retain exact raw/unit F32 pair and promote saved unit half to F64 through inherited loader; no renormalization or encoder rerun.','payload_receipt_semantics':['schema','kind','bundles','payloads','verified','sealed_file_identity'],'payload_receipt_exact_field_spelling':'Defined by the final retention module, which is not yet frozen; no invented active ABI.','target_first_load_requires_full_cohort_ACK_and_payload_readback':True,'initial_full_payloads':192,'independent_Direct_payloads':128,'candidate_cache_reuses_are_not_new_holdout':True,'no_other_authors_modules_modified':True},
      'SOURCE_PINS.json':{'schema':'ndu.modal4.input-metadata-source-pins.v1','sources':{n:{'path':str(workspace/rel),'bytes':sz,'sha256':sha} for n,(rel,sz,sha) in PINS.items()}},
      'METADATA_VALIDATION.json':{'schema':'ndu.modal4.input-metadata-validation.v1','passed':True,'checks_count':len(checks),'checks':checks,'only_fixed_saved_metadata_and_source_read':True,'candidate_numeric_modules_imported':0,'new_payload_or_target_reads':0,'normal_jobs_started':0,'Git_writes':0,'scientific_input_admission_claimed':False}}
    return originals,outputs

def save_new(path,raw):
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=raw: raise OSError('Metadata write differs')

def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,default=WORKSPACE);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    originals,outputs=project(a.workspace)
    a.output.mkdir(exist_ok=False);(a.output/'originals').mkdir()
    for n,raw in originals.items():save_new(a.output/'originals'/n,raw)
    for n,x in outputs.items():save_new(a.output/n,rendered(x))
    print(json.dumps({'passed':True,'metadata_checks':outputs['METADATA_VALIDATION.json']['checks_count'],'public_stage_files':16,'public_stage_bytes':144846,'cohort_identity':outputs['INPUT_SOURCE_BINDING.proposed.json']['cohort_identity'],'new_payload_reads':0,'new_target_reads':0,'normal_jobs_started':0},sort_keys=True))

if __name__=='__main__':main()
