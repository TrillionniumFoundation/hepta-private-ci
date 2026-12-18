"""One original owner on the frozen backend; sampled wall/CPU/RSS controls, never retry."""
from pathlib import Path
import argparse,hashlib,json,os,resource,signal,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1]
def save(p,x):
    with p.open('x') as f:json.dump(x,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def group_usage(pgid):
    rows=[];pages=os.sysconf('SC_PAGE_SIZE');hz=os.sysconf('SC_CLK_TCK')
    for p in Path('/proc').iterdir():
        if not p.name.isdecimal():continue
        try:
            text=(p/'stat').read_text();r=text[text.rfind(')')+2:].split()
            if int(r[2])!=pgid:continue
            rows.append((int((p/'statm').read_text().split()[1])*pages,
                         sum(int(r[j]) for j in (11,12,13,14))/hz))
        except (OSError,ValueError,IndexError):continue
    return sum(x[0] for x in rows),sum(x[1] for x in rows)
def main(expected,commit):
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(raw)
    if hashlib.sha256(raw).hexdigest()!=expected or str(ROOT)!=p['fixed_root']:raise ValueError('protocol/root pin')
    for rel,pin in {**p['source_pins'],**p['declaration_pins']}.items():
        if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=pin:raise ValueError('source/declaration pin: '+rel)
    manifest_raw=(ROOT/'INPUT_MANIFEST.json').read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest()!=p['input_manifest_sha256']:raise ValueError('input manifest pin')
    for item in json.loads(manifest_raw)['files']:
        b=(ROOT/item['path']).read_bytes()
        if len(b)!=item['bytes'] or hashlib.sha256(b).hexdigest()!=item['sha256']:raise ValueError('input before child import: '+item['path'])
    for name in ('run','SCIENTIFIC_RUN_CLAIM.private.json','LAUNCH_INTENT.private.json','EXECUTION_RECEIPT.json'):
        if (ROOT/name).exists():raise ValueError('single execution already reserved: '+name)
    receipt=json.loads((ROOT/'FREEZE_GITHUB_RECEIPT.json').read_bytes())
    if receipt['commit']!=commit or not all(x['ok'] for x in receipt['checks']):raise ValueError('verified remote freeze receipt')
    save(ROOT/'LAUNCH_INTENT.private.json',{'protocol_sha256':expected,'commit':commit,'supervisor_pid':os.getpid(),
        'request_id':p['request_id'],'one_scientific_launch':True,'cross_host_registry_owner':'neuron_math_experiments; single original request on frozen backend','backend':p['resource']['backend']})
    env=dict(os.environ)
    for k in p['thread_keys']:env[k]='1'
    start=time.monotonic();peak=0;peak_cpu=0;stopped=None;ru0=resource.getrusage(resource.RUSAGE_CHILDREN)
    with (ROOT/'science.stdout.private.log').open('xb') as a,(ROOT/'science.stderr.private.log').open('xb') as b:
        proc=subprocess.Popen([sys.executable,str(ROOT/'source/parent_death_guard.py'),str(os.getpid()),'--output',str(ROOT/'run'),
            '--expected-protocol-sha256',expected],stdout=a,stderr=b,env=env,start_new_session=True)
        while proc.poll() is None:
            rss,cpu=group_usage(proc.pid);peak=max(peak,rss);peak_cpu=max(peak_cpu,cpu)
            if time.monotonic()-start>p['limits']['external_wall_seconds']:stopped='wall_seconds'
            elif cpu>p['limits']['process_group_cpu_seconds']:stopped='process_group_cpu_seconds'
            elif rss>p['limits']['rss_bytes']:stopped='process_group_rss_bytes'
            if stopped:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=1)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                break
            time.sleep(.1)
        rc=proc.wait()
    ru1=resource.getrusage(resource.RUSAGE_CHILDREN)
    result={'schema':'matched161-fixed-endpoint-challenge-execution-v1','returncode':rc,'stopped_by_budget':stopped,
        'wall_seconds':time.monotonic()-start,'peak_sampled_group_rss_bytes':peak,
        'maximum_observed_accounted_group_cpu_seconds':peak_cpu,
        'waited_child_cpu_seconds':(ru1.ru_utime+ru1.ru_stime)-(ru0.ru_utime+ru0.ru_stime),
        'sample_interval_seconds':.1,'peak_not_instantaneous_resource_proof':True,'commit':commit,'protocol_sha256':expected,
        'no_retry':True,'backend':p['resource']['backend'],'no_cloud_execution':p['resource']['backend']=='desktop_cpu_fallback','all_partial_files_retained':True}
    save(ROOT/'EXECUTION_RECEIPT.json',result);print(json.dumps(result),flush=True)
    raise SystemExit(rc if rc>=0 else 1)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--expected-protocol-sha256',required=True);ap.add_argument('--commit',required=True)
    a=ap.parse_args();main(a.expected_protocol_sha256,a.commit)
