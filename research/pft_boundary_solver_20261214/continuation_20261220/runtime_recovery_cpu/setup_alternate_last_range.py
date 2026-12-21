from pathlib import Path
import concurrent.futures,hashlib,json,time,urllib.request,sys
root=Path('/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1')
out=root/'continuation_v3_alternate_last_range';out.mkdir(exist_ok=False)
total=188943803;lo=165325832;hi=188943802;n=hi-lo+1;piece=(n+3)//4
url='https://download-r2.pytorch.org/whl/cpu/torch-2.10.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl'
started=time.monotonic();report={'schema':'pft.official-wheel-alternate-range.v1','complete':False,'scope':'Bounded setup download only; no import/model/scientific execution','url':url,'total':total,'start':lo,'end':hi,'parts':[]}
def fetch(i):
 a=lo+i*piece;b=min(hi,lo+(i+1)*piece-1);path=out/('%02d.part'%i);t=time.monotonic();h=hashlib.sha256();size=0
 with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=%d-%d'%(a,b)}),timeout=35) as r,path.open('xb') as f:
  if r.status!=206 or r.headers.get('Content-Range')!='bytes %d-%d/%d'%(a,b,total):raise ValueError('Range metadata mismatch')
  for block in iter(lambda:r.read(65536),b''):
   size+=len(block)
   if size>b-a+1 or time.monotonic()-started>420:raise ValueError('time/size cap')
   f.write(block);h.update(block)
 if size!=b-a+1:raise ValueError('truncated')
 return {'i':i,'start':a,'end':b,'bytes':size,'sha256':h.hexdigest(),'wall_seconds':time.monotonic()-t}
try:
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:report['parts']=list(pool.map(fetch,range(4)))
 path=out/'07.part';h=hashlib.sha256()
 with path.open('xb') as f:
  for i in range(4):
   with (out/('%02d.part'%i)).open('rb') as s:
    for block in iter(lambda:s.read(1048576),b''):f.write(block);h.update(block)
 report.update(complete=True,bytes=path.stat().st_size,sha256=h.hexdigest())
except BaseException as e:report['error']={'type':type(e).__name__,'message':str(e)}
report['wall_seconds']=time.monotonic()-started
(out/'RESULT.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
raise SystemExit(0 if report['complete'] else 1)
