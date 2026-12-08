"""Create immutable full-state golden fixtures from the exact independent oracle."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import time
import numpy as np
from model_format import encode,decode

HERE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source-root',type=Path,default=HERE.parent/'pft_adapter/qualification_v6/source')
parser.add_argument('--output',type=Path,required=True,help='Create a new fixture directory; existing files are not overwritten.')
args=parser.parse_args()
SOURCE=args.source_root
ORACLE_SHA='57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199'
started=time.perf_counter()
raw=(SOURCE/'upstream/numpy_oracle.py').read_bytes();assert hashlib.sha256(raw).hexdigest()==ORACLE_SHA
spec=importlib.util.spec_from_file_location('_native_qvi_reference',SOURCE/'upstream/numpy_oracle.py');oracle=importlib.util.module_from_spec(spec);sys.modules[spec.name]=oracle;spec.loader.exec_module(oracle)
base=oracle.load_parameters(SOURCE/'qualification/TEACHER_FOR_VERIFICATION_ONLY.npz')
fixtures=args.output;fixtures.mkdir(exist_ok=False,parents=True)
(fixtures/'numpy_oracle.py').write_bytes(raw)
(fixtures/'teacher.hcsnq').write_bytes(encode(base))
assert all(np.array_equal(base[k],decode(encode(base))[k]) for k in base)
with np.load(SOURCE/'qualification/TARGETS.npz',allow_pickle=False) as d:train=d['inputs'][:2].copy()
with np.load(SOURCE/'qualification/HOLDOUT_16.npz',allow_pickle=False) as d:hold16=d['inputs'][:2].copy()
with np.load(SOURCE/'qualification/HOLDOUT_64.npz',allow_pickle=False) as d:hold64=d['inputs'][:2].copy()
edge={k:v.copy() for k,v in base.items()}
edge['initial_boundary']=np.array([-12.,12.]*4);edge['bias']=np.array([18.,-18.]*4)
edge['links']*=.1;edge['raw_gains'][:]=np.array([1.2,-1.2]);edge['input']*=.5
(fixtures/'edge.hcsnq').write_bytes(encode(edge))
rng=np.random.default_rng(20261208)
cases=[('training','teacher',base,train),('holdout16','teacher',base,hold16),('holdout64','teacher',base,hold64),('zero128','teacher',base,np.zeros((1,128,5))),('edge192','edge',edge,rng.normal(0,.3,(1,192,5)))]
fields=['boundary','observations','drive','target','boundary_velocity','active','age','escape','events']
records=[]
for name,model,p,x in cases:
 start=time.perf_counter();r=oracle.forward(p,x,'qvi',record_trace=True)
 data=b'HCSNQT01'+struct.pack('>2I',len(x),x.shape[1])
 for batch in range(len(x)):
  data+=np.asarray(x[batch],dtype='<f8').tobytes()
  for tick in range(x.shape[1]):
   for field in fields:data+=np.asarray(r['trace'][field][batch,tick],dtype='<f8').tobytes()
  for field in ['features','logits','event_count']:data+=np.asarray(r[field][batch],dtype='<f8').tobytes()
 path=fixtures/(name+'.golden');path.write_bytes(data)
 records.append({'name':name,'model':model+'.hcsnq','batch':len(x),'steps':x.shape[1],'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'maximum_mass_error':r['maximum_mass_error'],'minimum_probability':r['minimum_probability'],'total_expected_events':float(r['event_count'].sum()),'oracle_seconds':time.perf_counter()-start})
manifest={'schema':'hcsn.qvi.native-parity.v1','oracle_sha256':ORACLE_SHA,'source_main':'494689d10dde0883f9140b9ed6c42f1c97833fac','source_relation':'new QVI research oracle; this is not the older main PEN neuron','model_format':'HCSNQ001','model_bytes':1526,'trace_fields':fields,'trace_scalars_per_step':448,'parameters':166,'cases':records,'scope':'independent actual full-state numerical oracle; no task training or production activation','total_oracle_seconds':time.perf_counter()-started}
(fixtures/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'cases':len(cases),'steps_over_samples':sum(len(x)*x.shape[1] for _,_,_,x in cases),'fixture_bytes':sum(p.stat().st_size for p in fixtures.iterdir()),'seconds':time.perf_counter()-started}))
