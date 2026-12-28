"""Bounded supervisor for one immutable fixed-B Q147 experiment."""
from pathlib import Path
import datetime,hashlib,io,json,os,resource,signal,subprocess,sys,time,zipfile

def main():
    bundle_path,expected=sys.argv[1:]
    raw=Path(bundle_path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('bundle hash')
    root=Path('/tmp/wsp601614-bp4-conditional-q147-20261218-v2')
    root.mkdir(mode=0o700,exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        wanted={'PROTOCOL_FROZEN.json','METHOD.md','source/run_conditional_q147.py','source/rigorous_tanh.py',
                'source/common.py','source/limits.py','source/original.py','source/tensor_io.py',
                'source/environment_profile.py','source/fixed_value_core.py'}
        if len(names)!=len(wanted) or set(names)!=wanted:raise ValueError('exact source bundle closure')
        for name in names:
            path=root/name;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with path.open('xb') as f:f.write(z.read(name))
    protocol=root/'PROTOCOL_FROZEN.json';protocol_raw=protocol.read_bytes();ph=hashlib.sha256(protocol_raw).hexdigest()
    p=json.loads(protocol_raw);limits=p['limits']
    for path,pin in p['source_pins'].items():
        if hashlib.sha256((root/path).read_bytes()).hexdigest()!=pin:raise ValueError('source hash '+path)
    env=os.environ.copy()
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    def bounded():
        resource.setrlimit(resource.RLIMIT_AS,(limits['address_space_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_soft_seconds'],limits['cpu_hard_seconds']))
        resource.setrlimit(resource.RLIMIT_FSIZE,(limits['single_output_file_bytes'],)*2)
        os.nice(10)
    command=[p['python_executable'],str(root/'source/run_conditional_q147.py'),'--protocol',str(protocol),'--protocol-sha256',ph]
    receipt={'bundle_sha256':expected,'protocol_sha256':ph,'command':command,'limits':limits,
             'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'state':'starting'}
    with (root/'LAUNCH_CLAIM.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2)
    start=time.perf_counter()
    with (root/'EXECUTION.log').open('xb') as log:
        child=subprocess.Popen(command,cwd=root/'source',env=env,stdout=log,stderr=subprocess.STDOUT,
                               preexec_fn=bounded,start_new_session=True)
        try:
            rc=child.wait(timeout=limits['supervisor_wall_seconds']);receipt.update(state='exited',exit_code=rc)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid,signal.SIGKILL);child.wait();receipt.update(state='wall_budget_terminated',exit_code=child.returncode)
    receipt.update(wall_seconds=time.perf_counter()-start,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    with (root/'EXECUTION_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if receipt.get('exit_code')==0 else 1

if __name__=='__main__':sys.exit(main())
