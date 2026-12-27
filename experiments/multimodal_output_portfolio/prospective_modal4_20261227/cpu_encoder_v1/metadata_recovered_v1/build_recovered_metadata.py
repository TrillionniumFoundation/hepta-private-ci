"""Metadata-only reconstruction from unchanged source and saved actuals."""
import copy, hashlib, json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'source'; OUT=ROOT/'metadata_recovered_v1'
REMOTE='/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1'
SHA='9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825'
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def can(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():assert path.read_bytes()==raw,str(path)
    else:
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    assert path.read_bytes()==raw
    return {'path':str(path),**pin(raw)}
def put(name,value):return save(OUT/name,can(value))
def desc(path):return {'path':str(path),**pin(path.read_bytes())}
def main():
    mf_raw=(SOURCE/'SOURCE_MANIFEST.json').read_bytes();assert pin(mf_raw)['sha256']==SHA
    mf=json.loads(mf_raw);plan=json.loads((SOURCE/'CPU_PLAN.json').read_bytes())
    local=json.loads((ROOT/'actual_environment_v1/ENVIRONMENT_ACTUAL.local.json').read_bytes())
    proof=json.loads((ROOT/'actual_environment_v1/ENVIRONMENT_ADMISSION.local.json').read_bytes())
    policy=json.loads((OUT/'ENCODER_LOCK_POLICY.json').read_bytes())
    remote=copy.deepcopy(local);relocations=[]
    names={'result':'RESULT.json','environment':'ENVIRONMENT.original.json','process':'PROCESS.json',
           'source_before':'SOURCE_BEFORE.json','source_after':'SOURCE_AFTER.json'}
    for group in ('normal','originals'):
        for key,record in remote[group].items():
            dest=REMOTE+('/ENVIRONMENT_NORMAL_'+key.upper()+'.original.json' if group=='normal' else '/environment_actual_v1/'+names[key])
            relocations.append({'group':group,'key':key,'original_remote_path':dest,'local_readback_path':record['path'],
                                'bytes':record['bytes'],'sha256':record['sha256']});record['path']=dest
    lock={**policy,'environment_actual':remote,'environment_admission':proof}
    relocated=copy.deepcopy(lock);relocated['environment_actual']=local
    sys.path.insert(0,str(SOURCE))
    from cpu_lock import validate_lock
    assert validate_lock(relocated,SOURCE,SHA)==proof
    actual_lock=save(ROOT/'actual_environment_v1/ENCODER_LOCK.original.json',can(lock))
    binding=save(ROOT/'actual_environment_v1/ENVIRONMENT_ACTUAL.remote.json',can(remote))
    put('ENVIRONMENT_RELOCATION.json',{'schema':'ndu.cpu28.path-only-evidence-relocation.v1','records':relocations,
        'original_bytes_unchanged':True,'proof_original':desc(ROOT/'actual_environment_v1/ENVIRONMENT_ADMISSION.local.json')})
    put('ENCODER_LOCK.template.json',{**policy,'locked':False,'environment_actual':None,'environment_admission':None})
    put('ENVIRONMENT_ACTUAL.template.json',{'schema':'ndu.cpu28.environment-actual.v1','source_manifest_sha256':SHA,
        'job_id':None,'normal':dict.fromkeys(('request','start','status','logs')),'originals':dict.fromkeys(names)})
    put('PUBLICATION.template.json',{'schema':'ndu.cpu28.publication.v1','publication_verified':False,'commit':None,'tree':None,
        'source_manifest_sha256':SHA,'files':{**mf['files'],'SOURCE_MANIFEST.json':pin(mf_raw)},'scientific_execution_started':False})
    put('CPU_BINDING.template.json',{'schema':'ndu.cpu28.input-binding.v1','backend':'desktop-cpu-f32','execution_authorized':False,
        'encoder_source_manifest_sha256':SHA,'preparation_plan_identity':None,'idempotency_key':plan['idempotency_key'],
        'expected_fresh_forwards':28,'automatic_retry':False,'model_revision':policy['model_revision'],
        'model_freeze_identity':policy['model_freeze_identity'],'environment_requirement':policy['environment_requirement'],
        'encoder_lock':{'path':REMOTE+'/ENCODER_LOCK.original.json',**{k:actual_lock[k] for k in ('bytes','sha256')}},
        'public_manifest':None,'inputs':[]})
    put('CONSUMER_BINDING.template.json',{'schema':'ndu.modal4.cpu-encoder-consumer-binding.v1','backend':'desktop-cpu-f32',
        'reader_source_root':None,'source_manifest_sha256':SHA,'job_id':None,'normal':dict.fromkeys(('request','start','status','logs')),
        'profile_receipt':None,'controls_archive':None,'scientific_archive':None})
    for src,dest in [(SOURCE/'ENCODER_REQUEST.template.json','NORMAL_ENCODER_REQUEST.template.json'),
        (ROOT/'actual_environment_v1/NORMAL_REQUEST.json','NORMAL_ENVIRONMENT_REQUEST.original.json'),
        (ROOT/'actual_preparation_v1/NORMAL_REQUEST.json','NORMAL_SOURCE_PREPARATION_REQUEST.original.json')]:save(OUT/dest,src.read_bytes())
    writes=[]
    for key in ('start','status','logs'):
        path=ROOT/'actual_environment_v1'/('NORMAL_'+key.upper()+'.tool.json')
        writes.append({'local':desc(path),'remote_path':remote['normal'][key]['path'],'expected_version':'absent'})
    writes += [{'local':binding,'remote_path':REMOTE+'/ENVIRONMENT_ACTUAL_BINDING.json','expected_version':'absent'},
               {'local':actual_lock,'remote_path':REMOTE+'/ENCODER_LOCK.original.json','expected_version':'absent'}]
    put('REMOTE_METADATA_PUBLICATION_PLAN.json',{'schema':'ndu.cpu28.metadata-create-only.v1','host':'desktop','writes':writes,
        'request_already_saved':remote['normal']['request'],'immutable_environment_output_unchanged':True,'new_normal_jobs':0})
    put('RECOVERY_DISCLOSURE.json',{'schema':'ndu.cpu28.workspace-recovery.v1','source_unchanged':True,'source_manifest_sha256':SHA,
        'source_packet':desc(ROOT/'SOURCE_PACKET.json'),'source_recovered_from':'Exact previously cached packet and actual complete static ZIP',
        'outside_manifest_metadata':'New metadata_recovered_v1 bytes; not claimed identical to lost local metadata.',
        'old_missing_local_handoff':{'bytes':2914,'sha256':'548dd8158ab6b38d7454a549ceb803939a6cc672c5acd089aa6c4ebeee5da072'},
        'local_readback_failure_preserved':'actual_readback_v1/ASSEMBLY_V1_FAILURE.json',
        'local_correction':'Use observed preparation_v1/SOURCE_PACKET.original.json member. No source or actual normal rerun.',
        'actual_environment_success_does_not_grant_model_execution':True})
    print(json.dumps({'passed':True,'actual_lock':actual_lock,'binding':binding,'create_only_writes':len(writes)},sort_keys=True))
if __name__=='__main__':main()
