"""Track the archived prediction files to each authorized settlement."""
from pathlib import Path
import json,hashlib,sys
import numpy as np
D=Path(__file__).resolve().parent
base=D.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def paths(k):
 fl=['device/'+n for n in ('settle.py','new.npz','inputs.npz','forecast.npz','scores.npz','states.npz','arms.npz','prepare_panel.py')]
 fl += ['diagnose/results/transfer/seal.json','diagnose/results/transfer/sealed_paths.npz','ndu/results/new_seal.json','ndu/results/new_frozen.npz','ndu/results/new_family.npz','ndu/results/new_dual_frozen.npz','path/results/preregistered.json','path/results/renewal_plan.json','physical/results/seal.json','physical/results/locked.npz']
 fl+=['bias/results/fresh_'+q+'_actions.json'for q in 'BCF']
 for n in 'BCF'[:'BCF'.index(k)]:
  audit(n)
  fl+=['device/seal_'+n+'.json','device/'+n+'.npz','path/results/seal_'+n+'.json']
 if k!='B':fl+=['path/results/'+n for n in ('weights.npz','predictions.npz','renewal.npz','renewal_B.json')]
 return {f:sha(base/f)for f in sorted(fl)}
def lock(k):
 p=D/('seal_'+k+'.json')
 if not p.exists():
  assert not (D/(k+'.npz')).exists()
  p.write_text(json.dumps(dict(panel=k,inputs=paths(k)),sort_keys=True,indent=2)+'\n')
 assert json.loads(p.read_text())==dict(panel=k,inputs=paths(k))
 return sha(p)
def audit(k):
 p=D/('seal_'+k+'.json')
 a=np.load(D/(k+'.npz'),allow_pickle=False)
 assert p.is_file()and str(a[k+'_sealed'])==lock(k)
 s=np.load(D/'new.npz')
 ix=s[k+'_ix'];t=s[k+'_t']
 assert a[k+'_outcome'].shape==(len(t),5)
 m=a[k+'_missing'];v=a[k+'_pay']
 assert m.shape==(len(t),3)and v.shape==(len(t),3,2)
 assert np.array_equal((m[ix]==0),np.isfinite(v[ix]).all(-1))
 assert (v[ix,:,1][m[ix]==0]>=0).all()
 return {k:[len(t),len(ix),int((a[k+'_outcome'][ix,0]>=0).sum()),np.bincount(m[ix].ravel(),minlength=4).tolist()]}
if __name__=='__main__':
 k=sys.argv[1];assert k in ['B','C','F']
 if len(sys.argv)==2:print(lock(k))
 else:print(audit(k))
