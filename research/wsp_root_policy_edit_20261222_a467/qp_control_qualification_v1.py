"""Control qualification on the fixed four largest original177 graphs only."""
import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,'/tmp/wsp-neuron-a467-20261222')
import qp_common_v1 as c
base=Path('/tmp/wsp-neuron-a467-20261222')
p,np=c.protocol(base/'QP_PROTOCOL_V1.json','0a483f4b28b7922b296bee1907107404a8885647b0d1ce5a9e971bce7eae50bf')
dr,d,a=c.dataset(p,np)
indices=sorted(sorted(range(177),key=lambda i:(-d['cases'][i]['states'],i))[:4])
assert max(d['cases'][i]['states'] for i in indices)==1035
root=base/'qp_control_qualification_v1';root.mkdir(mode=0o700,exist_ok=False)
p=dict(p,mode='fixed_control_qualification',output_root=str(root),control_indices=indices,
    control_role='Existing E6/R3/Adam/old-primary only; no QP fit, no new model or world')
raw=c.encoded(p);protocol=base/'QP_CONTROL_QUALIFICATION_V1.json'
with protocol.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
protocol.chmod(0o600)
barrier=c.save(root,'TENTATIVE_BARRIER.json',dict(all101_accounted=False,candidates=[],
    fixed_control_qualification=True,no_solver_executed=True))
job=c.save(root,'job.json',dict(batch=0,indices=indices,barrier=barrier))
c.save(root,'QUALIFICATION_DECLARATION.json',dict(indices=indices,
    states=[d['cases'][i]['states'] for i in indices],
    no_QP_fitting=True,new_worlds=0,confirmation_worlds_read=0,
    protocol=c.pin(raw),CPU_soft=45,CPU_hard=46,wall=60))
os.execv(sys.executable,[sys.executable,str(base/'qp_evaluate_v1.py'),
    str(protocol),c.pin(raw)['sha256'],str(root/job['file'])])
