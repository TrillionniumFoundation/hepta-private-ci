#!/usr/bin/env python3
"""Root-only bounded original-owner observation or one explicit cleanup request."""
from pathlib import Path
import argparse,fcntl,json,os,re,shlex,stat,sys
from operator_common import Phone,need,pin,checked,put,encoded,sha,PKG
from qualification_contract import ROOT,MAIN,decode
from recovery_protocol import owner_matches,state_matches,wait_matches,request_bytes,process_identity,mapped_self

class RecoveryPhone(Phone):
 def __init__(self,cfg,out,fd,result,latch_ref):
  super().__init__(cfg,out,fd,result);self.latch_ref=latch_ref;self.allowed=set()
 def admit_call(self,label,args):
  need(pin(ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json')==self.latch_ref,'original exact global latch changed')
  key=(label,tuple(args));need(key in self.allowed,'only one explicitly scoped recovery command');self.allowed.remove(key)
 def scoped(self,label,args,**kw):
  key=(label,tuple(args));need(key not in self.allowed,'no duplicate pending command');self.allowed.add(key)
  return self.call(label,args,**kw)
 def private(self,label,args,**kw):return self.scoped(label,['run-as',PKG]+args,**kw)
 def owned_file(self,label,output,name,required=True):
  need(re.fullmatch(r'(?:NATIVE-OWNER|RESULT|INSTRUMENTATION|CLEANUP-STATE-[0-9]{8}|JAVA-OWNER-WAIT-[0-9]{8}|JAVA-CLEANUP-REQUEST-[0-9]{8})\.json',name),'fixed owner evidence filename')
  path=output+'/'+name
  script='if [ -L '+shlex.quote(path)+' ]; then exit 41; elif [ ! -e '+shlex.quote(path)+' ]; then exit 40; fi; stat -c '+shlex.quote('%d|%i|%u|%a|%h|%f|%s|%Y')+' '+shlex.quote(path)
  before,rc=self.private(label+'-before',['sh','-c',script],allowed=(0,)if required else(0,40))
  if rc==40:return None,None
  fields=before.decode('ascii').strip().split('|');need(len(fields)==8,'complete original evidence metadata')
  dev,ino,uid,mode,nlink,kind,size,mtime=[int(x,16 if i==5 else 10)for i,x in enumerate(fields)]
  need(dev>0 and ino>0 and uid==10481 and mode==600 and nlink==1 and stat.S_ISREG(kind)and 0<size<=65536,'bounded original owned regular evidence')
  raw,_=self.private(label+'-read',['head','-c','65537',path]);need(len(raw)==size,'complete original owner evidence')
  after,_=self.private(label+'-after',['sh','-c',script]);need(before==after,'owner file identity changed')
  value=decode(raw);target=self.out/(label+'.json');put(target,raw);return value,pin(target)

def same_directories(phone,cfg,inv,out):
 name=Path(inv['args']['output_dir']).name
 paths=[cfg['dual_root'][k+'_candidate']+'/'+name for k in ('shell','app')]
 need(paths[1]==inv['args']['output_dir'],'exact original App output')
 raw,_=phone.private('owner-output-directories',['stat','-c','%n|%d|%i|%u|%a|%f']+paths)
 lines=raw.decode('ascii').splitlines();need(len(lines)==2,'complete original output aliases')
 rows=[]
 for path,line in zip(paths,lines):
  fields=line.split('|');need(len(fields)==6 and fields[0]==path,'original output directory order')
  values=[int(x,16 if i==4 else 10)for i,x in enumerate(fields[1:])]
  dev,ino,uid,mode,kind=values;need(dev>0 and ino>0 and uid==10481 and mode==700 and stat.S_ISDIR(kind),'original owned output directory')
  rows.append(values)
 need(rows[0]==rows[1],'same original App/shell output object');return paths[0]

def validate_original(cfg,input_ref,run_dir,latch_sha):
 need(cfg['schema']=='hepta.same-owner-qualification-operator032-wireless.v1' and cfg['root']==str(ROOT) and
  cfg['adb']=='/usr/bin/adb' and cfg['serial']=='ZY22LS7WZT' and cfg['main_apk_sha256']==MAIN,'original actual032 operator input')
 need(run_dir.is_absolute()and run_dir.resolve()==run_dir and run_dir.parent==ROOT and re.fullmatch('[a-z][a-z0-9-]{1,79}',run_dir.name),'original dedicated run directory')
 report=decode(checked(pin(run_dir/'RESULT.json')));need(report['schema']=='hepta.numeric-instrumentation.phone-leg.v2'and report['passed']is False and
  report['same_owner_cleanup_retry_supported']is True and report['preflight_only']is False and report['operator_input']==input_ref,'original failed numeric run only')
 inv=decode(checked(report['invocation']))
 need(inv['schema']=='hepta.numeric.instrumentation-invocation.v1' and report['invocation']==pin(run_dir/'INVOCATION.json')and
  inv['args']['target_apk_sha256']==MAIN and inv['phone_boot']==cfg['phone_boot'] and
  inv['args']['output_dir']==cfg['dual_root']['app_candidate']+'/'+run_dir.name,'original invocation and same App output')
 latch_ref=pin(ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json');need(latch_ref['sha256']==latch_sha,'reviewed original exact latch')
 latch_value=decode(checked(latch_ref))
 need(latch_value['schema']=='hepta.global-phone-unknown-cleanup.v1'and latch_value['global_phone_business_blocked']is True and
  latch_value['operation_result']==str(run_dir/'RESULT.json')and latch_value['invocation']==report['invocation']and
  latch_value['same_owner_cleanup_retry_supported']is True and latch_value['phone_boot']==cfg['phone_boot'],'latch binds original unknown numeric owner')
 return report,inv,latch_ref

def observe(phone,cfg,inv,result):
 boot,_=phone.scoped('owner-boot',['cat','/proc/sys/kernel/random/boot_id']);need(boot.decode().strip()==cfg['phone_boot'],'same original boot')
 output=same_directories(phone,cfg,inv,phone.out)
 owner,ref=phone.owned_file('original-native-owner',output,'NATIVE-OWNER.json');owner_matches(owner,inv);result['native_owner']=ref
 listing,_=phone.private('owner-file-names',['ls','-1',output]);names=listing.decode('ascii').splitlines()
 need(len(names)<=640 and len(names)==len(set(names))and all(re.fullmatch('[A-Za-z0-9_.-]+',x)for x in names),'bounded original file listing')
 states=sorted(x for x in names if re.fullmatch(r'CLEANUP-STATE-[0-9]{8}\.json',x))
 waits=sorted(x for x in names if re.fullmatch(r'JAVA-OWNER-WAIT-[0-9]{8}\.json',x))
 need(len(states)<=512 and len(waits)<=33,'bounded original journals')
 state=None;wait=None
 if states:
  state,ref=phone.owned_file('last-native-cleanup-state',output,states[-1]);state_matches(state,owner);result['last_native_cleanup_state']=ref
 if waits:
  wait,ref=phone.owned_file('last-java-owner-wait',output,waits[-1]);wait_matches(wait,owner);result['last_java_owner_wait']=ref
 result['native_cleanup_known']=bool(state is not None and state['cleanup_known'])
 result['last_cleanup_api_inflight']=state['inflight']if state is not None else None
 result['native_execution_or_runtime_call_not_excluded']=wait is None
 if result['native_cleanup_known']:
  wrapper,ref=phone.owned_file('completed-instrumentation-wrapper',output,'INSTRUMENTATION.json',required=False)
  if wrapper is not None:
   need(wrapper['same_owner_cleanup_known']is True,'original Java worker confirms completion')
   for k in ('mode','uid','pid','tid','nonce','deadline_boottime_ns'):need(wrapper[k]==owner[k],'completed original wrapper '+k)
   result['completed_instrumentation_wrapper']=ref
  result['owner_observation_complete']=True
  return output,owner,state,wait,names
 stat_raw,rc=phone.private('original-process-stat',['cat','/proc/'+str(owner['pid'])+'/stat'],allowed=None)
 if rc!=0:
  result.update(original_owner_unavailable=True,owner_observation_complete=True,cleanup_still_unknown=True)
  return output,owner,state,wait,names
 status_raw,_=phone.private('original-worker-status',['cat','/proc/'+str(owner['pid'])+'/task/'+str(owner['tid'])+'/status'])
 process_identity(stat_raw,status_raw,owner)
 context,_=phone.private('original-selinux-context',['cat','/proc/'+str(owner['pid'])+'/attr/current'])
 need(re.fullmatch(rb'u:r:untrusted_app(?:_[^:]*)?:[^\r\n]+\n?',context)is not None,'original ordinary App domain')
 maps,_=phone.private('original-process-maps',['head','-c','1048577','/proc/'+str(owner['pid'])+'/maps'])
 need(len(maps)<=1048576,'bounded original mappings');so=mapped_self(maps,owner)
 raw,_=phone.private('original-mapped-self-hash',['sha256sum',so]);need(raw.decode().split()==[owner['self_sha256'],so],'actual same mapped DSO bytes')
 raw,_=phone.private('original-mapped-self-inode',['stat','-c','%d|%i',so])
 need(raw.decode().strip().split('|')==[str(owner['self_dev']),str(owner['self_ino'])],'mapped DSO filesystem identity retained')
 result.update(original_owner_alive=True,original_worker_verified=True,original_mapped_self_verified=True,owner_observation_complete=True)
 return output,owner,state,wait,names

def publish(phone,output,owner,state,wait,names,sequence,inv,result):
 need(state is not None and wait is not None and result.get('original_worker_verified')is True,'original worker waiting at known cleanup boundary')
 raw=request_bytes(owner,state,wait,sequence)
 name='CLEANUP-REQUEST-%08d.txt'%sequence;temporary='.'+name+'.'+owner['nonce']+'.tmp'
 need(name not in names and temporary not in names,'fresh exact original request slot')
 final=output+'/'+name;temp=output+'/'+temporary
 intent={'schema':'hepta.same-owner-cleanup-request-intent.v1','owner':owner,'original_invocation':inv,'request_sequence':sequence,
  'request_sha256':sha(raw),'request_bytes':len(raw),'maximum_publications':1,'automatic_retry':False,'new_inference_permitted':False}
 put(phone.out/'REQUEST-INTENT.json',encoded(intent))
 script='set -eu; umask 077; set -C; if [ -e '+shlex.quote(final)+' ] || [ -L '+shlex.quote(final)+' ] || [ -e '+shlex.quote(temp)+' ] || [ -L '+shlex.quote(temp)+' ]; then exit 44; fi; printf %s '+shlex.quote(raw.decode('ascii'))+' > '+shlex.quote(temp)+'; mv -n '+shlex.quote(temp)+' '+shlex.quote(final)+'; if [ -e '+shlex.quote(temp)+' ] || [ -L '+shlex.quote(temp)+' ]; then exit 45; fi; stat -c '+shlex.quote('%u|%a|%h|%s|%f')+' '+shlex.quote(final)+'; sha256sum '+shlex.quote(final)
 result['request_publication_attempted']=True
 returned,_=phone.private('publish-one-original-cleanup-request',['sh','-c',script])
 lines=returned.decode('ascii').splitlines();need(len(lines)==2,'complete published request observation')
 fields=lines[0].split('|');need(len(fields)==5 and fields[:4]==['10481','600','1',str(len(raw))]and stat.S_ISREG(int(fields[4],16)),'same owned request file')
 need(lines[1].split()==[sha(raw),final],'same published request bytes')
 result.update(request_published=True,request_sequence=sequence,request_sha256=sha(raw),request_accepted_or_cleanup_completed_claimed=False)

def run(cfg,input_ref,run_dir,latch_sha,out,operation,sequence):
 result={'schema':'hepta.same-owner-cleanup-operator.v1','passed':False,'operation':operation,'commands':[],'phone_ui_inputs':0,
  'new_instrumentation_started':False,'new_context_created':False,'inference_reentered':False,'original_deadline_extended':False,
  'latch_cleared':False,'service_setting_written':False,'original_numeric_result_promoted':False,'automatic_cleanup_retry':False,
  'process_absence_used_as_cleanup_proof':False,'root_resolution_still_required':True}
 fd=None
 try:
  report,inv,latch_ref=validate_original(cfg,input_ref,run_dir,latch_sha)
  result.update(original_run=pin(run_dir/'RESULT.json'),original_invocation=report['invocation'],original_latch=latch_ref)
  fd=os.open(cfg['lock']['path'],os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);phone=RecoveryPhone(cfg,out,fd,result,latch_ref)
  phone.lock_check();fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);phone.lock_check()
  output,owner,state,wait,names=observe(phone,cfg,inv,result)
  if operation=='retry-once':
   need(not result['native_cleanup_known'] and not result.get('original_owner_unavailable',False),'no new-owner or completed-resource retry')
   publish(phone,output,owner,state,wait,names,sequence,report['invocation'],result)
  result['passed']=True
 except BaseException as e:result['error']=type(e).__name__+': '+str(e)
 finally:
  if fd is not None:os.close(fd)
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--input-sha256',required=True)
 p.add_argument('--run-dir',type=Path,required=True);p.add_argument('--expected-latch-sha256',required=True);p.add_argument('--name',required=True)
 p.add_argument('--operation',choices=('status','retry-once'),required=True);p.add_argument('--request-sequence',type=int)
 a=p.parse_args();need(not sys.flags.optimize,'assertions enabled');os.umask(0o077)
 ref=pin(a.input);need(ref['sha256']==a.input_sha256,'reviewed exact original input');cfg=decode(a.input.read_bytes())
 need(re.fullmatch('[a-z][a-z0-9-]{1,79}',a.name),'fresh bounded operation name')
 need((a.operation=='status'and a.request_sequence is None)or(a.operation=='retry-once'and a.request_sequence is not None),'explicit single recovery operation')
 out=ROOT/a.name;out.mkdir(mode=0o700,exist_ok=False)
 result=run(cfg,ref,a.run_dir,a.expected_latch_sha256,out,a.operation,a.request_sequence);result['operator_input']=ref
 put(out/'RESULT.json',encoded(result));print(json.dumps({'passed':result['passed'],'result':pin(out/'RESULT.json'),
  'native_cleanup_known':result.get('native_cleanup_known'),'request_published':result.get('request_published'),'error':result.get('error')}),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
