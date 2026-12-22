"""Copy only reviewed own-input archive assets; no gzip/graph/value decoding."""
from pathlib import Path
import encodings.cp437,hashlib,json,os,resource,signal,sys,time,zipfile

ROOT=Path(__file__).resolve().parent
MANIFEST_SHA='2ffb9104427da7ca2bf4da59dece7db96244609458863a836b361c9db5515e30'
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def main():
 cpu=time.process_time();wall=time.monotonic();os.umask(0o077)
 resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});assert os.getpriority(os.PRIO_PROCESS,0)>=15;signal.alarm(25)
 raw=(ROOT/'SELECTED_INPUT_IDENTITIES.json').read_bytes();assert len(raw)==486663 and hashlib.sha256(raw).hexdigest()==MANIFEST_SHA
 m=json.loads(raw);refs=[r for c in m['cases'] for r in c['roles'].values()]+list(m['common'].values())+list(m['source_refs'].values())
 objects={r['sha256']:r for r in refs};assert len(objects)==len(refs)==1254
 archive=Path(m['archive']['path']);assert archive.is_file() and not archive.is_symlink()
 with archive.open('rb') as stream:
  h=hashlib.sha256();size=0
  while chunk:=stream.read(1024*1024):h.update(chunk);size+=len(chunk)
 assert (size,h.hexdigest())==(m['archive']['bytes'],m['archive']['sha256'])
 dest=ROOT/'allowed_inputs';dest.mkdir(mode=0o700,exist_ok=False);(dest/'objects').mkdir(mode=0o700)
 copied=[];total=0
 with zipfile.ZipFile(archive) as z:
  names=z.namelist();assert len(names)==len(set(names))
  for sha,r in sorted(objects.items()):
   assert r['archive_member']=='assets/'+sha and r['bytes']<=4*1024**2
   zi=z.getinfo(r['archive_member']);assert zi.file_size==r['bytes']
   b=z.read(zi);assert pin(b)=={k:r[k] for k in ('bytes','sha256')}
   total+=len(b);assert total<=64*1024**2
   p=dest/'objects'/sha
   with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
   copied.append(dict(object=sha,**pin(b)))
   assert time.process_time()-cpu<18 and time.monotonic()-wall<23
 assert total==32809778
 with (dest/'SELECTED_INPUT_IDENTITIES.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 result=dict(schema='hepta.head147.own-only-opaque-preparation.v1',complete=True,
  manifest=pin(raw),objects=1254,object_bytes=total,files=copied,
  allowed_root=str(dest),archive=m['archive'],graph_decode=0,numeric_payload_decode=0,
  Actor=0,DP=0,LP=0,independent_payload_reads=0,
  CPU_before_receipt=time.process_time()-cpu,wall_before_receipt=time.monotonic()-wall)
 b=jb(result);assert total+len(raw)+len(b)<=64*1024**2
 with (ROOT/'OPAQUE_PREPARATION.json').open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 print(json.dumps({k:result[k] for k in result if k not in ('files','archive')},sort_keys=True),flush=True)
 signal.alarm(0)
if __name__=='__main__':main()
