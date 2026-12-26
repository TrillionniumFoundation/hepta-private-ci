"""One isolated, create-only CPU pipeline; no live model mutation."""
import base64,gzip,hashlib,json,os,subprocess,sys,time,zlib
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',CUDA_VISIBLE_DEVICES='',HIP_VISIBLE_DEVICES='',ROCR_VISIBLE_DEVICES='');os.umask(0o077)
def main(bundle):
 started=time.monotonic();cfg=bundle['config'];out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False)
 available=int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:')))*1024
 assert available>=2*1024**3
 files={}
 for name,value in bundle['files'].items():
  b=value.encode();assert hashlib.sha256(b).hexdigest()==bundle['hashes'][name];(out/name).write_bytes(b);files[name]={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
 for phase,python,script in [('capture',cfg['torch_python'],'profile_capture.py'),('solve',cfg['scipy_python'],'solve.py'),('verify',cfg['torch_python'],'profile_capture.py')]:
  c={**cfg,'phase':phase};start=time.monotonic()
  cp=subprocess.run([python,'-B',str(out/script),json.dumps(c,separators=(',',':'))],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,check=False)
  (out/(phase+'.stdout')).write_text(cp.stdout);(out/(phase+'.stderr')).write_text(cp.stderr)
  print(json.dumps({'phase':phase,'returncode':cp.returncode,'seconds':time.monotonic()-start,'stdout_tail':cp.stdout[-4000:],'stderr_tail':cp.stderr[-1000:]}),flush=True)
  assert cp.returncode==0,phase
 public={'schema':'hepta.wsp.budget-diagnostic-complete.v1','files':files,'lock_sha256':bundle['hashes']['LOCK.json'],'capture':json.loads((out/'profile_capture.json').read_bytes()),'experiment':json.loads((out/'result.json').read_bytes()),'pinned_verification':json.loads((out/'profile_verification.json').read_bytes()),'seconds':time.monotonic()-started,'complete':True}
 raw=(json.dumps(public,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();(out/'public_result.json').write_bytes(raw);zipped=gzip.compress(raw,compresslevel=9,mtime=0);(out/'public_result.json.gz').write_bytes(zipped)
 print(json.dumps({'phase':'complete','seconds':public['seconds'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'gzip_bytes':len(zipped),'gzip_sha256':hashlib.sha256(zipped).hexdigest(),'complete':True}),flush=True)
if __name__=='__main__':main(json.loads(zlib.decompress(base64.b64decode(sys.argv[1]))))
