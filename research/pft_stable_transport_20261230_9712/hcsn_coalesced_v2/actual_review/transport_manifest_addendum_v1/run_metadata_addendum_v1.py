"""One bounded new metadata-only addendum; the original audit is never invoked."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

def ident(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def save(path,value):
    with path.open('xb') as f:
        f.write(json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n')
        f.flush();os.fsync(f.fileno())

def limits():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_CPU,(10,11))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--freeze',type=Path,required=True)
    p.add_argument('--freeze-sha256',required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    base=Path(__file__).resolve().parent
    a.out.mkdir(parents=False,exist_ok=False)
    start,cpu=time.perf_counter(),time.process_time()
    r={'schema':'pft.hcsn.transport-manifest.metadata-operator.v1','status':'started',
        'metadata_dispatches_attempted':0,'metadata_processes_started':0,'errors':[],
        'graph_or_scientific_dispatches':0,'automatic_retries':0,
        'source_before':{},'source_after':{},'input_freeze':None,
        'process':{'terminal_received':False,'exit_code':None,'cpu_seconds':None,'peak_rss_kib':None,
            'wall_seconds':None,'timed_out':False,'kill_attempted':0,'kill_sent':0,
            'reap_attempts':0,'terminal_unknown':True,
            'profile':{'wall_seconds':20,'cleanup_seconds':5,'address_space_bytes':268435456,
                'cpu_soft_seconds':10,'cpu_hard_seconds':11,'file_bytes':8388608,'cpu_affinity_count':1}}}
    save(a.out/'METADATA_OPERATOR_STARTED_V1.json',r)
    child,freeze,spawn_time=None,None,None
    def reap():
        r['process']['reap_attempts']+=1
        pid,status,usage=os.wait4(child.pid,os.WNOHANG)
        if pid:
            exit_code=os.waitstatus_to_exitcode(status)
            child.returncode=exit_code
            r['process'].update(terminal_received=True,terminal_unknown=False,exit_code=exit_code,
                cpu_seconds=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,
                cpu_user_seconds=usage.ru_utime,cpu_system_seconds=usage.ru_stime)
            return True
        return False
    try:
        raw=a.freeze.read_bytes()
        if ident(raw)['sha256']!=a.freeze_sha256: raise ValueError('freeze_identity')
        freeze=json.loads(raw)
        r['input_freeze']=ident(raw)
        if freeze['schema']!='pft.hcsn.transport-manifest.metadata-freeze.v1':raise ValueError('freeze_schema')
        for name,pin in freeze['files'].items():
            f=base/name
            if Path(name).is_absolute() or '..' in Path(name).parts or f.is_symlink():raise ValueError('source_name')
            r['source_before'][name]=ident(f.read_bytes())
            if r['source_before'][name]!=pin:raise ValueError('source_identity')
        required={'check_transport_manifest_v1.py','run_metadata_addendum_v1.py',
            'PROTOCOL_V1_ZH.md','INPUT_BINDINGS_V1.private.json'}
        if set(freeze['files'])!=required:raise ValueError('source_roster')
        command=[sys.executable,'-I','-B',str(base/'check_transport_manifest_v1.py'),
            '--bindings',str(base/'INPUT_BINDINGS_V1.private.json'),
            '--bindings-sha256',freeze['files']['INPUT_BINDINGS_V1.private.json']['sha256'],
            '--out',str(a.out/'audit')]
        with (a.out/'CHILD_STDOUT.txt').open('xb') as stdout,(a.out/'CHILD_STDERR.txt').open('xb') as stderr:
            r['metadata_dispatches_attempted']+=1
            spawn_time=time.perf_counter()
            child=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                start_new_session=True,preexec_fn=limits)
            r['metadata_processes_started']+=1
            while not reap():
                if time.perf_counter()-spawn_time>=20:
                    r['process']['timed_out']=True
                    break
                time.sleep(0.02)
    except BaseException as e:
        r['errors'].append({'stage':'operator','error_type':type(e).__name__})
    finally:
        if child is not None and not r['process']['terminal_received']:
            r['process']['kill_attempted']+=1
            try:
                os.killpg(child.pid,signal.SIGKILL)
                r['process']['kill_sent']+=1
            except ProcessLookupError:pass
            except BaseException as e:r['errors'].append({'stage':'kill','error_type':type(e).__name__})
            deadline=time.perf_counter()+5
            while time.perf_counter()<deadline and not r['process']['terminal_received']:
                try:
                    if reap():break
                except BaseException as e:
                    r['errors'].append({'stage':'reap','error_type':type(e).__name__});break
                time.sleep(0.02)
        if spawn_time is not None:r['process']['wall_seconds']=time.perf_counter()-spawn_time
        if freeze is not None:
            for name,pin in freeze['files'].items():
                try:r['source_after'][name]=ident((base/name).read_bytes())
                except BaseException as e:r['errors'].append({'stage':'source_after','file':name,'error_type':type(e).__name__})
            try:r['freeze_unchanged']=ident(a.freeze.read_bytes())==r['input_freeze']
            except BaseException:r['freeze_unchanged']=False
            r['source_unchanged']=r['source_before']==r['source_after']==freeze['files'] and r['freeze_unchanged']
        r['artifacts']={}
        for name in ['CHILD_STDOUT.txt','CHILD_STDERR.txt','audit/METADATA_ADDENDUM_RESULTS_V1.json']:
            try:r['artifacts'][name]=ident((a.out/name).read_bytes())
            except BaseException as e:r['errors'].append({'stage':'artifact','file':name,'error_type':type(e).__name__})
        try:
            result=json.loads((a.out/'audit/METADATA_ADDENDUM_RESULTS_V1.json').read_bytes())
            r['metadata_summary']={k:result[k] for k in ['status','checks_attempted','checks_passed','errors']}
        except BaseException as e:r['errors'].append({'stage':'audit_result','error_type':type(e).__name__})
        r['status']='passed' if not r['errors'] and r.get('source_unchanged') and r['process']['terminal_received'] and \
            r['process']['exit_code']==0 and not r['process']['timed_out'] and r.get('metadata_summary',{}).get('status')=='passed' else \
            'unknown' if r['process']['terminal_unknown'] and r['metadata_processes_started'] else 'failed'
        r['operator_cost_before_receipt_write']={'self_cpu_seconds':time.process_time()-cpu,
            'wall_seconds':time.perf_counter()-start,'self_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope':'separate audit parent; not original scientific cost'}
        save(a.out/'METADATA_OPERATOR_RECEIPT_V1.json',r)
    print(json.dumps({'status':r['status'],'process':r['process'],'summary':r.get('metadata_summary'),
        'errors':r['errors']},sort_keys=True),flush=True)
    return 0 if r['status']=='passed' else 1

if __name__=='__main__':
    raise SystemExit(main())

