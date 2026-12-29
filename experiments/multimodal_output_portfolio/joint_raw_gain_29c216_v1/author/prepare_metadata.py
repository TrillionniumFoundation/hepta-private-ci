"""Author-only metadata materialization; imports no candidate or numerical library."""
from pathlib import Path
import hashlib,json,shutil

ROOT=Path(__file__).resolve().parents[1]
REPO=Path('/workspace/scratch/29c21622cfa1/hepta-private-ci/experiments/multimodal_output_portfolio')


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(name,value):
    path=ROOT/name;path.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(raw)
    if path.read_bytes()!=raw:raise ValueError('Author metadata full readback')


def main():
    paired=ROOT/'dependencies/paired';public=json.loads((paired/'metadata/PUBLIC_INPUT_BINDING.original.json').read_bytes())
    checkpoint=json.loads((paired/'metadata/JOINT_CHECKPOINT_METADATA.json').read_bytes())
    lock=json.loads((paired/'dependencies/base/bindings/ENVIRONMENT_LOCK.json').read_bytes())
    files=[]
    for role,key in (('observed','observed_files'),('fixed_encoder_pair','embedding_files')):
        for row,pins in enumerate(public[key]):
            for mode,p in enumerate(pins):files.append({'role':role,'row':row,'mode':mode,'file':p})
    base_names=[n[len('base__'):] for n in checkpoint['arrays'] if n.startswith('base__')]
    if len(base_names)!=23 or len(checkpoint['arrays'])!=58:raise ValueError('Existing exact descriptor inventory')
    for role,pin_,names,count in (
        ('original23_npz',public['owner_npz'],base_names,23),
        ('original_kernel_npz',public['kernel_npz'],['kernel_weight','kernel_bias'],63),
        ('original_B2_shared_checkpoint',{k:checkpoint[k] for k in ('path','bytes','sha256')},list(checkpoint['arrays']),58)):
        files.append({'role':role,'file':pin_,'selected_npz_members':names,'original_npz_member_count':count})
    files.append({'role':'original_public_transfer_receipt','file':public['public_preparation']['record']})
    files.append({'role':'original_python_executable','file':lock['python']})
    for name,item in lock['dependency_files'].items():files.append({'role':'original_numpy_file:'+name,'file':item})
    if len(files)!=23:raise ValueError('20 original inputs/receipt plus3 original environment files')
    write('metadata/INPUT_FILES.json',{'schema':'ndu.joint-raw-gain.original-files.v1','files':files,
        'episodes':['P18_08','P31_06'],'whole_annotation_history_not_erased':True,
        'foundation_encoder_parameters_loaded':False,'new_target_descriptors_or_payloads':False,
        'private_bodies_read_by_this_author_script':0,'selected_NPY_directory_cap':14<<20,
        'full58_raw_descriptor_bytes':sum(v['raw_words']['bytes'] for v in checkpoint['arrays'].values())})
    h2mf=REPO/'controlled_generation_h2_29c216_v3r1/SOURCE_MANIFEST.json';raw=h2mf.read_bytes()
    if pin(raw)['sha256']!='63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc':raise ValueError('Original H2 MF')
    dst=ROOT/'provenance/H2_SOURCE_MANIFEST.original.json';dst.parent.mkdir(exist_ok=True)
    with dst.open('xb') as f:f.write(raw)
    mf=json.loads(raw);h2rows=[]
    for path in sorted((ROOT/'dependencies/h2').glob('*.py')):
        want=mf['files']['source/'+path.name];actual=pin(path.read_bytes())
        if actual!=want:raise ValueError('Exact H2 original '+path.name)
        h2rows.append({'name':'dependencies/h2/'+path.name,**actual})
    write('metadata/H2_EXACT_INHERITANCE.json',{'source_manifest':pin(raw),'files':h2rows,
        'changed_original_scientific_modules':0,'candidate_imports':0})
    resource={'wall_seconds':{'math':480,'close':60,'absolute_total':540},'cpu_soft_hard':[500,540],
        'address_space_bytes':3<<30,'complete_evidence_bytes':256<<20,'typed_evidence_subcap':240<<20,
        'control_metadata_subcap':16<<20,'archive_bytes':288<<20,
        'control_partition':{'inside_run':8<<20,'archive_report':7<<20,'receipt':1<<20},
        'unique_raw_blob_bytes':232<<20,'free_disk_before_entry':1<<30,
        'unique_stencil_node_bytes':32<<20,'unique_skeleton_node_bytes':16<<20,
        'selected_original_NPY_member_bytes':14<<20,'pre_input_virtual_memory_bytes':1<<30,
        'max_log_bytes_per_stream':1<<20,'all_caps_are_limits_not_measured_consumption':True,
        'cloud_public600_or_private96_artifact_admitted':False,'no_automatic_retry':True}
    write('metadata/RESOURCE_CONTRACT.json',resource)
    base='/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1';src=base+'/source_package';out=base+'/first_fixed_vector_v1'
    write('templates/ROOT_RUN_BINDING.template.json',{'schema':'ndu.joint-raw-gain.root-binding.v1',
        'profile':'ndu.mm4.joint-raw-gain.flow-qualification.v1','source_manifest_sha256':None,
        'normal_key':'ndu-joint-raw-gain-first-29c21622-v1','output_root':out,'resource_limits':resource,
        'publication':{'commit':None,'source_manifest_sha256':None,'root_review':None},
        'stage':'target-free-vector-qualification-on-exposed-development','no_retry':True,'automatic_adoption':False})
    write('templates/ROOT_SOURCE_REVIEW.template.json',{'schema':'ndu.joint-raw-gain.root-review.v1',
        'source_manifest_sha256':None,'publication_commit':None,'source_review_passed':False,
        'single_fixed_qualification_authorized':False,'exact_ROG_environment_and_private_inputs_admitted':False,
        'preflight':None,'author_performed_candidate_calls':0})
    normal={'host':'rog','executable':'/usr/bin/python3.14','cwd':base,'cpu_quota_percent':100,
        'memory_max_bytes':3<<30,'nice':15,'timeout_seconds':600,'idempotency_key':'ndu-joint-raw-gain-first-29c21622-v1',
        'args':['-I','-B','-u',src+'/source/run_once.py','--root',src,'--source-sha','<SOURCE_MANIFEST_SHA256>',
        '--binding',base+'/controls/ROOT_RUN_BINDING.json','--binding-sha','<ROOT_RUN_BINDING_SHA256>','--output',out]}
    write('templates/NORMAL_REQUEST.template.json',normal)
    prepare={'host':'rog','executable':'/usr/bin/python3.14','cwd':'/home/qian-qi/work','cpu_quota_percent':100,
        'memory_max_bytes':256<<20,'nice':15,'timeout_seconds':90,'idempotency_key':'ndu-joint-raw-gain-source-install-29c21622-v1',
        'args':['-I','-B','-u',base+'/incoming/prepare_install.py','--archive',base+'/incoming/SOURCE_ORIGINALS.zip',
        '--archive-sha','<SOURCE_ZIP_SHA256>','--archive-bytes','<SOURCE_ZIP_BYTES>','--source-sha','<SOURCE_MANIFEST_SHA256>',
        '--destination',src,'--report-dir',base+'/source_install_once_v1']}
    write('templates/SOURCE_INSTALL_REQUEST.template.json',prepare)
    pf=dict(prepare,idempotency_key='ndu-joint-raw-gain-preflight-29c21622-v1',
        args=['-I','-B','-u',src+'/executor/preflight.py','--root',src,'--source-sha','<SOURCE_MANIFEST_SHA256>',
        '--future-output-parent',base,'--output',base+'/preflight_once_v1'])
    write('templates/PREFLIGHT_REQUEST.template.json',pf)
    write('templates/READBACK_INPUT.template.json',{'schema':'ndu.joint-raw-gain.saved-input.v1','source_manifest_sha256':None,
        'normal':{'job_id':None,'request':None,'start':None,'status':None,'logs':None,
            'representation':'tool-envelope','start_representation':'tool-envelope'},
        'output_root':out,'run_binding':None,'receipt':None,'archive_report':None,'archive':None})
    reader=dict(normal,idempotency_key='ndu-joint-raw-gain-independent-readback-29c21622-v1',timeout_seconds=330,
        args=['-I','-B','-u',src+'/source/verify_saved.py','--root',src,'--source-sha','<SOURCE_MANIFEST_SHA256>',
        '--binding',base+'/controls/READBACK_INPUT.json','--binding-sha','<READBACK_INPUT_SHA256>',
        '--output',base+'/independent_readback_once_v1'])
    write('templates/READBACK_REQUEST.template.json',reader)
    write('metadata/EXPECTED_OUTPUTS.json',{'scientific_root':out,'required':['run/RESULT.json','run/PROCESS.json',
        'run/ADMISSION.json','run/ENVIRONMENT.json','run/SOURCE_BEFORE.json','run/SOURCE_AFTER.json','run/RETENTION_CLOSE.json',
        'run/evidence/INDEX.json','ORIGINALS.zip','ARCHIVE_REPORT.json','RECEIPT.json'],
        'failed_prefix':'run/FAILED_PREFIX.json','deadline_exit_may_only_leave_prior_durable_prefix':True,
        'independent_readback':['RESULT.json','READBACK_FULL_RETURN.json'],'actual_pins_known':False})
    print(json.dumps({'metadata_written':True,'external_descriptor_count':len(files),
        'candidate_imports':0,'candidate_functions_called':0,'private_body_reads':0},sort_keys=True))


if __name__=='__main__':main()
