from pathlib import Path
import hashlib,json,os,stat,subprocess,sys,traceback
ENTRY=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/readonly_controller032.py')
SESSION=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/sessions/readonly032-calculator-r1')
OUT=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/operator-recovery-pilot-r1')
LABEL='清理所选应用后台空间'
GEN='f46eca96-be6f-42d0-a630-6d6790db0698'
def need(v,s):
 if not v:raise RuntimeError(s)
def digest(b):return hashlib.sha256(b).hexdigest()
def read_ref(r):
 p=Path(r['path']);a=p.lstat()
 need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1,'REF_METADATA')
 b=p.read_bytes();z=p.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),'REF_CHANGED')
 need(len(b)==r['bytes'] and digest(b)==r['sha256'],'REF_HASH')
 return b
def put(name,obj):
 p=OUT/name;b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {'path':str(p),'bytes':len(b),'sha256':digest(b)}
def call(name,args):
 read_ref({'path':str(ENTRY),'bytes':48547,'sha256':'ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f'})
 argv=[sys.executable,'-B',str(ENTRY),*args,'--session',str(SESSION)]
 put(name+'.argv.json',argv)
 with (OUT/(name+'.stdout')).open('xb')as so,(OUT/(name+'.stderr')).open('xb')as se:
  proc=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=so,stderr=se,timeout=180)
  so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
 value=json.loads((OUT/(name+'.stdout')).read_bytes())
 need(proc.returncode==0 and value.get('passed')is True,'ORIGINAL_CONTROLLER_REFUSED_'+name)
 return value
def nodes(v):
 if isinstance(v,dict):
  yield v
  for a in v.values():yield from nodes(a)
 elif isinstance(v,list):
  for a in v:yield from nodes(a)
def inspect(result):
 ref=result['inspection'];i=json.loads(read_ref(ref))
 need(i['display_id']==1058 and i['generation']==GEN and i['session_id']=='2f136e1de0d444129dfd92f4e4f5bb3d','ORIGINAL_HELPER_IDENTITY')
 need(i['apk_sha256']=='7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905','ACTUAL032_FRAME')
 read_ref(i['frame']);obs=json.loads(read_ref(i['observation']))
 need(obs['display_id']==1058 and obs['generation']==GEN,'OBSERVATION_IDENTITY')
 return ref,i,list(nodes(obs))
def unique(ns,label,click=False):
 a=[n for n in ns if n.get('package')=='org.trillionnium.hepta.local' and n.get('visible')is True and n.get('enabled')is True and n.get('text')==label and (not click or n.get('clickable')is True)]
 need(len(a)==1,'UNIQUE_OBSERVED_NODE_'+label)
 return {k:v for k,v in a[0].items() if k!='children'}
def main():
 result={'schema':'hepta.readonly032.calculator-original-recovery-observed-ui.v1','passed':False,'automatic_retry':False,'direct_adb_calls':0,'target_app_inputs':0,'expected_task_id':'d67be830b9f74c21b53f85d96575b074','session':str(SESSION),'stage':'before_fresh_capture','cleanup_known':False}
 put('INTENT.json',result)
 try:
  captured=call('01-fresh-recovery-capture',['capture']);ref,i,ns=inspect(captured)
  readonly=captured.get('readonly') or {}
  need(readonly.get('task_id')=='d67be830b9f74c21b53f85d96575b074','SAME_ORIGINAL_READONLY_TASK')
  node=unique(ns,LABEL,True);b=list(map(int,node['bounds'].split()))
  need(len(b)==4 and 0<=b[0]<b[2]<=720 and 0<=b[1]<b[3]<=1280,'NODE_BOUNDS')
  target={'inspection':ref,'frame':i['frame'],'node':node,'x':(b[0]+b[2])//2,'y':(b[1]+b[3])//2}
  put('OBSERVED-RECOVERY.json',target);result['stage']='original_recovery_control_at_most_once'
  tapped=call('02-original-recovery',['tap','--inspection',ref['path'],'--frame-sha256',i['frame']['sha256'],'--text',LABEL,'--x',str(target['x']),'--y',str(target['y'])])
  result['recovery_result_state']=tapped.get('state')
  result['stage']='capture_original_recovery_outcome'
  after=call('03-after-recovery-capture',['capture']);ref2,i2,ns2=inspect(after)
  ro=after.get('readonly') or {}
  need(ro.get('task_id')=='d67be830b9f74c21b53f85d96575b074','SAME_ORIGINAL_OUTCOME')
  result.update(passed=True,stage='original_recovery_observed',readonly=ro,cleanup_known=ro.get('cleanup_known')is True,inspection=ref2,frame=i2['frame'],state=after.get('state'))
 except BaseException as e:
  result.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
 ref=put('RESULT.json',result);print(json.dumps({'result':ref,**result},ensure_ascii=False),flush=True)
 return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
