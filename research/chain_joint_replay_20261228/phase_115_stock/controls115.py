"""Read two previously accepted controls unchanged. Neither can serve as this candidate."""
from pathlib import Path
import argparse
import hashlib
import json

def ok(check,msg):
 if not check: raise ValueError(msg)

def sha(raw): return hashlib.sha256(raw).hexdigest()
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('root',type=Path)
base=p.parse_args().root
output=Path(__file__).resolve().parent
ok(sha((output/'project115.py').read_bytes())=='a64952a028871ec073ad2f68da0e4856f41a1d21f7bef8b6102b9591a9b575d9','current script')
import runpy
m=runpy.run_path(str(output/'project115.py'))
verifier=base/'step87/audit/verify87.py'
ok(sha(verifier.read_bytes())==m['SCRIPTS'][verifier.name],'prior script identity')
prev=runpy.run_path(str(verifier))
audit={}
for name,kind,t in [('native83dispatch','dispatch',prev['PARENT']),('native108revoke','revoked',m['PARENT'])]:
 file=base/'step79dispatch'/name/'caller.log'
 ok(file.is_file() and not file.is_symlink(),'prior log')
 raw=file.read_bytes()
 observed=prev['trace_rows'](raw,kind,True,t)
 try:m['verify_caller'](raw,prev)
 except ValueError as exc: ok(str(exc)=='selected case','different expected reason')
 else:raise ValueError('wrongly accepted prior case')
 audit[kind]=dict(caller_sha256=sha(raw),selector=prev['CASES'][kind],phase_count=observed['marker_count'],stock_accepted=False,
                 prefix_recovered=observed['terminal_recovered_from_copy'],prefix_worker_exit=observed['isolated_copy_exit'],
                 parent_revision5_withdrawal=observed.get('rev5_replay_denied'),prior_criterion_passed=True)
print(json.dumps(audit,indent=2,sort_keys=True))
