import hashlib,json,time
from pathlib import Path
import numpy as np
base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
diag=base/'state_learning_v1/diagnostic';trained=base/'state_learning_training_v1/training';check=base/'state_learning_training_v1/check'
started=time.perf_counter()
initial=np.load(diag/'initial_arrays.npz');training=np.load(trained/'training_arrays.npz');fresh=np.load(check/'check_arrays.npz')
rows=[]
for seed in (860201,860203):
 for arm in ('hcsn','tanh','ordinary_linear'):
  key=f'{seed}__{arm}';w=initial[key+'__weights'];f=initial[key+'__features']
  prediction=(((f-initial[key+'__center'])/initial[key+'__scale'])@w[:-1]+w[-1])*initial[key+'__output_scale']
  splits=[('train',(.8,1.4,2.),prediction,initial['target']),('validation',(.8,1.4,2.),training[key+'__accepted_0__validation_prediction'],training['validation_target'])]
  splits += [(regime,(.9,1.6,2.4),fresh[f'{regime}__{key}__baseline__prediction'],fresh[regime+'__target']) for regime in ('normal','dense')]
  for split,times,p,y in splits:
   error=p-y
   for view in range(6):
    mse=np.mean(error[view]**2,axis=0);bias2=np.mean(error[view],axis=0)**2;zero=np.mean(y[view]**2,axis=0)
    for coord in range(4):rows.append({'seed':seed,'arm':arm,'split':split,'time':times[view%3],'dt':.025 if view<3 else .0125,'coordinate':coord,'mse':float(mse[coord]),'bias2':float(bias2[coord]),'zero_mse':float(zero[coord])})
summary=[]
for arm in ('hcsn','tanh','ordinary_linear'):
 for split,times in (('train',(.8,1.4,2.)),('validation',(.8,1.4,2.)),('normal',(.9,1.6,2.4)),('dense',(.9,1.6,2.4))):
  for at in times:
   r=[v for v in rows if v['arm']==arm and v['split']==split and v['time']==at]
   summary.append({'arm':arm,'split':split,'time':at,'mean_nmse':float(np.mean([v['mse']/v['zero_mse'] for v in r])),'mean_bias_nmse':float(np.mean([v['bias2']/v['zero_mse'] for v in r])),'bias_fraction':float(sum(v['bias2'] for v in r)/sum(v['mse'] for v in r))})
result={'scope':'post-observation diagnostic of existing frozen-theta data only; no new fit or encoder','rows':rows,'summary':summary,'seconds':time.perf_counter()-started,'new_check_population_generated':False,'inputs':[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in (diag/'initial_arrays.npz',trained/'training_arrays.npz',check/'check_arrays.npz')]}
out=base/'EXPOSED_SHIFT_DIAGNOSTIC.json';assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'summary':summary,'seconds':result['seconds'],'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}))
