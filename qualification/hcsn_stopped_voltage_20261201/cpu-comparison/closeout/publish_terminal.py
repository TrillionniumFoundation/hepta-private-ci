"""Wait for one frozen ROG research endpoint, then publish only the PR's terminal result subtree."""
import base64
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

REPO='TrillionniumFoundation/hepta-private-ci'
BRANCH='research/hcsn-stopped-voltage-telemetry-dec01'
PR=7750
PREFIX='qualification/hcsn_stopped_voltage_20261201/cpu-comparison/terminal'
RGROOT='/home/qian-qi/.local/state/hcsn-byte-time-roghold-20261201-e6f75'
GH='/opt/homebrew/bin/gh'
SSH='/usr/bin/ssh'
ROOT=Path(__file__).resolve().parent
EXPECTED={'full-test.json','source-checks.json','run-complete.json','process-clocks.jsonl','comparison.json','README.zh.md',*(f'{m}-{s}.json' for m in ('curve','transformer') for s in (38071,38113,38287))}

def save(path,obj):
    p=ROOT/path; q=p.with_suffix('.writing');q.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n');q.replace(p)

def api(path,method='GET',body=None):
    cmd=[GH,'api','--method',method,'repos/'+REPO+('/'+path if path else '')];payload=None
    if body is not None:cmd+=['--input','-'];payload=json.dumps(body).encode()
    result=subprocess.run(cmd,input=payload,capture_output=True,timeout=90)
    if result.returncode:raise RuntimeError('GitHub API '+path+' '+result.stderr.decode(errors='replace')[:550])
    return json.loads(result.stdout)

def branch_head():
    return api('git/ref/heads/'+BRANCH)['object']['sha']

def walk(tree):
    for name in PREFIX.split('/'):
        matches=[n for n in api('git/trees/'+tree)['tree'] if n['path']==name]
        if not matches:return {}
        assert len(matches)==1 and matches[0]['type']=='tree';tree=matches[0]['sha']
    return {r['path']:r['sha'] for r in api('git/trees/'+tree)['tree']}

def arm():
    pr=api('pulls/'+str(PR));assert pr['head']['ref']==BRANCH and pr['head']['repo']['full_name']==REPO
    repo=api('');assert repo['permissions']['push']
    ssh=['/usr/bin/ssh','-o','BatchMode=yes','-o','ConnectTimeout=15','-o','ServerAliveInterval=60','-o','ServerAliveCountMax=3','rog-ts']
    d=subprocess.run(ssh+['sha256sum '+RGROOT+'/terminal_results.py'],capture_output=True,timeout=35);d.check_returncode()
    assert d.stdout.split()[0].decode()==(ROOT/'solver.sha256').read_text().strip()
    return ssh

def receive(ssh):
    d=subprocess.run(ssh+['/usr/bin/python3 -B '+RGROOT+'/terminal_results.py'],capture_output=True)
    if d.returncode==255:raise ConnectionError(d.stderr.decode(errors='replace')[-300:])
    if d.returncode:raise RuntimeError('scientific validation did not finish: '+d.stderr.decode(errors='replace')[-1250:])
    packet=json.loads(d.stdout);assert set(packet)==EXPECTED;files={}
    for name,entry in packet.items():
        data=base64.b64decode(entry['base64'],validate=True);assert len(data)<=512000 and hashlib.sha256(data).hexdigest()==entry['sha256'];files[name]=data
    comp=json.loads(files['comparison.json']);assert set(comp['registered_first_observed_thresholds'])=={'38071','38113','38287'}
    return packet,files

def git_id(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()

def publish(files):
    expected={name:git_id(raw) for name,raw in files.items()};attempt=0
    for name,data in sorted(files.items()):
        result=api('git/blobs','POST',{'content':base64.b64encode(data).decode(),'encoding':'base64'});assert result['sha']==expected[name]
    while True:
        head=branch_head();parent=api('git/commits/'+head);old=walk(parent['tree']['sha'])
        for name,sha in old.items():
            if name in expected and expected[name]!=sha:raise ValueError('Conflicting prior terminal file '+name)
        if all(old.get(n)==s for n,s in expected.items()):return head
        entries=[dict(path=PREFIX+'/'+name,mode='100644',type='blob',sha=oid) for name,oid in sorted(expected.items())]
        tree=api('git/trees','POST',dict(base_tree=parent['tree']['sha'],tree=entries))
        c=api('git/commits','POST',dict(message='Verify all three original one-core language-training time endpoints',tree=tree['sha'],parents=[head]))
        try:api('git/refs/heads/'+BRANCH,'PATCH',dict(sha=c['sha'],force=False))
        except RuntimeError:
            if branch_head()!=head:continue
            raise
        got=walk(api('git/commits/'+branch_head())['tree']['sha']);assert all(got.get(n)==s for n,s in expected.items())
        return c['sha']

def main():
    if '--preflight' in sys.argv:
        ssh=arm();print(json.dumps({'head':branch_head(),'repo':REPO,'branch':BRANCH,'scope':PREFIX,'remote_solver_sha256':(ROOT/'solver.sha256').read_text().strip(),'ssh_original_run':True}));return
    with (ROOT/'publication.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);failed=0
        while True:
            try:
                ssh=arm();save('registered.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),pid=os.getpid(),pr=PR,repo=REPO,branch=BRANCH,scope=PREFIX,remote_solver_sha256=(ROOT/'solver.sha256').read_text().strip()))
                packet,files=receive(ssh);break
            except (ConnectionError,subprocess.TimeoutExpired,subprocess.CalledProcessError) as e:
                failed+=1;save('transport-recovery.json',dict(failures=failed,reason=str(e)[:350]));time.sleep(min(60,2**min(failed,6)))
        save('terminal-bundle.json',packet)
        for attempt in range(10):
            try:commit=publish(files);break
            except (RuntimeError,subprocess.TimeoutExpired) as e:
                if attempt==9: raise
                time.sleep(min(60,2**attempt))
        save('published.json',dict(commit=commit,scope=PREFIX,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()},published_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()));print(commit,flush=True)

if __name__=='__main__':main()
