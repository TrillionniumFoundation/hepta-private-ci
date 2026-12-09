"""Keep dependency preparation separate; never start protected solvers when the real package gate fails."""
import base64
import gzip
import hashlib
from pathlib import Path

p=Path(__file__).resolve().parent
code=(p/'cloud-confirmation.py').read_bytes()
check=(p/'qualify_environment.py').read_bytes()
data=base64.b64encode(gzip.compress(code,mtime=0)).decode()
pr=base64.b64encode(check).decode()
wrapper=f"""import base64,gzip,hashlib,json,os,subprocess,sys,tempfile,time,traceback
from pathlib import Path
def main():
 output=Path.cwd();start=time.monotonic();log=[];success=False
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp);probe=d/'qualify.py';probe.write_bytes(base64.b64decode({pr!r}))
  src=gzip.decompress(base64.b64decode({data!r}));assert hashlib.sha256(src).hexdigest()=={hashlib.sha256(code).hexdigest()!r}
  original=d/'confirmed-source.py';original.write_bytes(src)
  def run(tag,cmd,cwd,timeout,env=None):
   t=time.monotonic();r=subprocess.run(cmd,cwd=cwd,capture_output=True,timeout=timeout,env=env)
   log.append(dict(stage=tag,rc=r.returncode,wall_s=time.monotonic()-t,stdout_sha=hashlib.sha256(r.stdout).hexdigest(),stderr_sha=hashlib.sha256(r.stderr).hexdigest()))
   if tag.startswith('probe'):
    try:log[-1]['result']=json.loads(r.stdout)
    except (ValueError,UnicodeError):pass
   return r.returncode
  try:
   runner=sys.executable
   if run('probe-existing',[runner,str(probe)],d,30):
    v=d/'venv';assert run('venv',[runner,'-m','venv','--system-site-packages','--without-pip',str(v)],d,30)==0
    other=str(v/'bin/python');env=dict(os.environ,PIP_DISABLE_PIP_VERSION_CHECK='1',PIP_NO_CACHE_DIR='1',TMPDIR=str(d))
    cmd=[runner,'-m','pip','--python',other,'install','--index-url','https://pypi.org/simple','--retries','0','--timeout','30','ortools==9.15.6755']
    assert run('install-exact-package',cmd,d,180,env)==0
    assert run('probe-installed',[other,str(probe)],d,35)==0;runner=other
   assert run('scientific-wrapper',[runner,str(original)],output,230)==0;success=True
  except BaseException:log.append(dict(failure=traceback.format_exc()))
 summary=output/'tsp-confirmation-runtime.json';packet=output/'tsp-confirmation.json.gz'
 if not packet.is_file():packet.write_bytes(gzip.compress(json.dumps(dict(ok=False,pre_or_during_science_failure=True,stages=log)).encode(),mtime=0))
 core=json.loads(summary.read_bytes()) if summary.is_file() else None
 summary.write_text(json.dumps(dict(ok=success,qualification=log,core=core,packet_sha=hashlib.sha256(packet.read_bytes()).hexdigest(),wall_s=time.monotonic()-start),sort_keys=True))
 print('science_success',success,flush=True);return 0 if success else 1
if __name__=='__main__':sys.exit(main())
"""
out=p/'cloud-qualified-confirmation.py';out.write_text(wrapper)
print(len(wrapper),hashlib.sha256(out.read_bytes()).hexdigest())
