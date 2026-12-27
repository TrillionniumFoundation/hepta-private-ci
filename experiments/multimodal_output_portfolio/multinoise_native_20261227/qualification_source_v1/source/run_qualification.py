"""Fixed 16 tests plus explicit new real-wire calls; never invokes a compiler."""
import argparse,hashlib,importlib.util,json,os,platform,re,resource,shutil,signal,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-multinoise-native-qualification-29c21622-20261226-v1')
PYTHON={'bytes':7477160,'sha256':'52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'}
def load_support():
    # Python -I excludes the script directory. Load only four manifest-pinned
    # support modules; do not add an unverified directory to sys.path.
    if Path(__file__)!=ROOT/'source/run_qualification.py':raise ValueError('Fixed bootstrap source')
    if sys.argv.count('--source-sha')!=1:raise ValueError('One actual source manifest pin')
    expected=sys.argv[sys.argv.index('--source-sha')+1]
    with (ROOT/'source/SOURCE_MANIFEST.json').open('rb') as f:raw=f.read((1<<20)+1)
    if len(raw)>1<<20 or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Bootstrap source manifest SHA')
    rows=json.loads(raw)['files'];pins={row['name']:row for row in rows}
    if len(pins)!=len(rows):raise ValueError('Unique bootstrap manifest')
    for name in ('qio','qtests','qbuild','qwire'):
        path=ROOT/'source'/(name+'.py')
        if path.is_symlink():raise ValueError('No symlinked support module')
        with path.open('rb') as f:data=f.read((1<<20)+1)
        if {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}!={k:pins[name+'.py'][k] for k in ('bytes','sha256')}:raise ValueError('Pinned complete support module')
        module=importlib.util.module_from_spec(importlib.util.spec_from_file_location(name,path))
        sys.modules[name]=module;exec(compile(data,str(path),'exec'),module.__dict__)
if __name__=='__main__':load_support()
from qio import canonical,parse,identity,read,write,save,relative,preserve
import qbuild,qtests,qwire
def source_manifest(sha):
    raw=read(ROOT/'source/SOURCE_MANIFEST.json')
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('Exact published qualification source')
    rows=parse(raw)['files']
    for row in rows:
        if identity(ROOT/'source'/relative(row['name']),1<<20)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Qualification source words')
    return rows+[{'name':'SOURCE_MANIFEST.json','bytes':len(raw),'sha256':sha}]
def test_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(45,60));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
def run_tests(binary,pin,out,job,deadline):
    folder=out/'tests';folder.mkdir();command=[str(binary),'--test-threads=1','--nocapture','--format=pretty','--color=never']
    env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC','HEPTA_RUNTIME_JOB_ID':job}
    save(folder/'REQUEST.json',{'argv':command,'CPU_soft_hard':[45,60],'AS':512<<20,'wait_seconds':60,'compiled_artifact':pin})
    if identity(binary)!=pin:raise ValueError('Admitted test ELF changed')
    child=None;code=None;timeout=False;error=None;cleanup=[];start=time.monotonic()
    with (folder/'stdout.original').open('xb') as stdout,(folder/'stderr.original').open('xb') as stderr:
        try:
            child=subprocess.Popen(command,cwd=folder,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=test_limits)
            save(folder/'START.json',{'pid':child.pid,'normal_job_id':job})
            try:code=child.wait(timeout=min(60,max(0.001,deadline-time.monotonic())))
            except subprocess.TimeoutExpired:
                timeout=True
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                code=child.wait(timeout=5)
        except BaseException as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        finally:
            if child is not None and child.poll() is None:
                try:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    code=child.wait(timeout=5)
                except BaseException as e:cleanup.append({'stage':'kill_wait','error':repr(e)})
            for label,f in [('stdout',stdout),('stderr',stderr)]:
                try:f.flush();os.fsync(f.fileno())
                except BaseException as e:cleanup.append({'stage':label,'error':repr(e)})
    process={'exit_code':code,'timed_out':timeout,'error':error,'finalization_errors':cleanup,'wall_seconds':time.monotonic()-start,
        'stdout':identity(folder/'stdout.original',16<<20),'stderr':identity(folder/'stderr.original',16<<20)}
    save(folder/'PROCESS.json',process)
    if code!=0 or timeout or error or cleanup:raise RuntimeError('Frozen Rust test harness failed')
    if process['stderr']['bytes']!=0:raise ValueError('Unexpected original test harness stderr')
    if identity(binary)!=pin:raise ValueError('Test artifact changed')
    return read(folder/'stdout.original',16<<20),process
def main():
    ap=argparse.ArgumentParser()
    for key in ('source-sha','publication-sha','binding-sha','authorization-sha','commit'):ap.add_argument('--'+key,required=True)
    a=ap.parse_args();start=time.monotonic();deadline=start+180
    for key,value in vars(a).items():
        if re.fullmatch('[0-9a-f]{%d}'%(40 if key=='commit' else 64),value) is None:raise ValueError('Actual immutable control identities')
    if Path(__file__)!=ROOT/'source/run_qualification.py' or Path.cwd()!=ROOT:raise ValueError('Fixed new qualification root')
    if sys.executable!='/usr/bin/python3.14' or platform.system()!='Linux' or platform.machine()!='x86_64' or identity(Path(sys.executable),16<<20)!=PYTHON:raise ValueError('Selected Python original')
    job=os.environ.get('HEPTA_RUNTIME_JOB_ID','')
    if re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',job) is None:raise ValueError('Actual normal job identity')
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(40,120));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(384<<20,384<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    out=ROOT/'first_qualification_v1';out.mkdir(exist_ok=False);failure=None;errors=[];passed=False;test_process=None;wire_results={};rows=None
    try:
        rows=source_manifest(a.source_sha)
        for row in rows:write(out/'source'/row['name'],read(ROOT/'source'/row['name'],1<<20))
        controls={}
        for key,path,sha in [('publication','ROOT_ACTUAL_PUBLICATION.json',a.publication_sha),('binding','ROOT_COMPILE_BINDING.json',a.binding_sha),('authorization','ROOT_QUALIFICATION_AUTHORIZATION.json',a.authorization_sha)]:
            raw=read(ROOT/path);write(out/path,raw)
            if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('Actual qualification control SHA')
            controls[key]=parse(raw)
        pub=controls['publication'];auth=controls['authorization']
        if (pub.get('schema')!='ndu.multinoise.native-qualification-publication.v1' or pub.get('publication_verified') is not True
            or pub.get('commit')!=a.commit or re.fullmatch('[0-9a-f]{40}',pub.get('tree','')) is None
            or pub.get('source_manifest_sha256')!=a.source_sha or pub.get('files')!=rows):raise ValueError('Published new qualification source')
        if auth!={'schema':'ndu.multinoise.native-qualification-authorization.v1','execution_authorized':True,'source_manifest_sha256':a.source_sha,
            'compile_binding_sha256':a.binding_sha,'frozen_test_groups':16,'additional_real_wire_sessions':2,'additional_wire_C0_STEP':4,
            'additional_wire_VJP':4,'new_models_targets':0,'recompile':False,'automatic_retry':False}:raise ValueError('Exactly this separate qualification scope')
        if shutil.disk_usage(out).free<1<<30:raise ValueError('Fixed 1 GiB free reserve')
        config=parse(read(ROOT/'source/NATIVE_BINDING.json'));artifacts,matrix=qbuild.admit(controls['binding'],config,out)
        if time.monotonic()>=deadline:raise TimeoutError('No candidate after work deadline')
        raw,test_process=run_tests(*artifacts['tests'],out,job,deadline)
        fixtures,counts=qtests.analyse(raw,matrix,out/'tests')
        for kind in ('component','radial'):
            if time.monotonic()>=deadline:raise TimeoutError('No next wire after fixed work deadline')
            wire_results[kind]=qwire.run(*artifacts['worker'],config['native_source_manifest_sha256'],config['native_profile_sha256'],
                kind,fixtures[kind],out/('wire_'+kind),job,deadline)
        actual={'frozen_test_groups':16,'test_counts':counts,'new_wire_sessions':2,'new_wire_requests':14,'new_wire_C0_STEP_returns':4,
            'new_wire_VJP_returns':4,'new_wire_MAX_SELECT_returns':2,'combined_fresh_forward_returns':92,'combined_successful_VJP_returns':21,
            'actual_recompile_calls':0,'models_targets':0,'qualification_scope':'Pure synthetic numerical/transport qualification, not physical model or HIA registration.'}
        save(out/'ACTUAL_COUNTS.json',actual)
        if source_manifest(a.source_sha)!=rows:raise ValueError('Qualification source changed')
        save(out/'SOURCE_AFTER.json',{'source_manifest_sha256':a.source_sha,'files':rows,'unchanged':True});passed=True
    except BaseException as e:failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        def attempt(stage,f):
            try:return f()
            except BaseException as e:errors.append({'stage':stage,'error':repr(e)});return None
        attempt('error_original',lambda:save(out/'ERROR.original.json',failure))
        if not (out/'SOURCE_AFTER.json').exists():attempt('source_after_failure',lambda:save(out/'SOURCE_AFTER.json',{'files':source_manifest(a.source_sha),'retained_after_failure':True}))
        result={'schema':'ndu.multinoise.native-qualification-result.v1','passed':passed and failure is None,'error':failure,
            'test_process':test_process,'wire_results':wire_results,'normal_job_id':job,'wall_seconds':time.monotonic()-start,
            'source_manifest_sha256':a.source_sha,'compile_binding_sha256':a.binding_sha,'recompile_calls':0,'models_targets':0}
        attempt('result',lambda:save(out/'RESULT.json',result));archive=attempt('archive',lambda:preserve(out))
        receipt={'passed':passed and failure is None and archive is not None and not errors,'result':result,'archive':archive,'finalization_errors':list(errors)}
        attempt('receipt',lambda:save(Path(str(out)+'.RECEIPT.json'),receipt))
        print(canonical({'passed':receipt['passed'] and not errors,'error':failure,'finalization_errors':errors,'archive':archive}).decode(),end='')
    if not passed or failure is not None or errors:raise SystemExit(1)
if __name__=='__main__':main()
