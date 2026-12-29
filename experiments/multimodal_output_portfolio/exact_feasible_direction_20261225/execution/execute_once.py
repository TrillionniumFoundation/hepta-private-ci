"""Single frozen exact-arithmetic qualification; no automatic retry."""
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,signal,subprocess,sys,time,zipfile

def record(path):
    data=path.read_bytes()
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def write(path,value):
    with path.open('x') as handle:
        json.dump(value,handle,ensure_ascii=False,indent=2);handle.write('\n')
        handle.flush();os.fsync(handle.fileno())

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('publication_commit');parser.add_argument('executor_manifest_sha256')
    args=parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}',args.publication_commit):raise ValueError('Actual Git commit required')
    base=Path(__file__).resolve().parent;manifest=base/'EXECUTOR_MANIFEST.json'
    if record(manifest)['sha256']!=args.executor_manifest_sha256:raise ValueError('Executor manifest mismatch')
    for name,expected in json.loads(manifest.read_text())['files'].items():
        if record(base/name)!=expected:raise ValueError('Executor source mismatch: '+name)
    plan=json.loads((base/'PLAN_FIXED.json').read_text())
    source=Path(plan['source_directory']);source_manifest=source/'SOURCE_MANIFEST.json'
    if record(source_manifest)['sha256']!=plan['source_manifest_sha256']:raise ValueError('Scientific source manifest mismatch')
    members=json.loads(source_manifest.read_text())['files']
    for name,expected in members.items():
        if record(source/name)!=expected:raise ValueError('Scientific source mismatch: '+name)
    python=Path(plan['python'])
    if record(python)['sha256']!=plan['python_sha256']:raise ValueError('Python executable mismatch')
    if sys.version_info[:3]!=(3,12,16):raise ValueError('Executor Python version mismatch')
    root=Path(plan['execution_directory']);root.mkdir(parents=True,exist_ok=False)
    snapshot=root/'source';snapshot.mkdir()
    for name in list(members)+['SOURCE_MANIFEST.json']:shutil.copyfile(source/name,snapshot/name)
    for name,expected in members.items():
        if record(snapshot/name)!=expected:raise ValueError('Source snapshot mismatch')
    executor=root/'executor';executor.mkdir()
    for name in ['execute_once.py','PLAN_FIXED.json','EXECUTOR_MANIFEST.json']:shutil.copyfile(base/name,executor/name)
    selected_env={'PYTHONHASHSEED':'0','PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    env=os.environ.copy();env.update(selected_env)
    command=[str(python),str(snapshot/'qualify.py'),'--output',str(root/'output')]
    write(root/'EXECUTION_PLAN.json',dict(plan,publication_commit=args.publication_commit,executor_manifest_sha256=args.executor_manifest_sha256,actual_command=command,selected_environment=selected_env,execution_attempt=1))
    process=None;exit_code=None;timeout=False;exception=None
    start=time.monotonic()
    with (root/'stdout.txt').open('xb') as stdout,(root/'stderr.txt').open('xb') as stderr:
        try:
            process=subprocess.Popen(command,cwd=str(snapshot),env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            remaining=plan['process_group_wall_limit_seconds']-(time.monotonic()-start)
            if remaining<=0:raise subprocess.TimeoutExpired(command,plan['process_group_wall_limit_seconds'])
            exit_code=process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            timeout=True
            if process is not None:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                exit_code=process.wait()
        except BaseException as error:
            exception={'type':type(error).__name__,'message':str(error)}
            if process is not None:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                exit_code=process.wait()
    elapsed=time.monotonic()-start
    receipt={'schema':'hepta.exact-direction.execution-receipt.v1','publication_commit':args.publication_commit,'source_manifest_sha256':plan['source_manifest_sha256'],'executor_manifest_sha256':args.executor_manifest_sha256,'python_sha256':record(python)['sha256'],'exit_code':exit_code,'timeout':timeout,'exception':exception,'process_group_wall_seconds':elapsed,'process_group_wall_limit_seconds':plan['process_group_wall_limit_seconds'],'automatic_retries':0,'status':'child_completed' if exit_code==0 and not timeout and exception is None else 'failed_prefix_retained','scope':'Exact rational fixture qualification only; no model or training execution.'}
    write(root/'EXECUTION_RECEIPT.json',receipt)
    originals={str(p.relative_to(root)):record(p) for p in sorted(root.rglob('*')) if p.is_file()}
    write(root/'ORIGINAL_MANIFEST.json',{'schema':'hepta.exact-direction.originals.v1','files':originals})
    archive=Path(plan['original_archive'])
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(root.rglob('*')):
            if path.is_file():bundle.write(path,str(path.relative_to(root)))
    print(json.dumps({'receipt':receipt,'archive':str(archive),**record(archive)},ensure_ascii=False))
    if receipt['status']!='child_completed':raise SystemExit(1)

if __name__=='__main__':main()
