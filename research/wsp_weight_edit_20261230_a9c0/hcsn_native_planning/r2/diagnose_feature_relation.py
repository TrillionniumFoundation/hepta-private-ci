"""Verify the source-defined second-step velocity relation on frozen TRAIN design."""
import json,hashlib,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
p=json.loads((ROOT/'PROTOCOL.private.json').read_bytes());names=['train_design','normalizer_mean','normalizer_scale'];raw={}
for name in names:
 r=p['inputs'][name];raw[name]=Path(r['path']).read_bytes()
 if hashlib.sha256(raw[name]).hexdigest()!=r['sha256']:raise ValueError('frozen normalization differs')
x=np.frombuffer(raw['train_design'],dtype='<f8').reshape(1000,161)
mean=np.frombuffer(raw['normalizer_mean'],dtype='<f8');scale=np.frombuffer(raw['normalizer_scale'],dtype='<f8')
current=.75*scale[20]/scale[22];previous=-.75*scale[0]/scale[22];intercept=(.75*(mean[20]-mean[0])-mean[22])/scale[22]
residual=x[:,22]-(current*x[:,20]+previous*x[:,0]+intercept)
result={'schema':'hepta.wsp.equilibration-r2.feature-dependence.v1','purpose':'post-refusal structural diagnosis, no fit or transform selection',
 'source_features_SHA256':p['inputs']['pen']['sha256'],'source_identity':'mixed[t]=[u_t,.75*(u_t-u_previous),1.7*state_t]; 20 columns per time step',
 'relation':'raw_feature_22=.75*(raw_feature_20-raw_feature_0)',
 'standardized_relation_coefficients':{'X20':float(current),'X0':float(previous),'intercept':float(intercept)},
 'training_rows':1000,'max_abs_residual':float(np.max(np.abs(residual))),'residual_norm_F':float(np.linalg.norm(residual)),
 'new_fit_calls':0,'native_calls':0,'model_forwards':0,'test_reads':0}
with (ROOT/'FEATURE_DEPENDENCE.private.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in result.items() if k!='standardized_relation_coefficients'},sort_keys=True))
