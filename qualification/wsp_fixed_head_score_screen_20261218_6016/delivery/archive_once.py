import hashlib,json,os,resource,signal,stat,time,zipfile
from pathlib import Path
started=time.monotonic();cpu=time.process_time()
os.sched_setaffinity(0,{0});resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
signal.alarm(30)
roots={v:Path('/tmp/wsp601614-fixed-head-score-screen-20261218-'+v) for v in ('v1','v2')}
one=json.loads((roots['v1']/'output/RESULT.json').read_bytes())
two=json.loads((roots['v2']/'output/RESULT.json').read_bytes())
assert one['status']=='FAILED_PRESERVED' and one['counts']['states']==0
assert hashlib.sha256((roots['v1']/'output/RESULT.json').read_bytes()).hexdigest()=='16ec29e8bd04ca4b431488b434e4fd1cc3dd086084165c77ba122d859687307f'
assert two['status']=='COMPLETE_SAVED_ONLY_SCREEN' and two['counts']['states']==71433 and two['counts']['worlds']==161
assert two['protocol_sha256']=='d2cd8537bbe49fed3385dbf00905fa7bdc3782840f54d64d923c083117acd5fe'
path=Path('/tmp/wsp601614-fixed-head-score-screen-v1-v2-evidence-20261218.private.zip')
records=[];total=0
with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for version,root in roots.items():
  for p in sorted(root.rglob('*')):
   if p.is_file():
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=4<<20
    raw=p.read_bytes();total+=len(raw);assert total<=8<<20
    name=version+'/'+str(p.relative_to(root))
    z.writestr(name,raw);records.append({'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
 z.writestr('BOTH_VERSIONS_MANIFEST.json',json.dumps({'files':records,'content_bytes':total,'new_scientific_computation':0},sort_keys=True,indent=2)+'\n')
bounds=json.loads((roots['v2']/'output/BOUND_CONSTANTS.json').read_bytes())
summary={'v1_result_sha256':hashlib.sha256((roots['v1']/'output/RESULT.json').read_bytes()).hexdigest(),'v2_result_sha256':hashlib.sha256((roots['v2']/'output/RESULT.json').read_bytes()).hexdigest(),
 'arms':{k:{a:b for a,b in v.items() if a not in ('worlds','saved_action_changes_detail')} for k,v in two['arms'].items()},
 'error_bound_display':{k:[x['display_float'] for x in v['E_by_action']] for k,v in bounds['arms'].items()},
 'archive':{'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'content_files':len(records),'content_bytes':total},
 'archive_CPU_seconds':time.process_time()-cpu,'archive_wall_seconds':time.monotonic()-started,'new_Actor_DP_optimizer_native_or_screen':0}
print(json.dumps(summary,sort_keys=True),flush=True)

