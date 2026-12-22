"""Exclusive bounded launcher. A failure remains terminal; no automatic retry."""
from pathlib import Path
import argparse, hashlib, json, os, resource, shutil, signal, subprocess, sys, time, traceback

HERE=Path(__file__).resolve().parent
OUTPUT=HERE/'execution-v1'
LIMIT=16*1024*1024

def write(path,value):
    with path.open('x') as f:json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')

def pins(freeze):
    result=[]
    for e in freeze['files']:
        p=HERE/e['path'];b=p.read_bytes()
        ok=len(b)==e['bytes'] and hashlib.sha256(b).hexdigest()==e['sha256']
        result.append({'path':str(p),'ok':ok,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        if not ok:raise RuntimeError('source/input pin changed: '+str(p))
    for e in freeze['runtime_pins']:
        p=Path(e['path']);b=p.read_bytes()
        ok=len(b)==e['bytes'] and hashlib.sha256(b).hexdigest()==e['sha256']
        result.append({'path':str(p),'ok':ok,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        if not ok:raise RuntimeError('runtime pin changed: '+str(p))
    if sys.version!=freeze['python_version']:raise RuntimeError('Python version changed')
    return result

def restrict():
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE,(LIMIT,LIMIT))
    os.setsid()

def main(expected_freeze):
    fb=(HERE/'FREEZE.json').read_bytes()
    if hashlib.sha256(fb).hexdigest()!=expected_freeze:raise RuntimeError('FREEZE hash differs')
    freeze=json.loads(fb)
    if OUTPUT.exists():raise RuntimeError('output already exists; this run is never resumed')
    if shutil.disk_usage(HERE).free<128*1024*1024:raise RuntimeError('less than 128 MiB free')
    before=pins(freeze)
    OUTPUT.mkdir()
    start=time.perf_counter();own_cpu=time.process_time();ru0=resource.getrusage(resource.RUSAGE_CHILDREN)
    start_record={'freeze_sha256':expected_freeze,'source_and_runtime_pins':before,'output':str(OUTPUT),
                  'python':sys.executable,'version':sys.version,'platform':sys.platform,
                  'cpu_limit_seconds':60,'wall_limit_seconds':90,'address_space_bytes':512*1024*1024,
                  'total_output_limit_bytes':LIMIT,'free_bytes':shutil.disk_usage(HERE).free,
                  'scientific_command':[sys.executable,str(HERE/'projection_exact_v1.py'),'--output',str(OUTPUT)]}
    write(OUTPUT/'START.json',start_record)
    process=None;timed_out=False;exit_code=None;launch_error=None
    try:
        with (OUTPUT/'stdout.log').open('xb') as stdout,(OUTPUT/'stderr.log').open('xb') as stderr:
            process=subprocess.Popen(start_record['scientific_command'],stdout=stdout,stderr=stderr,preexec_fn=restrict)
            try:
                exit_code=process.wait(timeout=90)
            except subprocess.TimeoutExpired:
                timed_out=True;os.killpg(process.pid,signal.SIGKILL);exit_code=process.wait()
    except BaseException:
        launch_error=traceback.format_exc()
    ru1=resource.getrusage(resource.RUSAGE_CHILDREN)
    post_error=None
    try:
        after=pins(freeze)
    except BaseException:
        after=[];post_error=traceback.format_exc()
    file_entries=[]
    for p in sorted(OUTPUT.iterdir()):
        if p.is_file():
            b=p.read_bytes();file_entries.append({'path':p.name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    total=sum(e['bytes'] for e in file_entries)
    required={'CONTEXT_FRAMES.f32le','GROUPS.jsonl','ASSIGNMENT.i32le','PROJECTION_DISPLAY.f64le',
              'RESIDUAL_DISPLAY.f64le','TIME_DECOMPOSITION.json','TIME_REFINEMENT.json','CELL_SUMMARY.json',
              'GROUP_COUNTS.json','COUNTS.json','CHECKS.json','REPORT.json','OUTPUT_MANIFEST.json'}
    success=exit_code==0 and not timed_out and launch_error is None and post_error is None and total<LIMIT-32768
    success=success and required.issubset({e['path'] for e in file_entries})
    if success:
        manifest=json.loads((OUTPUT/'OUTPUT_MANIFEST.json').read_text())
        for e in manifest['files']:
            b=(OUTPUT/e['path']).read_bytes()
            if len(b)!=e['bytes'] or hashlib.sha256(b).hexdigest()!=e['sha256']:success=False
        checks=json.loads((OUTPUT/'CHECKS.json').read_text());success=success and checks['all_passed']
    result={'schema':'hepta.p15.causal-projection.launch-result.v1','success':bool(success),
            'child_exit_code':exit_code,'timed_out':timed_out,'launch_error':launch_error,'post_pin_error':post_error,
            'child_user_seconds':ru1.ru_utime-ru0.ru_utime,'child_system_seconds':ru1.ru_stime-ru0.ru_stime,
            'child_max_rss_kib_linux':ru1.ru_maxrss,'launcher_wall_seconds':time.perf_counter()-start,
            'launcher_own_cpu_seconds':time.process_time()-own_cpu,'output_bytes_before_final_receipts':total,
            'before_after_pins_equal':before==after,'files_before_final_receipts':file_entries,
            'scientific_attempts':1 if process is not None else 0,'automatic_retry':False}
    write(OUTPUT/'LAUNCH_RESULT.json',result)
    write(OUTPUT/'FINAL_OUTPUT_MANIFEST.json',{'files':[{'path':p.name,'bytes':p.stat().st_size,
           'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(OUTPUT.iterdir()) if p.is_file()],
           'manifest_self_excluded':True})
    if sum(p.stat().st_size for p in OUTPUT.iterdir() if p.is_file())>LIMIT:
        raise RuntimeError('aggregate output cap exceeded; result retained')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if success else 1

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--execute-frozen-once',action='store_true')
    parser.add_argument('--expected-freeze',required=True);a=parser.parse_args()
    if not a.execute_frozen_once:raise SystemExit('explicit one-shot flag required')
    raise SystemExit(main(a.expected_freeze))
