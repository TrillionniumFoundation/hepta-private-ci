import hashlib,json
from pathlib import Path
import numpy as np
base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
folder=base/'feedback_confirmation_v1_retry/check';trained=base/'feedback_learning_v1/training'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((folder/'MANIFEST.json').read_text());assert all(digest(folder/n)==s for n,s in manifest.items())
seal=json.loads((trained/'HEAD_SEAL.json').read_text());assert all(digest(trained/n)==s for n,s in seal['sha256'].items())
a=np.load(folder/'check_arrays.npz',allow_pickle=False);h=np.load(trained/'heads.npz',allow_pickle=False);r=json.loads((folder/'RESULTS.json').read_text())
times=(.8,1.15,1.4,1.85,2.,2.45);errors={'mse':0.,'zero_mse':0.,'nmse':0.,'bias2':0.,'centered_mse':0.,'mesh_nmse':0.,'head_prediction':0.}
for row in r['rows']:
 key=str(row['seed'])+'__'+row['arm'];prefix=row['regime']+'__'+key+'__'+row['method']
 prediction=a[prefix+'__prediction'];target=a[row['regime']+'__target'];view=times.index(row['time'])+(0 if row['dt']==.025 else 6)
 c=row['coordinate']+(0 if row['family']=='linear_filter' else 2)
 delta=prediction[view,:,c]-target[view,:,c];mse=float(np.mean(delta**2));zero=float(np.mean(target[view,:,c]**2));bias=float(np.mean(delta)**2)
 for n,v in {'mse':mse,'zero_mse':zero,'nmse':mse/zero,'bias2':bias,'centered_mse':mse-bias}.items():errors[n]=max(errors[n],abs(v-row[n]))
for row in r['clock_rows']:
 key=str(row['seed'])+'__'+row['arm'];prefix=row['regime']+'__'+key+'__'+row['method'];prediction=a[prefix+'__prediction'];view=times.index(row['time']);c=row['coordinate']+(0 if row['family']=='linear_filter' else 2)
 value=float(np.mean(((prediction[view,:,c]-prediction[view+6,:,c])/h[key+'__output_scale'][c])**2))
 errors['mesh_nmse']=max(errors['mesh_nmse'],abs(value-row['mesh_nmse']))
for regime in ('normal','paired_extra_write'):
 assert np.all(a[regime+'__raw'][:,96:]==0.)
 for seed in (860201,860203):
  for arm in ('hcsn','tanh','ordinary_linear'):
   key=str(seed)+'__'+arm
   for method in ('baseline','learned'):
    prefix=regime+'__'+key+'__'+method;value=(a[prefix+'__features']/h[key+'__scale'])@h[key+'__'+method+'_weights']*h[key+'__output_scale']
    errors['head_prediction']=max(errors['head_prediction'],float(abs(value-a[prefix+'__prediction']).max()))
assert np.array_equal(a['normal__raw'][:,:32],a['paired_extra_write__raw'][:,:32]);assert max(errors.values())<1e-12
value={'raw_sha256':manifest['check_arrays.npz'],'head_seal_sha256':digest(trained/'HEAD_SEAL.json'),'mse_rows_recomputed':len(r['rows']),'mesh_rows_recomputed':len(r['clock_rows']),'maximum_absolute_errors':errors,'two_quiet_tail_steps_verified':True,'new_backend_encoders':0,'new_fits':0}
path=base/'feedback_confirmation_replay_v1.json';assert not path.exists();path.write_text(json.dumps(value,indent=2)+'\n');print(json.dumps(value),flush=True)

