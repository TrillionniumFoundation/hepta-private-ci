"""HOST-only fixed-transport checks; callbacks never execute ADB or subprocesses."""
import argparse, copy, hashlib, importlib.util, json, math, sys, types
from pathlib import Path
sys.dont_write_bytecode=True
checks=[];refusals=[]
def check(ok,name):
 if not ok:raise AssertionError(name)
 checks.append(name)
def refuse(fn,name):
 try:fn()
 except (RuntimeError,ValueError,TypeError,KeyError,AttributeError):
  checks.append(name);refusals.append(name);return
 raise AssertionError('unexpected admission '+name)
def main():
 p=argparse.ArgumentParser();p.add_argument('--entry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 args=p.parse_args();sp=importlib.util.spec_from_file_location('readonly032_wire_test',args.entry);r=importlib.util.module_from_spec(sp);sp.loader.exec_module(r)
 need_pin={'bytes': 48547, 'sha256': 'ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f'}
 check(r.pin(args.entry.read_bytes())==need_pin,'actual new readonly source frozen')
 b=types.SimpleNamespace(ADB=list(r.WIRELESS_ADB),SERIAL=r.SERIAL,DEX_SHA='c418464c4b9ed7ac55c9d444ca6428c0e7a3cc22bb05a238d6ea447cc377a489')
 original=dict(phone_boot=r.PHONE_BOOT,hardware_serial=r.SERIAL,wireless_endpoint=r.ENDPOINT,
  remote='/data/local/tmp/hepta-vdisplay-profile-'+'a'*32)
 phone=types.SimpleNamespace(state=copy.deepcopy(original))
 calls=[];clock=[100.0]
 def wire(argv,label,timeout,allowed,deadline,**kwargs):
  calls.append(dict(argv=copy.deepcopy(argv),label=label,timeout=timeout,allowed=allowed,deadline=deadline,options=kwargs))
  clock[0]+=0.25
  return (0,b'HOST_FIXTURE_ONLY')
 shell=['shell','-T',r.GUARD_PREFIX+'exec cat /proc/uptime']
 answer=r.fixed_wire(b,phone,wire,shell,'phone-clock',timeout=1.5,deadline=101.5)
 check(answer==(0,b'HOST_FIXTURE_ONLY') and len(calls)==1 and calls[0]['argv']==shell
  and calls[0]['timeout']==1.5 and calls[0]['deadline']==101.5,'original shell bytes and remaining deadline preserved')
 calls.clear()
 r.fixed_wire(b,phone,wire,shell,'reviewed-input',1.5,(0,),101.5,input_ack_wait=True)
 check(len(calls)==1 and calls[0]['options']=={'input_ack_wait':True,'observation_audit':False},'original input ACK option preserved; no second input')
 for key,value in [('phone_boot','other'),('hardware_serial','OTHER'),('wireless_endpoint','192.168.0.99:1')]:
  phone.state=dict(original,**{key:value})
  refuse(lambda:r.fixed_wire(b,phone,wire,shell,'refused'), 'changed '+key)
 phone.state=copy.deepcopy(original)
 old_adb=b.ADB;b.ADB=list(r.USB_ADB);refuse(lambda:r.fixed_wire(b,phone,wire,shell,'refused'),'USB selector cannot silently replace frozen wireless');b.ADB=old_adb
 for command in (['shell','echo x'],['shell','-T','exec true'],['shell','-T',r.GUARD_PREFIX.replace(r.PHONE_BOOT,'wrong')+'exec true'],
   ['connect',r.ENDPOINT],['pair',r.ENDPOINT],['devices']):
  refuse(lambda cmd=command:r.fixed_wire(b,phone,wire,cmd,'refused'),'unqualified transport argv '+command[0]+str(len(command)))
 # Frozen protocol cohorts contain their guarded original command inside the root batch.
 batch=['shell','-T','run-as org.trillionnium.hepta.local su -c '+repr(r.GUARD_PREFIX+'exec true')]
 calls.clear();r.fixed_wire(b,phone,wire,batch,'final-ax-request-response',1.5,(0,),101.5,observation_audit=True)
 check(len(calls)==1 and calls[0]['argv']==batch and calls[0]['deadline']==101.5,'audited cohort shell bytes unchanged')
 refuse(lambda:r.fixed_wire(b,phone,wire,batch,'ordinary-read',observation_audit=True),'embedded guard only for frozen cohort label')
 refuse(lambda:r.fixed_wire(b,phone,wire,batch,'final-ax-request-response',input_ack_wait=True,observation_audit=True),'cohort never becomes input')
 dex=Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766026-r1/controller/probe.dex')
 helper=r.regular(dex,111940);check(r.pin(helper)=={'bytes':111940,'sha256':b.DEX_SHA},'actual qualified helper bytes read on HOST')
 push=['push',str(dex),original['remote']+'/probe.dex']
 real_time=r.time;r.time=types.SimpleNamespace(monotonic=lambda:clock[0])
 try:
  calls.clear();clock[0]=100.0
  answer=r.fixed_wire(b,phone,wire,push,'push-owned-helper')
  check(len(calls)==3 and calls[1]['argv']==push and calls[0]['argv']==calls[2]['argv']==['shell','-T',r.GUARD_PREFIX+'exec true'],
   'single original push bracketed by same hardware boot checks')
  check(all(c['deadline']==120.0 for c in calls) and [c['timeout']for c in calls]==[20.0,19.75,19.5]
   and all(c['allowed']==(0,)for c in calls),'one original twenty-second push budget; no deadline renewal')
  for key,value in [('generation','1'*36),('display_id',1),('display_id',1055),('ui_launch_attempted',True),
    ('helper_launch_attempted',True),('start_attempted',True),('explicit_readonly_attempt',{'x':1}),('remote','/data/local/tmp/other')]:
   phone.state=dict(original,**{key:value});calls.clear();clock[0]=100.0
   refuse(lambda:r.fixed_wire(b,phone,wire,push,'push-owned-helper'),'push scope '+key+str(value))
   check(not calls,'no wire after rejected push scope '+key+str(value))
  phone.state=copy.deepcopy(original)
  for key,kw in [('timeout',{'timeout':21}),('deadline',{'deadline':200.0}),('allowed',{'allowed':(0,1)}),
    ('input',{'input_ack_wait':True}),('audit',{'observation_audit':True})]:
   calls.clear();clock[0]=100.0
   refuse(lambda kw=kw:r.fixed_wire(b,phone,wire,push,'push-owned-helper',**kw),'unreviewed push option '+key)
  for index in (1,2,3):
   calls.clear();clock[0]=100.0
   def failed(*a,**kw):
    result=wire(*a,**kw)
    if len(calls)==index:raise RuntimeError('synthetic original wire failure')
    return result
   refuse(lambda:r.fixed_wire(b,phone,failed,push,'push-owned-helper'),'push bracket fails at boundary '+str(index))
   check(len(calls)==index,'failed or unknown push never retried '+str(index))
  calls.clear();clock[0]=100.0
  def expired(*a,**kw):
   result=wire(*a,**kw);clock[0]=121.0;return result
  refuse(lambda:r.fixed_wire(b,phone,expired,push,'push-owned-helper'),'identity time consumes original push budget')
  check(len(calls)==1,'expired budget stops before push')
 finally:r.time=real_time
 result={'schema':'hepta.readonly032.wireless-host-qualification.v1','passed':True,'checks':len(checks),'expected_refusals':len(refusals),
  'phone_operations':0,'adb_operations':0,'subprocesses':0,'device_cleanup_proof_claimed':False,'source':need_pin,
  'actual_helper':{'path':str(dex),**r.pin(helper)},'check_names':checks,'refusal_names':refusals}
 args.output.write_bytes(r.encoded(result));print(json.dumps({k:v for k,v in result.items()if k not in('check_names','refusal_names')}))
if __name__=='__main__':main()
