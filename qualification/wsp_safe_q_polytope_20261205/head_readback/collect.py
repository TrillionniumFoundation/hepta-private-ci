"""Snapshot completed head ablations; serialize exact patches, no forward."""
from datetime import datetime,timezone
from pathlib import Path
from fractions import Fraction as Q
import gzip,hashlib,json,os,resource,shutil,struct,time
HERE=Path(__file__).resolve().parent
V1=Path('/home/qian-qi/.local/state/wsp-safe-q-head-ablation-20261204-v1')
V2=Path('/home/qian-qi/.local/state/wsp-safe-q-head-ablation-20261204-v2')
ORIGINAL=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json')
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def meta(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def snapshot(p,keep=False):
 with p.open('rb')as f:
  a=os.fstat(f.fileno());assert not p.is_symlink();h=hashlib.sha256();parts=[]
  for b in iter(lambda:f.read(1024**2),b''):
   h.update(b)
   if keep:parts.append(b)
  assert meta(a)==meta(os.fstat(f.fileno()))==meta(p.stat())
 return{'path':str(p),'bytes':a.st_size,'sha256':h.hexdigest(),'metadata':list(meta(a))},b''.join(parts)
def save(p,b):
 with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 return{'path':str(p),'bytes':len(b),'sha256':sha(b)}
def words(x):
 n=x['network'];v=[x for row in n['w1']for x in row]+n['b1']+[x for row in n['w2']for x in row]+n['b2'];assert len(v)==4324
 return[struct.pack('<d',x)for x in v]
def main():
 start=time.monotonic();os.umask(0o077);resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2);resource.setrlimit(resource.RLIMIT_CPU,(45,47))
 plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
 for e in plan['inputs']+plan['sources']:
  p,_=snapshot(Path(e['path']));assert p['bytes']==e['bytes']and p['sha256']==e['sha256']
 out=HERE/'output';out.mkdir(mode=0o700,exist_ok=False);free_before=shutil.disk_usage(HERE).free
 _,raw=snapshot(V2/'output/RESULT.json',True);assert sha(raw)=='0852babf898640066947e3edbbbf2af3be46a54ffec2371044bad288fd25b24d'
 r=json.loads(raw);assert r['status']=='COMPLETE_ALL_SIX_FIXED_ABLATIONS_2_REUSED_190_NEW'and r['native_calls']==190 and r['reused_native_calls']==2 and r['evaluations_reconstructed']==192
 assert r['inputs_unchanged'] and r['evidence_cap_satisfied']
 compressed=save(out/'COMPLETE_RESULT.json.gz',gzip.compress(raw,mtime=0))
 summary={k:v for k,v in r.items()if k!='methods'};summary['methods']={m:v['summary']for m,v in r['methods'].items()};summary['original_result']={'path':str(V2/'output/RESULT.json'),'bytes':len(raw),'sha256':sha(raw)}
 summary_pin=save(out/'SUMMARY.json',enc(summary))
 _,pr=snapshot(V1/'PLAN.json',True);primary=json.loads(pr)
 original_pin,original=snapshot(ORIGINAL,True);assert original_pin['sha256']=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
 a=words(json.loads(original));patches={};allow=set(range(4128,4272))|{4320,4321,4322}
 for name,e,mask in zip(primary['methods'],primary['candidate_pins'],primary['head_masks'],strict=True):
  p,b=snapshot(Path(e['path']),True);assert all(p[k]==e[k]for k in('bytes','sha256'));x=json.loads(b);w=words(x)
  indices=[i for i in range(4324)if a[i]!=w[i]];assert indices==mask['changed_indices'] and set(indices)<=allow
  changes=[{'index':i,'expected_hex':a[i].hex(),'replacement_hex':w[i].hex()}for i in indices]
  rebuilt=json.loads(original)
  for c in changes:
   i=c['index'];value=struct.unpack('<d',bytes.fromhex(c['replacement_hex']))[0]
   if i<4272:rebuilt['network']['w2'][(i-4128)//48][(i-4128)%48]=value
   else:rebuilt['network']['b2'][i-4320]=value
  assert enc(rebuilt)==b
  delta=[Q(struct.unpack('<d',w[i])[0])-Q(struct.unpack('<d',a[i])[0])for i in indices]
  assert sum(abs(v)for v in delta)==Q(mask['delta_l1_exact']) and max(abs(v)for v in delta)==Q(mask['delta_linf_exact'])
  patches[name]={'schema':'hepta.safe-q.head-ablation-exact-patch.v1','original':{k:original_pin[k]for k in('bytes','sha256')},'candidate':e,
   'changed_words':len(changes),'protected_words':4177,'allowed_indices':sorted(allow),'changes':changes,
   'delta_l1_exact':mask['delta_l1_exact'],'delta_linf_exact':mask['delta_linf_exact'],'delta_l2_squared_exact':mask['delta_l2_squared_exact']}
 patch_pin=save(out/'EXACT_PATCHES.json',enc(patches));records=[];total=0
 for name,root in[('primary_failed',V1),('successor_completed',V2)]:
  entries=sorted(root.rglob('*'));assert all(not p.is_symlink()for p in entries)
  for p in(x for x in entries if x.is_file()):
   info,_=snapshot(p);total+=info['bytes'];assert len(records)<2500 and total<=2*1024**3
   records.append({'root':name,'relative_path':str(p.relative_to(root)),**info})
 for row in records:assert meta(Path(row['path']).stat())==tuple(row['metadata'])
 manifest_raw=enc({'roots':{'primary_failed':str(V1),'successor_completed':str(V2)},'files':records,'file_count':len(records),'total_bytes':total})
 manifest=save(out/'RAW_EVIDENCE_MANIFEST.json',manifest_raw);manifest_gz=save(out/'RAW_EVIDENCE_MANIFEST.json.gz',gzip.compress(manifest_raw,mtime=0))
 for e in plan['inputs']+plan['sources']:
  p,_=snapshot(Path(e['path']));assert p['bytes']==e['bytes']and p['sha256']==e['sha256']
 result={'schema':'hepta.safe-q.head-ablation-readback.v1','status':'PASS','plan_sha256':sha(plan_raw),'compressed_result':compressed,'summary':summary_pin,'patches':patch_pin,
  'raw_manifest':manifest,'compressed_manifest':manifest_gz,'files':len(records),'total_bytes':total,'model_calls':0,'optimizer_calls':0,'new_draws':0,'inputs_unchanged':True,
  'all_six_candidates_reconstructed_byte_exact':True,'wall_seconds':time.monotonic()-start,'free_before_bytes':free_before,'free_after_bytes':shutil.disk_usage(HERE).free,'finished_utc':datetime.now(timezone.utc).isoformat()}
 print(json.dumps({'status':'PASS','result':save(out/'RESULT.json',enc(result)),'free_after_bytes':result['free_after_bytes']}),flush=True)
if __name__=='__main__':main()
