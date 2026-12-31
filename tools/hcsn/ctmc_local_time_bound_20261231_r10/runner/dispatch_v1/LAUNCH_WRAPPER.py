import hashlib,json,os,sys,time
from pathlib import Path
start=time.monotonic()
os.sched_setaffinity(0,{0})
base=Path('/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_local_time_r10_source_v1')
p=base/'runner'/'run_isolated.py';b=p.read_bytes()
assert len(b)==19999 and hashlib.sha256(b).hexdigest()=='4b665c875c7aeac12b62db997618dde5baeebe361b1c0be8f6a7fc4eb7405a28'
m=(base/'runner'/'RUNNER_MANIFEST.json').read_bytes()
assert hashlib.sha256(m).hexdigest()=='86238f24c326cdb5840ff482ad6710cb8537c5f77815f067b36f8fdcf5ac5f62'
s=(base/'SOURCE_MANIFEST.json').read_bytes()
assert hashlib.sha256(s).hexdigest()=='4f2bad69e823ddd4bd3054e3512b3757eac302dc638f6204fbb0ae2ceed50e5d'
print(json.dumps({'stage':'launcher_identity_checked','affinity':sorted(os.sched_getaffinity(0)),
 'elapsed_seconds':time.monotonic()-start,'runner_sha256':hashlib.sha256(b).hexdigest()}),flush=True)
os.execv('/usr/bin/python3',['/usr/bin/python3','-B',str(p),'--source-root',str(base),
 '--input','/home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-signed-refined-r9-20261231-v1/science/RESULTS.json',
 '--provider','hepta-runtime-rog-cpu'])
