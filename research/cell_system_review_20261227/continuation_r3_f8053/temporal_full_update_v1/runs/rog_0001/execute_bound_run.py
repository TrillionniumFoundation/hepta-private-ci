"""Verify the entire frozen input inventory, run once, preserve process output."""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path

def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,data):
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def main():
    p=argparse.ArgumentParser();p.add_argument('--run-root',type=Path,required=True)
    p.add_argument('--binding-sha256',required=True);p.add_argument('--launch-sha256',required=True)
    a=p.parse_args();wall=time.perf_counter_ns();cpu=time.process_time_ns()
    raw=(a.run_root/'PREEXECUTION_BINDING.json').read_bytes()
    if sha(raw)!=a.binding_sha256:raise ValueError('preexecution binding changed')
    b=json.loads(raw);source=a.run_root/'source'
    for name,item in b['files'].items():
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('unsafe input inventory')
        data=(source/relative).read_bytes()
        if len(data)!=item['bytes'] or sha(data)!=item['sha256']:raise ValueError('bound input changed '+name)
    resource=(a.run_root/'resource_evidence.json').read_bytes()
    if sha(resource)!=b['resource_evidence_sha256']:raise ValueError('resource record changed')
    launch_raw=(a.run_root/'LAUNCH_COMMAND.json').read_bytes()
    if sha(launch_raw)!=a.launch_sha256:raise ValueError('launch command changed')
    launch=json.loads(launch_raw);env=dict(os.environ);env.update(launch['env'])
    if (a.run_root/'qualification').exists():raise ValueError('refuse to execute over an existing attempt')
    child_start=time.perf_counter_ns()
    result=subprocess.run(launch['command'],env=env,cwd=a.run_root,capture_output=True,check=False)
    child_wall=time.perf_counter_ns()-child_start
    save(a.run_root/'qualification.stdout',result.stdout);save(a.run_root/'qualification.stderr',result.stderr)
    summary_path=a.run_root/'qualification/summary.json'
    summary=json.loads(summary_path.read_text()) if summary_path.exists() else None
    record={'schema':'hepta.full-update-operator-result.v1','returncode':result.returncode,
        'preexecution_binding_sha256':a.binding_sha256,'launch_command_sha256':a.launch_sha256,
        'input_files_verified':len(b['files']),'qualification_summary':summary,
        'stdout_sha256':sha(result.stdout),'stderr_sha256':sha(result.stderr),
        'child_process_wall_ns':child_wall,'operator_wall_ns':time.perf_counter_ns()-wall,
        'operator_cpu_ns_excludes_child':time.process_time_ns()-cpu,
        'interval_assessment_status':'pending; separate independent root route',
        'cloud_allocations':0,'provider_actual':'rog'}
    save(a.run_root/'OPERATOR_RESULT.json',(json.dumps(record,indent=2,sort_keys=True)+'\n').encode())
    print(result.stdout.decode(errors='replace'),flush=True)
    if result.stderr:print(result.stderr.decode(errors='replace'),flush=True)
    print(json.dumps({k:v for k,v in record.items() if k!='qualification_summary'}),flush=True)
    return result.returncode

if __name__=='__main__':raise SystemExit(main())
