import hashlib,importlib,json,os,platform,sys
from pathlib import Path
import numpy as np
import torch
import gymnasium,minigrid,threadpoolctl
print(json.dumps({'phase':'pre_assert_import_metadata','numpy':np.__version__,'torch':torch.__version__,'gymnasium':gymnasium.__version__,'minigrid':minigrid.__version__,'numpy_origin':np.__file__,'gymnasium_origin':gymnasium.__file__,'minigrid_origin':minigrid.__file__,'new_model_forward_calls':0,'new_optimizer_steps':0},sort_keys=True),flush=True)
threadpoolctl.threadpool_limits(4)
torch.set_num_threads(1);torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True);torch.backends.mkldnn.enabled=False
assert np.__version__=='2.4.6' and gymnasium.__version__=='1.4.0' and minigrid.__version__=='3.2.0'
assert torch.get_num_threads()==torch.get_num_interop_threads()==1
pools=threadpoolctl.threadpool_info()
assert all(p['num_threads']==4 for p in pools if p['user_api']=='blas')
def file_hash(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return {'bytes':Path(p).stat().st_size,'sha256':h.hexdigest()}
files={}
for label,path in [('python',sys.executable),('torch_C',torch._C.__file__),('libtorch_cpu',Path(torch.__file__).parent/'lib/libtorch_cpu.so'),('numpy_core',importlib.import_module('numpy._core._multiarray_umath').__file__)]:
 files[label]=file_hash(path)
files['numpy_module']=file_hash(np.__file__)
assert files['numpy_module']=={'bytes':26277,'sha256':'92a46f791e453926d3292af2582b89995a289475f0eaaea71a949823200b838a'}
assert files['numpy_core']=={'bytes':10452641,'sha256':'d527de761a83209d571d666d215696d9c9540acc5c4e96753b1dca59694516fa'}
for i,p in enumerate(pools):files['pool_'+str(i)+'_'+p['prefix']]=file_hash(p['filepath'])
cpu={}
for line in Path('/proc/cpuinfo').read_text().splitlines():
 if ':' in line:
  k,v=line.split(':',1)
  if k.strip() in ('model name','flags','vendor_id') and k.strip() not in cpu:cpu[k.strip()]=v.strip()
obj={'schema':'hepta.babyai.colab.runtime-identity.v1','python':sys.version,'python_major_minor':list(sys.version_info[:2]),'numpy':np.__version__,'torch':torch.__version__,'gymnasium':gymnasium.__version__,'minigrid':minigrid.__version__,'threadpoolctl':threadpoolctl.__version__,'torch_threads':1,'torch_interop_threads':1,'blas_threads':4,'mkldnn':False,'deterministic_algorithms':True,'platform_system':platform.system(),'machine':platform.machine(),'cpu':cpu,'torch_config':torch.__config__.show(),'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in pools],'native_files':files,'new_model_forward_calls':0,'new_optimizer_steps':0}
b=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
p=Path(sys.argv[1])
with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps({'runtime_identity_bytes':len(b),'runtime_identity_sha256':hashlib.sha256(b).hexdigest(),'new_model_forward_calls':0,'new_optimizer_steps':0}))
