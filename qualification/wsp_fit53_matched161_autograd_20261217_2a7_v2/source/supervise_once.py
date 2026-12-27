"""One owned process group, finite wall/CPU/RSS; no host service mutation."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,signal,subprocess,sys,time

ROOT=Path(__file__).resolve().parents[1]
def save(p,x):
    with p.open('x') as f:json.dump(x,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
def group_usage(pgid):
    rows=[];pages=os.sysconf('SC_PAGE_SIZE');hz=os.sysconf('SC_CLK_TCK')
    for p in Path('/proc').iterdir():
        if not p.name.isdecimal():continue
        try:
            text=(p/'stat').read_text();r=text[text.rfind(')')+2:].split()
            if int(r[2])!=pgid:continue
            rss=int((p/'statm').read_text().split()[1])*pages
            # Account live tasks plus reaped children at their surviving parent.
            cpu=sum(int(r[j]) for j in (11,12,13,14))/hz
            rows.append({'pid':int(p.name),'rss':rss,'cpu':cpu})
        except (OSError,ValueError,IndexError):continue
    return {'rss_bytes':sum(r['rss'] for r in rows),'cpu_seconds':sum(r['cpu'] for r in rows),'pids':[r['pid'] for r in rows]}

def main(expected,commit):
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(raw)
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('protocol pin')
    if str(ROOT)!=p['execution_root'] or str(Path(sys.executable).absolute())!=p['python_executable']:raise ValueError('frozen execution root/interpreter')
    for rel,pin in {**p['source_pins'],**p['declaration_pins']}.items():
        if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=pin:raise ValueError('source/declaration pin '+rel)
    inputs=(ROOT/'INPUT_MANIFEST.json').read_bytes()
    if hashlib.sha256(inputs).hexdigest()!=p['input_manifest_sha256']:raise ValueError('input manifest pin')
    for row in json.loads(inputs)['files']:
        rel=Path(row['path']);path=ROOT/rel
        if rel.is_absolute() or '..' in rel.parts or not path.resolve().is_relative_to(ROOT):raise ValueError('input path escape')
        b=path.read_bytes()
        if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):raise ValueError('input pin '+str(rel))
    if shutil.disk_usage(ROOT).free<p['limits']['minimum_free_bytes']:raise ValueError('initial disk reserve')
    for name in ('output','SCIENTIFIC_CLAIM.json','LAUNCH_INTENT.json','SUPERVISOR_RESULT.json'):
        if (ROOT/name).exists():raise ValueError('single execution already reserved: '+name)
    receipt=json.loads((ROOT/'FREEZE_GITHUB_RECEIPT.json').read_bytes())
    if receipt['commit']!=commit or receipt['protocol_sha256']!=expected or not receipt['checks'] or not all(x['ok'] for x in receipt['checks']):raise ValueError('remote freeze verification receipt')
    save(ROOT/'LAUNCH_INTENT.json',{'protocol_sha256':expected,'commit':commit,'supervisor_pid':os.getpid(),
        'request_id':p['request_id'],'one_scientific_launch':True})
    env=dict(os.environ)
    for k in p['thread_keys']:env[k]='1'
    start=time.monotonic();peak=0;peak_cpu=0;stopped=None
    with (ROOT/'RUN.stdout').open('xb') as a,(ROOT/'RUN.stderr').open('xb') as b:
        proc=subprocess.Popen([sys.executable,str(ROOT/'source/run_once.py'),'--protocol-sha256',expected],stdout=a,stderr=b,env=env,start_new_session=True)
        while proc.poll() is None:
            usage=group_usage(proc.pid);peak=max(peak,usage['rss_bytes']);peak_cpu=max(peak_cpu,usage['cpu_seconds'])
            if time.monotonic()-start>p['limits']['wall_seconds']:stopped='wall_seconds'
            elif usage['cpu_seconds']>p['limits']['process_group_cpu_seconds']:stopped='process_group_cpu_seconds'
            elif usage['rss_bytes']>p['limits']['process_group_rss_bytes']:stopped='process_group_rss_bytes'
            if stopped:
                try:os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    try:os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    proc.wait()
                break
            time.sleep(.1)
        rc=proc.wait()
    result={'returncode':rc,'stopped_by_budget':stopped,'wall_seconds':time.monotonic()-start,
        'peak_sampled_group_rss_bytes':peak,'maximum_observed_accounted_group_cpu_seconds':peak_cpu,
        'sample_interval_seconds':.1,'peak_not_instantaneous_resource_proof':True,'commit':commit,'protocol_sha256':expected}
    save(ROOT/'SUPERVISOR_RESULT.json',result);print(json.dumps(result),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--protocol-sha256',required=True);ap.add_argument('--commit',required=True)
    a=ap.parse_args();main(a.protocol_sha256,a.commit)

