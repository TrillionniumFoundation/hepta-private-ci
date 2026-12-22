from pathlib import Path
from datetime import datetime, timezone
import ast,base64,gzip,hashlib,io,json,tarfile
HERE=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/.local/state/wsp-safe-q-gradient-patch-readback-20261204-v1'
ROOT=Path('/workspace/scratch/119312d02645/wsp_safe_gradient_comparison_20261204')
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,x):
 b=(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 with(HERE/name).open('xb')as f:f.write(b)
 return b
def main():
 training_raw=(ROOT/'training_evidence/RESULT.json').read_bytes();native_raw=(ROOT/'native_evidence/RESULT.json').read_bytes()
 assert sha(training_raw)=='3bc9b4be1273412e0aa722ddfbb9c1efa0b892c9d7eb762cd24c6b0e64f8274e'
 assert sha(native_raw)=='e5a9eb2c6a4ad670beec0b123e5cac7ae5d80f9f0cb4e9a31251b9b667111fff'
 inputs=[{'path':'/home/qian-qi/.local/state/wsp-safe-q-gradient-20261204-v1/output/RESULT.json','bytes':len(training_raw),'sha256':sha(training_raw)},
 {'path':'/home/qian-qi/.local/state/wsp-safe-q-gradient-native-20261204-v1/output/RESULT.json','bytes':len(native_raw),'sha256':sha(native_raw)},
 {'path':'/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json','bytes':384440,'sha256':'608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'}]
 training=json.loads(training_raw)
 inputs.extend(training['methods'][m]['serialized_exact_check']['candidate']for m in ('fista','adam'))
 files=['collect_gradient.py','PLAN.md','prepare_local.py'];sources=[]
 for name in files:
  b=(HERE/name).read_bytes()
  if name.endswith('.py'):ast.parse(b)
  sources.append({'path':REMOTE+'/'+name,'bytes':len(b),'sha256':sha(b)})
 p=write('PLAN.json',{'schema':'hepta.safe-q.gradient-readback-plan.v1','frozen_utc':datetime.now(timezone.utc).isoformat(),'inputs':inputs,'sources':sources,'model_calls':0,'optimizer_calls':0,'new_draws':0})
 files.append('PLAN.json');buf=io.BytesIO()
 with tarfile.open(fileobj=buf,mode='w')as arc:
  for name in files:
   b=(HERE/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(b);info.mode=0o600;info.mtime=0;arc.addfile(info,io.BytesIO(b))
 archive=gzip.compress(buf.getvalue(),mtime=0)
 with(HERE/'source.tar.gz').open('xb')as f:f.write(archive)
 spec={'remote':REMOTE,'files':files,'bytes':len(archive),'sha256':sha(archive),'plan_sha256':sha(p),'base64':base64.b64encode(archive).decode()}
 write('STAGE.json',spec);print(json.dumps({k:v for k,v in spec.items()if k!='base64'}))
if __name__=='__main__':main()
