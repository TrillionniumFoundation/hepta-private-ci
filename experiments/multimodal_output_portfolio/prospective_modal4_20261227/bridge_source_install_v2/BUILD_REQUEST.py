"""Freeze exact source-only transport and one normal operator request."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import zlib

OUT = Path(__file__).resolve().parent
SRC = Path('/workspace/scratch/29c21622cfa1/ndu_modal4_prospective_bridge_v2')
REMOTE = '/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2'
DEPENDENCY = '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2'
SOURCE_SHA = '9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268'


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def serialize(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()


def save(name,raw):
    path=OUT/name
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if path.read_bytes()!=raw:raise ValueError('Complete local original readback')
    return {'path':str(path),**identity(raw)}


def main():
    mfraw=(SRC/'SOURCE_MANIFEST.json').read_bytes()
    if identity(mfraw)['sha256']!=SOURCE_SHA:raise ValueError('Frozen source MF')
    mf=json.loads(mfraw)['files'];files={}
    if len(mf)!=12:raise ValueError('Exactly12 frozen members')
    for name,pin in sorted(mf.items()):
        raw=(SRC/name).read_bytes()
        if identity(raw)!=pin:raise ValueError('Original source identity')
        files[name]={**pin,'data_base64':base64.b64encode(raw).decode()}
    for name in ('SOURCE_MANIFEST.json','HANDOFF.json','FINAL_STATIC_REPORT.json','FINAL_MINIMAL_V1_TO_V2.patch'):
        raw=(SRC/name).read_bytes()
        files[name]={**identity(raw),'data_base64':base64.b64encode(raw).decode()}
    if len(files)!=16:raise ValueError('Exact16 original installation files')
    preparation=(OUT/'PREPARE_SOURCE_ONLY.py').read_bytes()
    ast.parse(preparation.decode(),filename='PREPARE_SOURCE_ONLY.py')
    deps=json.loads((SRC/'DEPENDENCY_REFERENCES.json').read_bytes())
    plan={'schema':'modal4.prospective-bridge.source-only-normal-plan.v2','host':'rog',
        'remote_root':REMOTE,'preparation_output':REMOTE+'/source_preparation_v1',
        'source_manifest_sha256':SOURCE_SHA,'source_members':12,'installed_originals':16,
        'Python_AST_compile_only':7,'existing_dependency_root':DEPENDENCY,
        'existing_dependency_source_manifest':deps['source_manifest'],
        'existing_dependency_executor_manifest':deps['executor_manifest'],
        'existing_dependency_source_members':80,'existing_dependency_executor_members':6,
        'source_and_dependencies_before_after_complete_hashes':True,
        'work_seconds':60,'normal_seconds':120,'cpu_soft_hard_seconds':[60,90],
        'memory_bytes':512<<20,'cpu_quota_percent':100,'nice':15,
        'original_and_archive_bytes_cap':8<<20,'file_size_cap':16<<20,'archive_members_cap':256,
        'candidate_imports':0,'candidate_calls':0,'checkpoint_export':0,'science_START':0,
        'seven_video_or_target_or_model_access':0,'existing_dependency_mutations':0,
        'actual_B_export_pins_stay_null':True,'actual_B_or_checkpoint_success_claimed':False,
        'actual_science_authorization':False,
        'future_export_CLI_contract':{
            'entry':REMOTE+'/source/export_checkpoint_once.py',
            'original_source':DEPENDENCY+'/source','original_execution':DEPENDENCY+'/execution',
            'required_actual_fields':['output','binding','publication','binding-sha256','publication-sha256','published-commit'],
            'source_manifest':SOURCE_SHA,'invoked_by_this_preparation':False},
        'authority':'Parent explicitly authorized one bounded create-only source-only materialization; source lacked installation root so this independent plan fixes it without changing any frozen member.'}
    package={'schema':'modal4.prospective-bridge.source-installation.v2','remote_root':REMOTE,
        'source_manifest_sha256':SOURCE_SHA,'files':files,'plan':plan,'preparation_source':preparation.decode()}
    body=serialize(package);compressed=zlib.compress(body,9)
    envelope=serialize({'schema':'modal4.source-transport.zlib.v1','original_identity':identity(body),
        'compressed_identity':identity(compressed),'compressed_base64':base64.b64encode(compressed).decode()})
    if len(envelope)>1<<20:raise ValueError('Normal stdin bound')
    request={'host':'rog','executable':'/usr/bin/python3.14',
        'args':['-I','-B','-c',preparation.decode()],'cwd':'/home/qian-qi/work',
        'env':{'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1',
            'MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'},
        'stdin':envelope.decode(),
        'idempotency_key':'ndu-modal4-prospective-bridge-sourceprep-first-29c21622-20261226-v2',
        'timeout_seconds':120,'cpu_quota_percent':100,'memory_max_bytes':512<<20,'nice':15}
    freeze={'schema':'modal4.prospective-source-preparation-local-freeze.v2',
        'preparation_source':{'path':str(OUT/'PREPARE_SOURCE_ONLY.py'),**identity(preparation)},
        'plan':save('PLAN.json',serialize(plan)),
        'installation_manifest':save('INSTALL_MANIFEST.json',serialize({n:{k:i[k] for k in ('bytes','sha256')} for n,i in files.items()})),
        'transport':save('INPUT.transport.original.json',envelope),
        'normal_request':save('OPERATOR_REQUEST.original.json',serialize(request)),
        'package_original_identity':identity(body),'package_compressed_identity':identity(compressed),
        'all16_originals_verified_before_transport':True,'no_candidate_imports':True,'no_remote_launch_yet':True}
    print(json.dumps(save('PREPARATION_FREEZE.json',serialize(freeze)),sort_keys=True))


if __name__=='__main__':
    main()
