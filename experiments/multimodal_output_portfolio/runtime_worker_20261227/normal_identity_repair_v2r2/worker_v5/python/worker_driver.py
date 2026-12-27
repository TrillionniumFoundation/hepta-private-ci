"""Fixed registered child entry. Inspect is not a scientific qualification.

No shell, network, account, training, target-reader or deployment interface.
The host pins this file and the full profile before spawning this child.
"""
import argparse
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import time
import traceback
import zipfile
START=time.monotonic()
sys.dont_write_bytecode=True

def bootstrap(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):raise ValueError('Fixed bootstrap path')
    with p.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:raise ValueError('Bootstrap file bound')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError('Bootstrap original changed')
    return raw
def bootstrap_json(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError('Duplicate profile key')
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Invalid profile number')))
def source_bootstrap(profile,script_root):
    files=profile.get('worker_files')
    if type(files) is not dict or set(files)!={'artifact_wire.py','worker_sources.py','worker_driver.py','worker_ndu.py','worker_readback.py'}:
        raise ValueError('Exact five fixed worker modules')
    for name,ref in files.items():
        raw=bootstrap(script_root/name,1<<20)
        if ref!={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}:raise ValueError('Worker dependency original differs')
    sys.path.insert(0,str(script_root))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=('inspect','retained-ndu-vjp'),required=True)
    for name in ('request','input-root','output','profile'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--profile-sha256',required=True);p.add_argument('--wall-millis',type=int,required=True)
    args=p.parse_args();script_root=Path(__file__).resolve().parent
    raw_profile=bootstrap(args.profile,1<<20)
    if hashlib.sha256(raw_profile).hexdigest()!=args.profile_sha256:raise ValueError('Host-pinned registration bytes')
    profile=bootstrap_json(raw_profile);source_bootstrap(profile,script_root)
    from artifact_wire import decode,load_inputs,decode_leaves,stable,put,canonical,descriptor,return_index,checked,parse_json,no_symlink
    from worker_sources import admit_profile,source_after
    request_raw=stable(args.request,66560);request=decode(request_raw)
    resources=request['resources'];out=no_symlink(args.output)
    if out.exists():raise ValueError('Create-only owned output')
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    failures=[];body=None;before=None;passed=False;exit_code=1;complete_result_index=None
    deadline=START+min(args.wall_millis,resources['wall_millis'])/1000
    def gate():
        if time.monotonic()>=deadline or time.time_ns()//1_000_000>=request['deadline_ms']:
            raise TimeoutError('Fixed worker deadline before next operation')
    def save(name,value):return put(out/name,canonical(value))
    try:
        put(out/'INVOCATION.original.bin',request_raw);put(out/'PROFILE.original.json',raw_profile)
        save('RUNTIME_PARENT.original.json',{'schema':'ndu.normal-parent-observation.v1',
            'environment_key':'HEPTA_RUNTIME_JOB_ID','job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
            'pid':os.getpid(),'ppid':os.getppid(),'source':'actual registered worker environment',
            'provenance_only':True,'authority':'DENY_ALL'})
        gate()
        cpu=resources['cpu_millis']//1000
        if args.mode=='retained-ndu-vjp':
            # One original NativeClient has a 25s hard CPU / 128MiB AS limit.
            # Reserve it explicitly; no per-process limit is called aggregate.
            if cpu<50 or resources['memory_bytes']<256<<20:raise ValueError('Two-process family minimum budget')
            cpu-=25;address_space=resources['memory_bytes']-(128<<20)
        else:
            cpu=max(1,cpu);address_space=resources['memory_bytes']
        resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
        resource.setrlimit(resource.RLIMIT_AS,(address_space,address_space))
        resource.setrlimit(resource.RLIMIT_FSIZE,(resources['retained_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        allowed=sorted(os.sched_getaffinity(0))
        if not allowed:raise ValueError('Permitted CPU required')
        os.sched_setaffinity(0,{allowed[0]})
        save('LIMITS.original.json',{'mode':args.mode,'affinity_before':allowed,'affinity_after':sorted(os.sched_getaffinity(0)),
            'rlimits':{k:list(resource.getrlimit(getattr(resource,k))) for k in ('RLIMIT_CPU','RLIMIT_AS','RLIMIT_FSIZE','RLIMIT_CORE')},
            'native_cpu_reserved_seconds':25 if args.mode!='inspect' else 0,'native_address_space_reserved':128<<20 if args.mode!='inspect' else 0})
        before=admit_profile(profile,request,args.mode,script_root,out)
        inputs=load_inputs(args.input_root,request)
        summary={'unique_artifacts':inputs['unique_artifacts'],'original_bytes':inputs['bytes'],
            'tensor_words':inputs['tensor_words'],'leaf_words':inputs['leaves']['word_count'],
            'retained_leaf_origin':inputs['leaves']['origin'],'request_sha256':request['request_sha256'],
            'body_digests':{k:descriptor(v) for k,v in inputs['bodies'].items()}}
        save('INPUT_BODIES_RETURN.original.json',summary)
        if inputs['leaves']['origin']!=profile['retained_leaf_origin']:raise ValueError('Original scalar origin differs')
        if shutil.disk_usage(out).free<resources['retained_bytes']+(64<<20):raise ValueError('Declared complete-prefix disk reserve')
        gate()
        native_starts=[]
        def audit(event,values):
            if event.startswith('socket.') or event.startswith('urllib.') or event in ('os.system','os.posix_spawn','os.fork'):
                raise RuntimeError('Network or alternative execution route outside this registered worker')
            if event=='subprocess.Popen':
                executable,argv=values[:2]
                if (args.mode!='retained-ndu-vjp' or str(executable)!=str(out/'native_numeric.original')
                    or list(argv)!=[str(out/'native_numeric.original')] or native_starts):
                    raise RuntimeError('Only one source-bound native numerical child')
                native_starts.append({'executable':str(executable),'argv':list(argv)})
        sys.addaudithook(audit)
        if args.mode=='inspect':
            # Real artifact inspection, not a stand-in model or synthetic score.
            body={'schema':'ndu.bounded-worker.inspection.v1','scope':'transport/artifact integration only',
                'input_bodies':summary,'model_calls':0,'native_calls':0,'codec_calls':0,
                'fd_calls':0,'target_reads':0,'scientific_entry_imported':False,'authority':'DENY_ALL'}
            if any(n in sys.modules for n in ('numpy','worker_ndu','qvi_batch','native_c0_client')):
                raise ValueError('Inspection cannot import a numerical candidate')
        else:
            from worker_ndu import run
            body=run(profile,request,inputs,out,gate)
        # Preserve complete returned product before post-return assertions.
        save('BODY_RETURN.original.json',body)
        save('NATIVE_STARTS.original.json',native_starts)
        gate();passed=True
    except BaseException as e:
        failures.append({'stage':'body','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
    finally:
        if before is not None:
            try:save('SOURCE_AFTER.json',source_after(profile,script_root,before))
            except BaseException as e:failures.append({'stage':'source_after','type':type(e).__name__,'message':str(e)})
        usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
        try:save('PROCESS.json',{'phase_status':'BODY_COMPLETE_AWAITING_ARCHIVE' if passed and not failures else 'FAILED',
            'mode':args.mode,'request_sha256':request['request_sha256'],'body_returned':body is not None,
            'failures':failures,'wall_seconds':time.monotonic()-START,'cpu_self_seconds':usage.ru_utime+usage.ru_stime,
            'cpu_children_seconds':children.ru_utime+children.ru_stime,'maximum_rss_kib':usage.ru_maxrss,
            'complete_runtime_success_requires_return_index_and_actual_exit_zero':True})
        except BaseException as e:failures.append({'stage':'process_retention','message':str(e)})
    try:
        save('RESULT.json',{'schema':'ndu.bounded-worker.result.v1','passed':passed and not failures,'mode':args.mode,
            'request_sha256':request['request_sha256'],'payload_sha256':request['payload_sha256'],
            'body':body,'errors':failures,'authority':'DENY_ALL','actual_hard_quality_claimed':False})
        # Include every complete original and every failure prefix present now.
        files={};total=0
        for path in sorted(out.rglob('*')):
            if path.is_dir():continue
            no_symlink(path);name=path.relative_to(out).as_posix();a=path.stat()
            if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1:raise ValueError('Single-link preserved output')
            total+=a.st_size
            if total>resources['retained_bytes']//2:raise ValueError('Original-plus-archive byte admission')
            h=hashlib.sha256()
            with path.open('rb') as f:
                for block in iter(lambda:f.read(65536),b''):h.update(block)
                b=os.fstat(f.fileno())
            if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns):raise ValueError('Original changed while sealing')
            files[name]={'bytes':a.st_size,'sha256':h.hexdigest()}
        archive=out/'ARTIFACTS.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            for name in files:z.write(out/name,name)
        with archive.open('rb') as f:os.fsync(f.fileno())
        archive_hash=hashlib.sha256()
        with archive.open('rb') as f:
            for block in iter(lambda:f.read(65536),b''):archive_hash.update(block)
        with zipfile.ZipFile(archive,'r') as z:
            if z.namelist()!=list(files) or z.testzip() is not None:raise ValueError('Complete archive member order/CRC')
            for name,want in files.items():
                h=hashlib.sha256();n=0
                with z.open(name) as f:
                    for block in iter(lambda:f.read(65536),b''):h.update(block);n+=len(block)
                if {'bytes':n,'sha256':h.hexdigest()}!=want:raise ValueError('Complete original archive SHA/EOF')
        archive_ref={'bytes':archive.stat().st_size,'sha256':archive_hash.hexdigest()}
        files['ARTIFACTS.zip']=archive_ref
        receipt={'archive':archive_ref,'member_count':len(files)-1,'full_member_sha_crc_eof':True,
            'excluded_final_controls':['ARTIFACTS.zip','ARCHIVE_RECEIPT.json','FINAL_STATUS.json','RETURN_INDEX.bin']}
        files['ARCHIVE_RECEIPT.json']=save('ARCHIVE_RECEIPT.json',receipt)
        if passed and not failures:
            gate()
            files['FINAL_STATUS.json']=save('FINAL_STATUS.json',{'status':'COMPLETE','request_sha256':request['request_sha256'],
                'wall_seconds':time.monotonic()-START,'all_originals_archived':True,'scientific_mode':args.mode!='inspect',
                'transport_outcome_is_not_scientific_qualification':True})
            index=return_index(request,args.mode,files)
            if sum(x['bytes'] for x in files.values())+len(index)>resources['retained_bytes']:raise ValueError('Final aggregate output cap')
            complete_result_index=put(out/'RETURN_INDEX.bin',index);exit_code=0
    except BaseException as e:
        failures.append({'stage':'archive_or_final_gate','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
    if exit_code:
        try:save('FINAL_FAILURE.json',{'errors':failures,'complete_result_index_is_authority':False})
        except BaseException:pass
    print(json.dumps({'mode':args.mode,'exit_code':exit_code,'request_sha256':request['request_sha256'],
        'complete_result_index':complete_result_index,
        'scientific_qualification_claimed':False,'failures':failures},sort_keys=True,allow_nan=False),flush=True)
    return exit_code
if __name__=='__main__':raise SystemExit(main())
