"""Construct one portable science source from the previously frozen files and released salt."""
import base64,gzip,hashlib,json,sys
from pathlib import Path
D=Path(__file__).resolve().parent
TEMPLATE=r'''import base64,gzip,hashlib,json,os,platform,resource,shutil,subprocess,sys,tempfile,time,traceback
from pathlib import Path
PAYLOAD=__PAYLOAD__
SHA=__SHA__
def run():
 out=Path.cwd();start=time.monotonic()
 meta={'ok':False,'source_packet_sha':SHA,'python':sys.version,'commands':[]}
 with tempfile.TemporaryDirectory(prefix='metric-worker-',dir=out) as tmp:
  d=Path(tmp);(d/'tmp').mkdir();env=os.environ.copy();env['TMPDIR']=str(d/'tmp')
  try:
   src=base64.b64decode(PAYLOAD,validate=True);assert hashlib.sha256(src).hexdigest()==SHA
   for k,v in json.loads(gzip.decompress(src)).items():
    assert Path(k).name==k;(d/k).write_bytes(base64.b64decode(v,validate=True))
   print('source_verified',SHA,flush=True)
   for cmd in [['g++','-O2','-shared','-fPIC','-std=c++17','-Wall','-Wextra','-Werror','inner.cpp','-o','inner.so'],[sys.executable,'experiment.py']]:
    a=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=170)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    row=dict(cmd=cmd,returncode=p.returncode,wall_s=time.monotonic()-a,child_cpu_s=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
    meta['commands'].append(row);print(json.dumps(row),flush=True)
    if (d/'metric-science.json.gz').is_file():shutil.copyfile(d/'metric-science.json.gz',out/'metric-science.json.gz')
    if p.returncode:raise RuntimeError('command failed with '+str(p.returncode))
   b=(out/'metric-science.json.gz').read_bytes();assert len(b)<=524288 and json.loads(gzip.decompress(b))['ok']
   meta['ok']=True
  except BaseException:meta['failure']=traceback.format_exc();print(meta['failure'],flush=True)
  if not (out/'metric-science.json.gz').exists():(out/'metric-science.json.gz').write_bytes(gzip.compress(json.dumps(meta).encode(),mtime=0))
 b=(out/'metric-science.json.gz').read_bytes()
 meta.update(bytes=len(b),packet_sha=hashlib.sha256(b).hexdigest(),wall_s=time.monotonic()-start)
 (out/'metric-runtime.json').write_text(json.dumps(meta,sort_keys=True))
 print(json.dumps(dict(ok=meta['ok'],bytes=meta['bytes'],packet_sha=meta['packet_sha'],wall_s=meta['wall_s'])),flush=True)
 return 0 if meta['ok'] else 1
if __name__=='__main__':sys.exit(run())
'''
def main():
 frozen=json.loads((D/'PRE_EXECUTION.json').read_text());salt=(D/'salt.hex').read_text().strip()
 plan=json.loads((D/'PLAN.json').read_text());assert hashlib.sha256(bytes.fromhex(salt)).hexdigest()==plan['salt_commitment']
 names=['PLAN.json','experiment.py','inner.cpp','metric.py','native_edit.py','task.py','wide.py']
 result={}
 for n in names:
  b=(D/n).read_bytes();assert hashlib.sha256(b).hexdigest()==frozen['files'][n]['sha256'];result[n]=base64.b64encode(b).decode()
 result['salt.hex']=base64.b64encode((salt+'\n').encode()).decode()
 payload=gzip.compress(json.dumps(result,sort_keys=True,separators=(',',':')).encode(),mtime=0)
 code=TEMPLATE.replace('__PAYLOAD__',repr(base64.b64encode(payload).decode())).replace('__SHA__',repr(hashlib.sha256(payload).hexdigest()))
 with (D/'cloud-source.py').open('x') as f:f.write(code)
 print(hashlib.sha256(code.encode()).hexdigest(),len(code))
if __name__=='__main__':main()
