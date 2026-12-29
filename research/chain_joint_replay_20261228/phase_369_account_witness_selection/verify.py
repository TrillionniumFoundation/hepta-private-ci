"""Offline evidence check for the ordinary account witness selection fixture."""
from pathlib import Path
import hashlib,json
d=Path(__file__).resolve().parent
def ck(x):
    if not x:raise ValueError('receipt mismatch')
def raw(n):return (d/n).read_bytes()
def get(n):return json.loads(raw(n))
for line in raw('SHA256SUMS').decode().splitlines():
    h,n=line.split(maxsplit=1)
    ck(Path(n).name==n and hashlib.sha256(raw(n)).hexdigest()==h)
case=get('freeze.json')
res=get('result.json')
log=raw('run.log')
ck(case['commit']=='23df6c2f4dd36052c767390dbe6e566ee7005c36' and case['tree']=='c9545dcf488403f5c1b5177703973a0a122046d8')
ck(case['source']==hashlib.sha256(raw('pq_parent_npq6_cli.rs')).hexdigest()=='f5ca50f60d1d6a5706a58479a9b590f883e862f3fb001a878ece503c500b465a')
ck(case['bin']=='51291db8965c918f30a9f4490a4a014a154a308c57009e95ad459146712137f9' and case['cli']=='1afce1066a64a2528f93da3c4c592a9bcd43ed2ff57a5788916ecd9ec9fea144')
ck(case['options']==['--exact',case['case'],'--test-threads=1','--nocapture'])
ck(res['exit']==0 and res['ok'] and res['elapsed_ns']>0 and res['log_sha']==res['raw_sha']==hashlib.sha256(log).hexdigest())
ck(('test '+case['case']+' ... ok').encode()in log and b'test result: ok. 1 passed; 0 failed; 0 ignored;'in log)
ck(case['case'].encode()in raw('older.log')and b'PQ_WITNESS_DEADLINE' in raw('older.log')and b'FAILED'in raw('older.log'))
print('current pass',res['elapsed_ns'],'ns; historical failure retained')