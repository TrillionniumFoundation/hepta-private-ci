from pathlib import Path
import hashlib,json,os,re,stat,subprocess,sys,traceback
ENTRY=Path('/home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3/cleanup_control032.py')
SESSION=ENTRY.parent/'control';OUT=ENTRY.parent/'operator-recover-pilot-r1'
LABEL='清理所选应用后台空间';TASK='d67be830b9f74c21b53f85d96575b074';ONCE='24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb';GEN='8cc246a6-84a0-45ae-880b-a9be2cad911c'
def need(v,s):
 if not v:raise RuntimeError(s)
def sha(data):return hashlib.sha256(data).hexdigest()
def raw(path):
 p=Path(path);a=p.lstat();need(p.is_absolute()and p.resolve()==p and stat.S_ISREG(a.st_mode)and a.st_nlink==1,'REGULAR_FILE')
 data=p.read_bytes();z=p.lstat();need(all(getattr(a,k)==getattr(z,k)for k in('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'STABLE_FILE');return data
def ref(path):
 b=raw(path);return {'path':str(path),'bytes':len(b),'sha256':sha(b)}
def read(r):
 b=raw(r['path']);need(len(b)==r['bytes']and sha(b)==r['sha256'],'REFERENCE_BYTES');return b
def put(name,value):
 p=OUT/name;b=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb')as h:h.write(b);h.flush();os.fsync(h.fileno())
 return ref(p)
def call(name,args):
 data=raw(ENTRY);need(len(data)==25935 and sha(data)=='7de4d583bd94d2bd70aa466d2eee1998e0e0eb32aa1992713ca4780f75f7d211','REVIEWED_ENTRY')
 argv=[sys.executable,'-B',str(ENTRY),*args];put(name+'.argv.json',argv)
 with (OUT/(name+'.stdout')).open('xb')as so,(OUT/(name+'.stderr')).open('xb')as se:
  proc=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=so,stderr=se);so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
 value=json.loads(raw(OUT/(name+'.stdout')));put(name+'.exit.json',{'returncode':proc.returncode,'summary':value})
 need(proc.returncode==0 and value.get('passed')is True,'ORIGINAL_CONTROLLER_REFUSED_'+name)
 result=json.loads(read(value['result']));need(result.get('passed')is True,'ORIGINAL_RESULT_REFUSED_'+name);return value['result'],result
def nodes(v):
 if isinstance(v,dict):
  yield v
  for a in v.values():yield from nodes(a)
 elif isinstance(v,list):
  for a in v:yield from nodes(a)
def observation(value,initial=False):
 e=value.get('app_observation',{}).get('explicit_readonly');need(type(e)is dict and e.get('task_id')==TASK and e.get('once_id')==ONCE,'SAME_ORIGINAL_TASK_AND_ONCE')
 if initial:need(e.get('cleanup_known')is False,'RECOVERY_STILL_PENDING')
 return e
def main():
 OUT.mkdir(mode=0o700)
 result={'schema':'hepta.calculator032.root-original-recovery-pilot.v1','passed':False,'cleanup_known':False,'stage':'before_fresh_capture','direct_adb_calls':0,'physical_inputs':0,'target_app_inputs':0,'automatic_retry':False,'recovery_control_invocation_count':0};put('INTENT.json',result)
 try:
  state=json.loads(raw(SESSION/'STATE.json'));need(state.get('display_id')==1060 and state.get('generation')==GEN and state.get('cleanup_original_task')==TASK and not state.get('readonly_controls'),'SAME_UNCONSUMED_CLEANUP_UI');put('CONTROL-STATE-REFERENCE.json',ref(SESSION/'STATE.json'))
  capref,captured=call('01-fresh-capture',['capture']);observation(captured,True)
  ir=captured['inspection'];inspection=json.loads(read(ir));need(inspection.get('display_id')==1060 and inspection.get('generation')==GEN and inspection.get('session_id')==state['session_id']and inspection.get('task',{}).get('task_id')==1346,'SAME_OWNED_INSPECTION')
  need(inspection.get('apk_sha256')=='7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905','SAME_ACTUAL032_APK');read(inspection['frame']);ob=json.loads(read(inspection['observation']));need(ob.get('display_id')==1060 and ob.get('generation')==GEN,'SAME_AX_DISPLAY')
  found=[n for n in nodes(ob)if n.get('text')==LABEL and n.get('package')=='org.trillionnium.hepta.local'and all(n.get(k)is True for k in('visible','enabled','clickable'))];need(len(found)==1,'UNIQUE_FRESH_ENABLED_RECOVERY_BUTTON');node=found[0]
  box=re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)',str(node.get('bounds')));need(box is not None,'BUTTON_BOUNDS');l,t,r,b=map(int,box.groups());need(0<=l<r<=720 and 0<=t<b<=1280,'BUTTON_INSIDE_OWNED_DISPLAY')
  put('OBSERVED-RECOVERY.json',{'capture_result':capref,'inspection':ir,'frame':inspection['frame'],'node':{k:v for k,v in node.items()if k!='children'},'task_id':TASK,'once_id':ONCE});result['stage']='original_recovery_once';result['recovery_control_invocation_count']=1
  rr,recovered=call('02-recover-original',['recover-original-once','--inspection',ir['path'],'--frame-sha256',inspection['frame']['sha256']]);result['recovery_result']=rr;result['stage']='original_recovery_observation'
  ar,after=call('03-after-recovery',['capture']);e=observation(after);result['after_recovery_result']=ar;result['cleanup_observation']=e;result['cleanup_known']=e.get('cleanup_known')is True
  if all(e.get(k)is True for k in('cleanup_known','original_recovery_verified','current_absence_verified','recovery_cleanup_verified')):
   result['stage']='release_cleanup_ui';release_ref,released=call('04-release',['release']);result['release_result']=release_ref;result['stage']='original_recovery_and_cleanup_ui_release_observed'
  else:result['stage']='awaiting_original_recovery_terminal'
  result['passed']=True
 except BaseException as e:result.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
 final=put('RESULT.json',result);print(json.dumps({'result':final,'passed':result['passed'],'cleanup_known':result['cleanup_known'],'stage':result['stage'],'recovery_control_invocation_count':result['recovery_control_invocation_count'],'error':result.get('error')},ensure_ascii=False),flush=True);return 0 if result['passed']else 1
if __name__=='__main__':sys.exit(main())
