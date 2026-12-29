"""Native four-way decomposition. Standard library, HIA compiler and g++ only."""
import json,hashlib,sys,subprocess,struct,time,tempfile,math,resource,os,io
from pathlib import Path
from zipfile import ZipFile

D=Path('research/hcsn_byte_role_20261229')
NEW='bdd41f79ca8451c4e2f6ffa3f385ef17b1ec234a22dd9fb3fab6df974ed62f6d'
DEV='3e4911e3c6b8ccc30bff58cc4311ee498f50f0499a30826940b81e66eae43152'
LOCK='eb6498e7d823c4848d66fb5d3520b5c4013581eeb60cd54cfaf50daad91e6cd6'
CPP='6293298bf0801aa61215fa8d999ff37f739ac325b8087063ff223b2a001a3b32'
EXPECTED={"role":{"artifact_sha256":"874dbb6011b37576d5aa7e85beb684779c3679c4d90580924a333701e1b613c2","target":"x86_64-unknown-linux-gnu","profile":"hepta.hia.program.direct-linux-x86_64.v1","artifact_bytes":13792,"machine_text_bytes":1611,"implementation_sha256":"d9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437","assembly":"06cd67a965ae4c5688f4c6106f1754034fb202d00b2b316b02b68f53e1b854bd"},"pulse":{"artifact_bytes":13864,"artifact_sha256":"68e2f3c1b52404938f9671dd2af4bd275df0fcd3157803627f1043cedcd8861b","assembly":"01a74f659d8a24a081998f1b7d9fb9b60740bc6b587615eb0c0191c22ef6e568","core_sha256":"ae1cbce2306f8053709a6c994f876db317e80cb6f125f0ee1c935d8588ee08fb","implementation_sha256":"d9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437","machine_text_bytes":2152,"profile":"hepta.hia.program.direct-linux-x86_64.v1","target":"x86_64-unknown-linux-gnu"},"mass":{"artifact_bytes":17888,"artifact_sha256":"d36aac95167e981133329fcda45ed5008533509bd8a1478273e17e6e0865f7ab","core_sha256":"d9e32c9eb17d77967248e2731f6f0d195c58705d933627b2415a35a096798496","implementation_sha256":"d9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437","machine_text_bytes":6730,"profile":"hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1","target":"x86_64-unknown-linux-gnu","assembly":"9744d04775984d4c76bc3aac3fbea93b0e629a1010d87912ef98d283341fb2e6"}}
ARMS=["uniform","wb","wb_mask","original_mean","original_pair","quarter","half","maturity","twice","prior_mean","prior_pair","instant","fast","mean","inhibit","role","extra_fast","native","mass","old_root_new_signal","q52_old_old","q52_new_old","q52_old_new"]
M=21504
LAGS=(0,32,128,256)

def need(x,why):
 if not x:raise ValueError(why)


def sha(b):
 return hashlib.sha256(b).hexdigest()


def save(path,obj):
 b=(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
 with path.open('xb') as f:
  f.write(b)
  f.flush()
  os.fsync(f.fileno())
 need(path.read_bytes()==b,'saved receipt')
 return sha(b)


def prior(root,data):
 for src,seal in [(root/D/'SHA256SUMS',DEV),(root/D/'new/SHA256SUMS',NEW)]:
  buf=src.read_bytes()
  need(sha(buf)==seal,'protocol seal')
  for line in buf.decode().splitlines():
   h,p=line.split('  ')
   need(not p.startswith('/') and '..' not in p and sha((root/p).read_bytes())==h,'prior file '+p)
 raw=(root/D/'LOCK.json').read_bytes()
 need(sha(raw)==LOCK,'selection')
 lock=json.loads(raw)
 need(len(data)==lock['bytes'] and sha(data)==lock['sha256'],'zip')
 need(len(lock['files'])==48,'files')
 return lock


def spans(z,meta):
 name=meta['path']
 need(z.namelist().count(name)==1,'member')
 b=z.read(name)
 need(len(b)==meta['bytes'] and sha(b)==meta['sha256'],'identity')
 at=[1024+(len(b)-1409)*(2*i+1)//32 for i in range(16)]
 need(at==meta['starts'] and all(y-x>=385 for x,y in zip(at,at[1:])),'windows')
 raw=b''.join(b[j:j+385] for j in at)
 need(len(raw)==16*385,'extent')
 return raw


def rate_blob():
 def rate(t):
  a=t*(1<<54)
  m=math.isqrt(a//1536)
  return m+int(4*a>=1536*(2*m+1)**2)
 return struct.pack('<384I',*[rate(t) for t in range(1,385)])


def compile_hia(base,out,expected):
 from hepta.hia_agent_assembly import assemble_program
 from hepta.hia_core_api import build_core
 builds={}
 files={'pulse':'byte_universal_20261229/pulse.hepta','role':'byte_role_20261229/role.hepta','mass':'byte_mass_20261229/mass.hepta'}
 for name,p in files.items():
  src=(base/'tools/hcsn'/p).read_bytes()
  need(sha(src)==expected[name]['assembly'],'source '+name)
  target=out/(name+'.so')
  need(not target.exists(),'destination '+name)
  opt={'foreign_buffer_exports':(('materialize',64),('read_mass',16448))} if name=='mass' else {}
  info=build_core(assemble_program(src),target,backend='native',kind='shared',**opt)
  need(info['ok'] and sha(target.read_bytes())==info['artifact_sha256'],'kernel '+name)
  builds[name]={k:info[k] for k in ('target','artifact_sha256','core_sha256','profile','artifact_bytes','machine_text_bytes','implementation_sha256')}
  builds[name]['assembly']=sha(src)
  for key,val in expected[name].items():
   if key!='implementation_sha256':need(builds[name][key]==val,'prior '+name+' '+key)
 return builds


def build_cpp(source,exe):
 need(sha(source.read_bytes())==CPP and not exe.exists(),'C++ source')
 flags=['-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror']
 subprocess.run(['g++',*flags,str(source),'-o',str(exe),'-ldl'],check=True)
 return dict(sha256=sha(exe.read_bytes()),source=CPP,flags=flags,
             gcc=subprocess.check_output(['g++','-dumpfullversion'],text=True).strip())


def evaluate(payload,record,weight_hash,wire_bytes):
 need(len(payload)==160+M*184,'packet length')
 header=struct.unpack_from('<20Q',payload)
 ref=record['stats']
 need(all(ref[k]==header[i] for i,k in enumerate(('spikes','outputs','emits','nonzero','aged'))),'counts')
 need(header[5]==int(ref['minPrior']) and header[12]>=7499 and header[6]>0 and header[7]<=1024*(1<<52),'support')
 need(header[8]==M*4*256 and header[9]==M and all(q==0 for q in header[15:]),'coverage')
 total=header[13]+(header[14]<<64)
 need(total==int(ref['weightedSum']),'integer checksum')
 rows=list(struct.iter_unpack('<23d',memoryview(payload)[160:]))
 need(all(math.isfinite(x) and x>=0 for row in rows for x in row),'loss')
 peaks=[max(abs(a[i]-a[j]) for a in rows) for i,j in [(18,15),(18,17),(20,4),(21,10),(22,19)]]
 drift=[0.]*19
 def average(values):
  return [math.fsum(col)/len(values) for col in zip(*values)]
 def compare(a,b):
  need(len(a)==23 and len(b)==19,'arms')
  for r in range(19):drift[r]=max(drift[r],abs(a[r]-b[r]))
 totals={'whole':average(rows[:6144])}
 compare(totals['whole'],record['scores']['whole'])
 kept=[]
 for lag in LAGS:
  tag=str(lag)
  windows=[]
  for block in range(16):
   trio=[]
   for q in range(3):
    i=6144+320*(3*block+q)+lag
    t=average(rows[i:i+64])
    compare(t,record['raw'][tag][block][q])
    trio.append(t)
   windows.append(trio)
  totals[tag]=[average([window[q] for window in windows]) for q in range(3)]
  for q in range(3):compare(totals[tag][q],record['scores'][tag][q])
  kept.extend(tuple(t[i] for i in (20,21,22,18)) for triple in windows for t in triple)
 need(max(drift)<3e-12,'prior drift '+repr(drift))
 source=record['f']
 return dict(language=source['language'],group=source['group'],header=list(header[:13]),
       integer_sum=str(total),means=totals,q52_windows=kept,peak_target=peaks,peak_mean=drift,
       weight_sha256=weight_hash,wire_bytes=wire_bytes,response_sha256=sha(payload))


def run(root,data,out,source,assembly_root=None):
 if assembly_root is None:assembly_root=root
 t0=time.monotonic()
 cpu0=time.process_time()
 c0=resource.getrusage(resource.RUSAGE_CHILDREN)
 lock=prior(root,data)
 out.mkdir(exist_ok=False)
 receipts=[]
 with tempfile.TemporaryDirectory(dir=out) as scratch,ZipFile(io.BytesIO(data)) as z:
  work=Path(scratch)
  kernels=compile_hia(assembly_root,work,EXPECTED)
  exe=work/'cell'
  build=build_cpp(source,exe)
  rates=work/'maturity.bin'
  coefficients=rate_blob()
  with rates.open('xb') as f:f.write(coefficients)
  need(rates.read_bytes()==coefficients,'direct table')
  t1=time.monotonic()
  for i,f in enumerate(lock['files']):
   record=json.loads((root/D/'new'/f'{i:02d}.json').read_bytes())
   need(record['f']==f and record['arms']==ARMS[:19] and record['overlap']==0,'source')
   wire=work/'weights.u64'
   inputs=rates.read_bytes()+spans(z,f)
   for k,info in kernels.items():
    need(sha((work/(k+'.so')).read_bytes())==info['artifact_sha256'],'kernel drift')
   need(sha(exe.read_bytes())==build['sha256'],'executable drift')
   with wire.open('xb') as stream:
    subprocess.run([exe,'write',work],input=inputs,stdout=stream,check=True,timeout=120)
    stream.flush()
    os.fsync(stream.fileno())
   size=wire.stat().st_size
   need(size==M*256,'weights')
   h=sha(wire.read_bytes())
   response=subprocess.run([exe,'read',work,wire],input=inputs,stdout=subprocess.PIPE,
                           check=True,timeout=180).stdout
   need(sha(wire.read_bytes())==h,'weights drift')
   wire.unlink()
   report=evaluate(response,record,h,size)
   name=f'{i:02d}.json'
   digest=save(out/name,report)
   receipts.append(dict(name=name,sha256=digest,language=f['language']))
   if i==0 or (i+1)%4==0:
    print(json.dumps(dict(done=i+1,elapsed=time.monotonic()-t0,delta=max(report['peak_mean']))),flush=True)
 c=resource.getrusage(resource.RUSAGE_CHILDREN)
 usage=dict(elapsed=time.monotonic()-t0,build_and_check=t1-t0,own_cpu=time.process_time()-cpu0,
            child_cpu=c.ru_utime+c.ru_stime-c0.ru_utime-c0.ru_stime,child_peak_kib=c.ru_maxrss,
            own_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 index=dict(prior=NEW,plan=DEV,lock=LOCK,archive=lock['sha256'],compiler=build,
  kernels=kernels,weights=dict(sha256=sha(coefficients),bytes=len(coefficients),entries=384),
  arms=ARMS,files=receipts,usage=usage)
 save(out/'INDEX.json',index)
 print(json.dumps(usage),flush=True)
 return index

if __name__=='__main__':
 root=Path(__file__).resolve().parents[3]
 run(root,Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).resolve(),Path(__file__).with_name('factor.cpp'))
