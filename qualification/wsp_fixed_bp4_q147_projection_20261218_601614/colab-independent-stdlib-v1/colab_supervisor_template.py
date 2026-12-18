"""Template; build_source.py prepends four frozen payload constants.
Only the child receives limits, avoiding mutation of a shared notebook kernel.
"""
import base64,datetime,hashlib,json,os,resource,signal,subprocess,sys,time,traceback
from pathlib import Path

def hepta_q147_verify_once():
    started=time.monotonic();receipt={'schema':'hepta.Q147.colab_stdlib_supervisor.v1','passed':False,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'witness_sha256':WITNESS_SHA,'verifier_sha256':VERIFIER_SHA,'verification_attempts':1,'optimizer_calls':0,'model_forward_calls':0,'policy_value_evaluations':0,'new_candidates':0}
    child=None
    try:
        root=Path('/tmp/hepta-q147-stdlib-proof-v1-'+WITNESS_SHA[:12]);root.mkdir(mode=0o700,exist_ok=False)
        witness=base64.b64decode(WITNESS_B64,validate=True);verifier=base64.b64decode(VERIFIER_B64,validate=True)
        if hashlib.sha256(witness).hexdigest()!=WITNESS_SHA or hashlib.sha256(verifier).hexdigest()!=VERIFIER_SHA:raise ValueError('frozen embedded payload hash')
        for name,raw in [('WITNESS.private.zip',witness),('verify_witness.py',verifier)]:
            with (root/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        cpus=sorted(os.sched_getaffinity(0))
        if not cpus:raise ValueError('no admitted CPU')
        cpu=cpus[0];env=os.environ.copy()
        for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[key]='1'
        env['PYTHONDONTWRITEBYTECODE']='1'
        bootstrap="""import os,resource,runpy,sys
cpu=int(sys.argv[1]);verifier=sys.argv[2];witness=sys.argv[3];digest=sys.argv[4]
os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_CPU,(120,120))
resource.setrlimit(resource.RLIMIT_FSIZE,(131072,131072))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
sys.argv=[verifier,witness,digest]
runpy.run_path(verifier,run_name='__main__')
"""
        command=[sys.executable,'-I','-S','-c',bootstrap,str(cpu),str(root/'verify_witness.py'),str(root/'WITNESS.private.zip'),WITNESS_SHA]
        receipt.update(command=command,requested_cpu=cpu,wall_limit_seconds=180,cpu_limit_seconds=120,address_space_bytes=536870912,stdout_stderr_file_limit_bytes=131072)
        with (root/'stdout.bin').open('xb') as out,(root/'stderr.bin').open('xb') as err:
            if time.monotonic()-started>=180:raise TimeoutError('preparation consumed wall budget')
            child=subprocess.Popen(command,stdout=out,stderr=err,cwd=root,env=env,start_new_session=True)
            try:receipt['exit_code']=child.wait(timeout=max(0.001,180-(time.monotonic()-started)));receipt['timed_out']=False
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL);child.wait();receipt['exit_code']=child.returncode;receipt['timed_out']=True
        out=(root/'stdout.bin').read_bytes();err=(root/'stderr.bin').read_bytes()
        if len(out)>131072 or len(err)>131072:raise ValueError('output extent')
        receipt.update(stdout_sha256=hashlib.sha256(out).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest(),stdout_bytes=len(out),stderr_bytes=len(err),stderr_utf8=err.decode('utf-8'))
        if out:
            result=json.loads(out);receipt['verification']=result
            receipt['passed']=receipt['exit_code']==0 and not receipt['timed_out'] and result['passed'] and result['witness_sha256']==WITNESS_SHA and result['cpu_affinity']==[cpu] and result['rlimit_cpu']==[120,120] and result['rlimit_as']==[536870912,536870912] and result['rlimit_fsize']==[131072,131072] and result['isolated']==1 and result['no_site']==1
    except BaseException as error:
        if child is not None and child.poll() is None:os.killpg(child.pid,signal.SIGKILL);child.wait()
        receipt.update(error=repr(error),traceback=traceback.format_exc())
    receipt.update(wall_seconds=time.monotonic()-started,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    print(json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False),flush=True)
    if not receipt['passed']:raise RuntimeError('frozen stdlib witness qualification failed; no rerun or adoption')

hepta_q147_verify_once()
