import datetime,hashlib,json,os,pathlib,resource,subprocess,sys,time
root=pathlib.Path('/tmp/ndu-law-training-root-20261215')
record=root/'preflight'/'execution_v2.json'
receipt=dict(request_id='ndu-reset-gap-law-20261215-v2',route='local_reference',
    started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    cpu_soft_limit_seconds=180,cpu_hard_limit_seconds=181,
    address_space_limit_bytes=512*1024**2,outer_wall_limit_seconds=200,
    numeric_threads=1,prioritized_runtime_observation='H authoritative reads timed out; no remote job duplicated',
    training_steps=0,neural_forward_calls=0,complete=False)
with record.open('x') as stream:json.dump(receipt,stream,indent=2);stream.write('\n')
environment=dict(os.environ)
environment.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
    NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
command=[sys.executable,str(root/'source_v2'/'verify_reset_gap_law.py'),
    '--bindings',str(root/'source_v2'/'reset_gap_bindings.json'),
    '--output',str(root/'actual_v2'),'--route','local_reference']
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(180,181))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
started=time.perf_counter()
try:
    with (root/'preflight'/'science_v2.stdout').open('x') as out,(root/'preflight'/'science_v2.stderr').open('x') as err:
        run=subprocess.run(command,env=environment,stdout=out,stderr=err,
            timeout=200,preexec_fn=limits,check=False)
    receipt['returncode']=run.returncode
    receipt['complete']=run.returncode==0
except Exception as exc:
    receipt['supervisor_error']=type(exc).__name__+': '+str(exc)
receipt['outer_wall_seconds']=time.perf_counter()-started
receipt['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
receipt['source_preflight_sha256']=hashlib.sha256((root/'preflight'/'source_preflight_v2.json').read_bytes()).hexdigest()
record.write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
raise SystemExit(0 if receipt['complete'] else 1)
