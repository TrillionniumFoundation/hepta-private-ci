"""Focused unchanged Rust tests exercising old paths on a single thread."""
import hashlib,json,subprocess,tempfile,os
from pathlib import Path
root=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=root) as tmp:
    cmd=['cargo','test','-j','1','--offline','--locked','--release','-p','codex-hepta-neuron','--lib','--',
         'lease_locked','witness','cell_journal_tests','journal_anchor_tests','--test-threads=1']
    p=subprocess.run(cmd,env=dict(os.environ,TMPDIR=tmp,CARGO_NET_OFFLINE='true'),cwd=root,text=True,capture_output=True,timeout=800)
summary=[line.strip() for line in p.stdout.splitlines() if line.startswith('test result:')]
tests=[line for line in p.stdout.splitlines() if line.startswith('test ') and ' ... ' in line]
counts={k:sum(v.endswith(' ... '+k) for v in tests) for k in ('ok','FAILED','ignored')}
if p.returncode or not summary or counts['FAILED'] or not counts['ok']:
    raise RuntimeError(p.stdout[-900:]+p.stderr[-850:])
print(json.dumps(dict(command=cmd,code=p.returncode,summary=summary,counts=counts,tests=tests),indent=2))
