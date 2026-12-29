"""Freeze a successor N7 runtime port after complete recovered CPU28 evidence."""
from pathlib import Path
import ast
import base64
import gzip
import hashlib
import json
import os
import sys
import zipfile

OLD=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1')
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v2')
OLD_SHA='5fab1c7f502fd5982c18a8537b283de25e692df594d9b385e2b44ccdb4fce391'
EXECUTOR_SHA='1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'


def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def raw(path,cap,want=None):
    p=Path(path);assert p.is_absolute() and all(not q.is_symlink() for q in (p,*p.parents))
    a=p.stat();assert p.is_file() and a.st_nlink==1 and a.st_size<=cap
    b=p.read_bytes();c=p.stat()
    assert all(getattr(a,k)==getattr(c,k) for k in ('st_dev','st_ino','st_size','st_nlink','st_mtime_ns','st_ctime_ns'))
    if want is not None:assert pin(b)=={k:want[k] for k in ('bytes','sha256')}
    return b


def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def write(p,b):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert raw(p,len(b))==b
    return {'path':str(p),**pin(b)}


def main():
    spec=json.load(sys.stdin)
    original_manifest=raw(OLD/'frozen_source/SOURCE_MANIFEST.json',1<<20)
    assert pin(original_manifest)['sha256']==OLD_SHA
    mf=json.loads(original_manifest);files={n:raw(OLD/'frozen_source'/n,4<<20,p) for n,p in mf['files'].items()}
    cpu_packet=gzip.decompress(raw(spec['cpu_source_packet']['path'],2<<20,spec['cpu_source_packet']))
    assert len(cpu_packet)<=4<<20
    cpu=json.loads(cpu_packet)
    assert cpu['schema']=='ndu.cpu28.runtime-recovery-source-packet.v1'
    cpu_files={n:base64.b64decode(v,validate=True) for n,v in cpu['files'].items()}
    cpu_mf_raw=cpu_files['SOURCE_MANIFEST.json'];cpu_mf=json.loads(cpu_mf_raw)
    assert pin(cpu_mf_raw)['sha256']==cpu['source_manifest_sha256']==spec['cpu_source_manifest_sha256']
    assert set(cpu_files)==set(cpu_mf['files'])|{'SOURCE_MANIFEST.json'}
    for n,p in cpu_mf['files'].items():assert pin(cpu_files[n])==p
    for n,b in cpu_files.items():files['dependencies/cpu_recovery/'+n]=b
    files['CPU_RECOVERY_ADMISSION_PORT.json']=canonical({'schema':'ndu.n7.cpu-runtime-recovery-port.v1',
        'frozen':True,'source_manifest_sha256':cpu['source_manifest_sha256'],'files':cpu_mf['files'],
        'original_preselection_CPU_dependency_retained':True,'consumer_module_namespace':'separate read-only process',
        'actual_complete_CPU28_binding':spec['actual_cpu_binding_descriptor']})
    files['source/n7_cpu_recovery.py']=spec['helper_source'].encode()
    newroot=str(ROOT);oldroot=str(OLD)
    plan=json.loads(files['PLAN.json'])
    plan['root']=newroot
    for stage,row in plan['stages'].items():
        row['normal_key']=row['normal_key'].replace('recovery-native-link-93254713-v1','runtime-recovery-93254713-v2')
        row['output']=row['output'].replace('_r1','_r2')
    files['PLAN.json']=canonical(plan)
    text=files['source/n7_contract.py'].decode()
    assert oldroot in text
    text=text.replace(oldroot,newroot).replace('recovery-native-link-93254713-v1','runtime-recovery-93254713-v2')
    text=text.replace('ndu.modal4.prospective-evaluator.cpu.native-link-recovery.v1','ndu.modal4.prospective-evaluator.cpu.runtime-recovery.v2')
    for old,new in [('first_generation_r1','first_generation_r2'),('first_generation_readback_r1','first_generation_readback_r2'),
                    ('first_target_install_r1','first_target_install_r2'),('first_scoring_r1','first_scoring_r2')]:
        text=text.replace(old,new)
    files['source/n7_contract.py']=text.encode()
    text=files['source/n7_upstream.py'].decode()
    begin=text.index('def cpu_admit(');end=text.index('\ndef admit_upstream(',begin)
    text=text[:begin]+"""def cpu_admit(binding,*,source_root,output,expected_lock):
    from n7_cpu_recovery import admit_recovery
    return admit_recovery(binding,source_root=source_root,output=output,expected_lock=expected_lock)

"""+text[end:]
    text=text.replace("'schema':'ndu.modal4.prospective-public-producer-admission.v1'",
                      "'schema':'ndu.modal4.prospective-public-producer-runtime-recovery.v1'")
    text=text.replace("'encoder_lock_matches_plan':True,",
                      "'original_preselection_encoder_lock_matches_plan':True,\n        'actual_runtime_lock_is_original_preselection_lock':False,\n        'explicit_runtime_recovery_bridge':encoded['explicit_runtime_recovery_bridge'],")
    files['source/n7_upstream.py']=text.encode()
    text=files['source/bridge/pe_public.py'].decode()
    text=text.replace("'ndu.modal4.prospective-public-producer-admission.v1'",
                      "'ndu.modal4.prospective-public-producer-runtime-recovery.v1'")
    text=text.replace("'encoder_lock_matches_plan'","'original_preselection_encoder_lock_matches_plan'")
    text=text.replace("or audit['passed'] is not True or audit['preparation_plan_identity'] != plan['identity']",
                      "or audit['passed'] is not True or audit['preparation_plan_identity'] != plan['identity']\n            or audit['actual_runtime_lock_is_original_preselection_lock'] is not False")
    files['source/bridge/pe_public.py']=text.encode()
    lineage={'schema':'ndu.n7.cpu-runtime-recovery-source-lineage.v1','original_N7_source_manifest_sha256':OLD_SHA,
        'original_source_package_preserved':True,'new_CPU_source_manifest_sha256':cpu['source_manifest_sha256'],
        'original_CPU_dependency_and_preselection_plan_lock_unchanged':True,
        'new_runtime_execution_lock_not_claimed_byte_equal_to_old_lock':True,
        'upstream_public_audit_schema':'ndu.modal4.prospective-public-producer-runtime-recovery.v1',
        'mathematical_encoder_generation_scoring_and_target_release_order_unchanged':True,
        'only_bridge_change':'explicit provenance schema for original plan lock and successor actual runtime',
        'new_N7_root_and_once_keys':True,'old_G_R_T_S_not_replayed':True}
    files['CPU_RUNTIME_SOURCE_LINEAGE.json']=canonical(lineage)
    changed={n for n in mf['files'] if files[n]!=raw(OLD/'frozen_source'/n,4<<20)}
    assert changed=={'PLAN.json','source/n7_contract.py','source/n7_upstream.py','source/bridge/pe_public.py'}
    assert all(files[n]==raw(OLD/'frozen_source'/n,4<<20) for n in mf['files'] if n.startswith('vendor_b2/') or n.startswith('dependencies/'))
    ROOT.mkdir(mode=0o700,exist_ok=False)
    source=ROOT/'frozen_source';source.mkdir(mode=0o700)
    python_count=0
    for n,b in files.items():
        if n.endswith('.py'):ast.parse(b,filename=n);python_count+=1
        write(source/n,b)
    new_mf=canonical({**mf,'files':{n:pin(b) for n,b in sorted(files.items())}})
    newpin=write(source/'SOURCE_MANIFEST.json',new_mf)
    exe_raw=raw(OLD/'execution/EXECUTOR_MANIFEST.json',1<<20)
    assert pin(exe_raw)['sha256']==EXECUTOR_SHA
    for n,p in json.loads(exe_raw)['files'].items():write(ROOT/'execution'/n,raw(OLD/'execution'/n,1<<20,p))
    write(ROOT/'execution/EXECUTOR_MANIFEST.json',exe_raw)
    archive=ROOT/'SOURCE.original.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for p in sorted(ROOT.rglob('*')):
            if p.is_file() and p!=archive:z.write(p,p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():assert z.read(name)==raw(ROOT/name,4<<20)
    result={'schema':'ndu.n7.runtime-recovery-source-install.v1','passed':True,
        'source_manifest':newpin,'executor_manifest_sha256':EXECUTOR_SHA,
        'files':len(files)+1,'python_AST':python_count,'changed_original_members':sorted(changed),
        'archive':{'path':str(archive),**pin(raw(archive,8<<20))},
        'mathematical_modules_byte_identical':True,'private_target_payloads_read':0,'scientific_calls':0,
        'original_preparation_plan_identity':'fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8',
        'source_publication_kind':'immutable_runtime_source_package','preexecution_GitHub_commit':None}
    saved=write(ROOT/'SOURCE_INSTALL_RESULT.json',canonical(result))
    print(json.dumps({'passed':True,'result':saved,'source_manifest':newpin,
                      'files':result['files'],'source_archive':result['archive'],'scientific_calls':0},sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()

