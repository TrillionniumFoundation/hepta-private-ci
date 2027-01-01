"""Archive existing immutable evidence only: zero model, fitting or DP calls."""
from pathlib import Path
import hashlib,json,os,resource,time,zipfile
ROOT=Path('/home/qian-qi/wsp0b80-ownc-head196-continuation-v3')
DEST=Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221')
OLD=Path('/home/qian-qi/wsp0b80-ownc-head196-v2-failed-recovery-20261221/Hepta_OwnC_Head196_v2_Failed_Event_Raw_20261221_0b80.private.zip')
POST=Path('/home/qian-qi/wsp0b80-ownc-head196-v3-postprocess-20261221')
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def rd(p,ident=None):
 assert p.is_file() and not p.is_symlink(),str(p)
 b=p.read_bytes()
 if ident:assert pin(b)==ident,(str(p),pin(b),ident)
 return b
def load(p):return json.loads(rd(p))
def main():
 start=time.monotonic();cpu=time.process_time()
 resource.setrlimit(resource.RLIMIT_CPU,(120,130));resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2));resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024**2,512*1024**2))
 assert not DEST.exists();DEST.mkdir(mode=0o700)
 raw=rd(ROOT/'PROTOCOL.json');assert hashlib.sha256(raw).hexdigest()=='3c58812c8282cc15b8cfcf852a8e1f3117e1ea9c273a0002c25ca89deed5105a'
 protocol=json.loads(raw);inputs=load(ROOT/'INPUT_MANIFEST.json')
 assert load(ROOT/'evaluation/RESULT.json')['completed'] and load(ROOT/'applied/RESULT.json')['completed']
 assert pin(rd(ROOT/'evaluation/RESULT.json'))=={'bytes':3901815,'sha256':'d84b30de76b31281cf5e3bec713f77d425230b6468c77f67eb0d4172d95ad037'}
 identities=protocol['source_files']|protocol['metadata_files']|inputs['inputs']
 counts={}
 for phase in ('fit','applied','evaluation'):
  m=load(ROOT/phase/'OUTPUT_MANIFEST.json');counts[phase+'_manifest_files']=len(m)
  for x in m:identities[phase+'/'+x['name']]={k:x[k] for k in ('bytes','sha256')}
  identities[phase+'/OUTPUT_MANIFEST.json']=pin(rd(ROOT/phase/'OUTPUT_MANIFEST.json'))
 selected=set(identities)
 selected.update(['PROTOCOL.json','FREEZE_RECEIPT.json','PREPARED_LAUNCH.json','REVIEW_MANIFEST.json','REVIEW_ARCHIVE_RECEIPT.json','EXECUTE_ONCE.lock'])
 selected.update(str(p.relative_to(ROOT)) for p in (ROOT/'execution').rglob('*') if p.is_file())
 oldraw=rd(OLD);assert pin(oldraw)=={'bytes':103839079,'sha256':'7cb2ac98a255c1c3dc5cd512e7041d4d7f9e8ae30f3f53b6ce4c4db45419262e'}
 del oldraw
 path=DEST/'Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip'
 assets={};logical={};sources={};logical_bytes=0
 with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  def add(namespace,name,b,origin):
   nonlocal logical_bytes
   assert not name.startswith('/') and '..' not in Path(name).parts
   key=namespace+'/'+name;assert key not in logical
   ident=pin(b);h=ident['sha256'];logical[key]=ident;sources[key]=origin;logical_bytes+=len(b)
   if h not in assets:
    i=zipfile.ZipInfo('assets/'+h,date_time=(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100600<<16;z.writestr(i,b);assets[h]=ident['bytes']
  for name in sorted(selected):add('v3',name,rd(ROOT/name,identities.get(name)),str(ROOT/name))
  print(json.dumps({'archived':'v3','logical_files':len(logical),'unique_assets':len(assets)}),flush=True)
  declaration=load(ROOT/'EVALUATION_DECLARED_INPUTS.json')
  for i,(name,ident) in enumerate(sorted(declaration['declared_inputs'].items())):
   add('evaluation_inputs',str(i).zfill(5),rd(Path(name),ident),name)
  print(json.dumps({'archived':'deferred inputs','logical_files':len(logical),'unique_assets':len(assets)}),flush=True)
  with zipfile.ZipFile(OLD) as old:
   assert old.testzip() is None
   om=json.loads(old.read('ARCHIVE_MANIFEST.json'));assert set(old.namelist())==set(om['files'])|{'ARCHIVE_MANIFEST.json'}
   for name in old.namelist():
    b=old.read(name)
    if name!='ARCHIVE_MANIFEST.json':assert pin(b)==om['files'][name]
    add('v2_failed_archive',name,b,str(OLD)+'!/'+name)
  print(json.dumps({'archived':'v2 failed event','logical_files':len(logical),'unique_assets':len(assets)}),flush=True)
  for name in ('check_actions.py','SAVED_ACTION_COMPARISON.json'):add('postprocess',name,rd(POST/name),str(POST/name))
  for job in ('1a29ade6cef-d253-66e7','1a29ae46713-d253-675d'):
   jr=Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs')/job
   for name in ('exit.json','exit.witness.json','started.json','child.json','launch.json','stdout.log','stderr.log','request.json','owner-intent.json'):
    add('H_jobs/'+job,name,rd(jr/name),str(jr/name))
  add('packaging','archive_complete.py',rd(Path(__file__)),str(Path(__file__)))
  index={'schema':'hepta.immutable-logical-file-cas-archive.v1','logical_files':logical,'source_paths':sources,'assets':assets,'logical_bytes':logical_bytes,'new_model_calls':0,'new_fit_steps':0,'new_DP':0,'old_failed_event_preserved':True,'original_v2_zip_pin':pin(rd(OLD)),'counts':counts}
  ir=jb(index);z.writestr('ARCHIVE_INDEX.json',ir)
 with path.open('rb') as f:os.fsync(f.fileno())
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  for h,size in assets.items():assert pin(z.read('assets/'+h))=={'bytes':size,'sha256':h}
  assert z.read('ARCHIVE_INDEX.json')==ir
 result={'archive':str(path),**pin(rd(path)),'logical_files':len(logical),'unique_assets':len(assets),'logical_bytes':logical_bytes,'unique_asset_bytes':sum(assets.values()),'index':pin(ir),'all_assets_readback_verified':True,'new_model_calls':0,'new_fit_steps':0,'new_DP':0,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,'max_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'counts':counts}
 for name,b in [('ARCHIVE_INDEX.json',ir),('ARCHIVE_RECEIPT.json',jb(result))]:
  with (DEST/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 print(json.dumps(result),flush=True)
if __name__=='__main__':main()
