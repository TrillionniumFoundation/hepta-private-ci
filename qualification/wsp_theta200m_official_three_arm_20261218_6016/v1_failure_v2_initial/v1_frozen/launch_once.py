"""Bounded unique scientific launch, only after final input/profile review."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

def main():
    here=Path(__file__).resolve().parent
    protocol_path=here/'SCIENTIFIC_PROTOCOL_FROZEN.json'
    if len(sys.argv)!=3 or hashlib.sha256(protocol_path.read_bytes()).hexdigest()!=sys.argv[1]:raise ValueError('protocol identity')
    protocol=json.loads(protocol_path.read_text())
    if protocol['status']!='FROZEN_SCIENCE' or protocol['launcher_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest():raise ValueError('launcher identity/status')
    for key in ['assets_qualified_sha256','environment_qualified_sha256','worker_sha256']:
        value=protocol.get(key)
        if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):raise ValueError('unresolved '+key)
    if hashlib.sha256((here/'ROOT_EXECUTION_REVIEW.json').read_bytes()).hexdigest()!=sys.argv[2]:raise ValueError('root execution review identity')
    unit=protocol['unit'];intent=here/'LAUNCH_INTENT.json'
    if intent.exists():raise FileExistsError('already launched; reconcile original session')
    argv=['/usr/bin/systemd-run','--user','--wait','--pipe','--collect','--unit='+unit,
          '--property=Type=exec','--property=RuntimeMaxSec=2400','--property=TimeoutStopSec=5',
          '--property=KillMode=control-group','--property=MemoryMax='+str(protocol['cgroup_memory_max_bytes']),
          '--property=MemorySwapMax=0','--property=CPUQuota=200%','--property=TasksMax=64',
          '--property=Nice=15','--property=CPUAccounting=yes',
          protocol['python'],'-I','-B',str(here/'worker.py'),'--protocol',str(protocol_path),'--protocol-sha256',sys.argv[1]]
    with intent.open('x') as f:json.dump({'argv':argv,'protocol_sha256':sys.argv[1],'root_execution_review_sha256':sys.argv[2],'attempt':1},f,sort_keys=True,indent=2)
    start=time.monotonic();result={'completed':False}
    with (here/'STDOUT.raw').open('xb') as stdout,(here/'STDERR.raw').open('xb') as stderr:
        child=subprocess.Popen(argv,stdout=stdout,stderr=stderr,start_new_session=True)
        resource.setrlimit(resource.RLIMIT_CPU,(10,15))
        try:result['returncode']=child.wait(timeout=2420)
        except subprocess.TimeoutExpired:
            result['outer_timeout']=True
            for command in [['/usr/bin/systemctl','--user','kill','--kill-whom=all',unit],['/usr/bin/systemctl','--user','stop',unit]]:
                try:subprocess.run(command,capture_output=True,timeout=10,check=False)
                except Exception as exc:result.setdefault('cleanup_errors',[]).append(str(exc))
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            result['returncode']=child.wait(timeout=10)
    result.update(completed=True,wall_seconds=time.monotonic()-start,automatic_retries=0)
    for name in ['STDOUT.raw','STDERR.raw']:
        b=(here/name).read_bytes();result[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    (here/'EXECUTION_RECEIPT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result['returncode']==0 and not result.get('outer_timeout') else 1

if __name__=='__main__':sys.exit(main())
