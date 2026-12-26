from pathlib import Path
import sys, json, hashlib
from unittest import mock
sys.path.insert(0,'/dev/shm/pft_newton_reference_66c09050769a')
import numpy as np
from ce_newton_reference import FullVocabularyNewton
p=Path('/dev/shm/pft_newton_reference_66c09050769a/ce_newton_reference.py')
before=p.read_bytes()
out=Path('/tmp/pft_newton_independent_review_20261217')
out.mkdir(exist_ok=True)
def make():
    return FullVocabularyNewton(np.ones((2,1)),np.zeros((2,1)),np.zeros(2),
                                np.zeros(2,dtype=int),np.ones((1,1)),0.1,1.)
rows=[]
solver=make()
seen={}
def failing_state(delta,ledger=None,final=False):
    if ledger is not None:
        ledger.take('objective_gradient',final=final)
        seen['ledger']=ledger
    raise ValueError('independent initial state failure after one charged oracle')
with mock.patch.object(solver,'state',side_effect=failing_state):
    try:
        solver.fit()
        rows.append({'case':'initial_state_failure','structured_report_returned':True})
    except ValueError as exc:
        rows.append({'case':'initial_state_failure','structured_report_returned':False,
                     'exception':str(exc),'actual_ledger_counts':dict(seen['ledger'].counts),
                     'core_oracle_calls_already_charged':sum(seen['ledger'].counts.values())})
solver=make()
seen={}
old=solver.state
def remember_state(delta,ledger=None,final=False):
    seen['ledger']=ledger
    return old(delta,ledger,final)
with mock.patch.object(solver,'state',side_effect=remember_state), mock.patch.object(
        solver,'precondition',side_effect=np.linalg.LinAlgError(
            'independent initial preconditioner solve failure')):
    try:
        solver.fit()
        rows.append({'case':'initial_preconditioned_norm_failure',
                     'structured_report_returned':True})
    except np.linalg.LinAlgError as exc:
        rows.append({'case':'initial_preconditioned_norm_failure',
                     'structured_report_returned':False,'exception':str(exc),
                     'actual_ledger_counts':dict(seen['ledger'].counts),
                     'core_oracle_calls_already_charged':sum(seen['ledger'].counts.values())})
result={
    'scope':'independent failure-path observations only; no fitting or source edits',
    'source_git_sha':hashlib.sha1(b'blob '+str(len(before)).encode()+b'\0'+before).hexdigest(),
    'source_sha256':hashlib.sha256(before).hexdigest(),
    'source_unchanged':before==p.read_bytes(),'observations':rows,
    'numpy_version':np.__version__,'python':sys.version,
}
q=out/'INITIAL_FAILURE_ACCOUNTING_OBSERVATION.v1.json'
with q.open('x') as f:
    json.dump(result,f,indent=2)
    f.write('\n')
print(json.dumps(result))
