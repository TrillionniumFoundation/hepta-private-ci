from pathlib import Path
import datetime,hashlib,importlib,importlib.metadata as md,json,os,platform,sys
import numpy,scipy,torch,transformers,threadpoolctl
root=Path('/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1')
plan=json.loads((root/'SETUP_PLAN.json').read_text())
torch.set_num_threads(2);torch.set_num_interop_threads(1)
versions={k:md.version(k) for k in plan['required_versions']}
assert versions==plan['required_versions']
assert torch.version.cuda is None and not torch.cuda.is_initialized()
model={}
for name,expected in plan['model_files'].items():
 p=root/'model/pythia-14m'/name;actual=hashlib.sha256(p.read_bytes()).hexdigest()
 assert actual==expected
 model[name]={'bytes':p.stat().st_size,'sha256':actual}
lbfgs=Path(importlib.import_module('torch.optim.lbfgs').__file__)
lh=hashlib.sha256(lbfgs.read_bytes()).hexdigest()
assert lh=='dcc45934c2407d4b186db383ba8d329961fb8237c30cb1ec56ffff6d96c24651'
cpu={}
for line in Path('/proc/cpuinfo').read_text().splitlines():
 if ':' not in line:continue
 k,v=line.split(':',1)
 if k.strip() in ['vendor_id','model name','cpu family','model','stepping','flags'] and k.strip() not in cpu:cpu[k.strip()]=v.strip()
report={'schema':'pft.recovered-cpu-readiness.v1','complete':True,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'python':sys.version,'versions':versions,'torch_cuda':torch.version.cuda,'cuda_initialized':torch.cuda.is_initialized(),'torch_threads':torch.get_num_threads(),'interop_threads':torch.get_num_interop_threads(),'torch_lbfgs_source_sha256':lh,'model_files':model,'platform':{'system':platform.system(),'release':platform.release(),'machine':platform.machine()},'cpu':cpu,'threadpool_info':threadpoolctl.threadpool_info(),'torch_build':torch.__config__.show(),'original_python':'3.12.16 Clang 23.1.3','python_patch_compiler_difference_disclosed':True,'no_claim_of_cross_host_bit_identical_forward':True,'model_loads':0,'model_forwards':0,'scientific_runs':0}
(root/'READINESS.json').open('x').write(json.dumps(report,indent=2)+'\n')
print(json.dumps({'complete':True,'python':sys.version,'versions':versions,'model_files':len(model),'torch_lbfgs_source_sha256':lh,'model_loads':0}))
