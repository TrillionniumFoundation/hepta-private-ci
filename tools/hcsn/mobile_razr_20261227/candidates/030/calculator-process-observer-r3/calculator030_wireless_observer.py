"""Exact wireless transport for the original Calculator030 read-only observation.

No connect/pair operation, no helper, no input, no cleanup or state mutation.
The fixed endpoint is a transport selector; hardware serial and boot stay fixed.
"""
import argparse,stat,sys,types
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CANONICAL=Path('/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-process-observer-r3')
R2=CANONICAL.parent/'calculator-process-observer-r2'
R2_ENTRY=R2/'calculator030_reconnect_observer.py'
R2_SHA='a7500a435e1aefe932c8d99eb8df60208fd887696f3f11cfff55455b0b52e534'
SERIAL='ZY22LS7WZT'
PHONE_BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
ENDPOINT='192.168.0.3:45001'
TRANSPORT_ID=2
IDENTITY_JOB='1a2d3f69f22-5600-32de'
ENUMERATION_JOB='1a2d3f62c98-5600-32cf'
SCHEMA='hepta.calculator030.fixed-wireless-readonly-observation.v1'
USB_ADB=['/usr/lib/android-sdk/platform-tools/adb','-H','127.0.0.1','-P','5037','-s',SERIAL]
WIRELESS_ADB=USB_ADB[:-1]+[ENDPOINT]
GUARD_PREFIX='[ "$(getprop ro.serialno)" = ZY22LS7WZT ] || exit 97; [ "$(cat /proc/sys/kernel/random/boot_id)" = bb5a93d4-42c9-4b5c-98fa-b56646967ade ] || exit 98; '
EVIDENCE_PINS={
 'WIRELESS-IDENTITY.stdout':(525,'61bcaa06bb7199aa53d5a76f981e965d4a5b2bccec03a194bbd9fd5903ca61f3'),
 'WIRELESS-IDENTITY.stderr':(0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
 'WIRELESS-IDENTITY-STATUS.json':(730,'10a7830aead2dce729b279ffc35a572f2ec25d784a4fb3e72d6a1358a9efa32f'),
 'WIRELESS-ENUMERATION.stdout':(114,'1aa4514d66c567973bd85941bf7417895066d0c05135fe5ef3ae694b9bf5ff03'),
 'WIRELESS-ENUMERATION.stderr':(0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
 'WIRELESS-ENUMERATION-STATUS.json':(730,'42c41ce3900437eb0837344ab6b18ce001da7d411d13303f7f32e8663c8487c1')}

def need(ok,reason):
 if not ok:raise RuntimeError('CALCULATOR030_WIRELESS_'+reason)

def load_reconnect():
 import hashlib
 a=R2_ENTRY.lstat();need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and R2_ENTRY.resolve()==R2_ENTRY,'R2_SOURCE_FILE')
 data=R2_ENTRY.read_bytes();z=R2_ENTRY.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),'R2_SOURCE_UNCHANGED')
 need(len(data)==9402 and hashlib.sha256(data).hexdigest()==R2_SHA,'R2_SOURCE_PIN')
 module=types.ModuleType('calculator030_frozen_reconnect_for_wireless');module.__file__=str(R2_ENTRY)
 sys.modules[module.__name__]=module;exec(compile(data,str(R2_ENTRY),'exec'),module.__dict__)
 return module

def require_r2_unused():
 for name in ('RECONNECT-BINDING.json','OBSERVATION-ATTEMPT.json'):
  try:(R2/name).lstat()
  except FileNotFoundError:pass
  else:need(False,'R2_ALREADY_ARMED')
 need(not any(p.name.startswith('observation-')for p in R2.iterdir()),'R2_OBSERVATION_ALREADY_EXISTS')

def validate_wireless_records(original,records):
 for label,job in [('WIRELESS-IDENTITY',IDENTITY_JOB),('WIRELESS-ENUMERATION',ENUMERATION_JOB)]:
  status=original.parse(records[label+'-STATUS.json'])
  need(status.get('job_id')==job and status.get('state')=='succeeded'and status.get('exit_code')==0
   and status.get('output_complete')is True and status.get('output_durable')is True
   and status.get('terminal_publication_confirmed')is True and status.get('timed_out')is False,
   'DURABLE_ORIGINAL_'+label)
  need(records[label+'.stderr']==b'','ORIGINAL_STDERR_'+label)
 identity=records['WIRELESS-IDENTITY.stdout'].decode('utf-8','strict').splitlines()
 need(len(identity)==7 and identity[:5]==['SERIAL='+SERIAL,'BOOT='+PHONE_BOOT,'MODEL=XT2551-3','SDK=36',
  'package:org.trillionnium.hepta.local versionCode:568766030'],'EXACT_HARDWARE_BOOT_AND_PRODUCT')
 need(identity[5]=='package:/data/app/~~-3EPonjz52NNCjstU283Tw==/org.trillionnium.hepta.local-WjBfuKSb5uE0jSpxSUNK2Q==/base.apk'
  and identity[6].startswith('uid=2000(shell) gid=2000(shell) '),'ORIGINAL_PACKAGE_AND_SHELL')
 lines=records['WIRELESS-ENUMERATION.stdout'].decode('ascii','strict').splitlines()
 need(lines==['List of devices attached',ENDPOINT+'      device product:leap_cn model:XT2551_3 device:leap transport_id:2',''],
  'ONLY_CONFIRMED_ENDPOINT')

def wireless_evidence(original):
 records={};refs={}
 for name,(size,digest)in EVIDENCE_PINS.items():
  b=original.raw(ROOT/name,digest);need(len(b)==size,'EVIDENCE_LENGTH')
  records[name]=b;refs[name]={'path':str(ROOT/name),'bytes':size,'sha256':digest}
 validate_wireless_records(original,records)
 return {'identity_job_id':IDENTITY_JOB,'enumeration_job_id':ENUMERATION_JOB,'original_job_records':refs,
  'transport_selector':WIRELESS_ADB,'observed_transport_id':TRANSPORT_ID,'hardware_serial':SERIAL,
  'phone_boot':PHONE_BOOT,'version_code':568766030,'fresh_device_identity_still_required_each_shell':True,
  'connect_or_pair_performed':False,'permission_scope_changed':False}

def require_bound_transport(b,state,argv,kwargs):
 need(b.ADB==WIRELESS_ADB and b.SERIAL==SERIAL,'FIXED_ENDPOINT_AND_HARDWARE_SERIAL')
 need(state.get('phone_boot')==PHONE_BOOT,'SAME_ORIGINAL_PHONE_BOOT')
 need(type(argv)is list and len(argv)==3 and argv[:2]==['shell','-T']
  and type(argv[2])is str and argv[2].startswith(GUARD_PREFIX+'exec '),'EVERY_SHELL_HAS_ORIGINAL_HARDWARE_GUARDS')
 need(not kwargs.get('input_ack_wait'),'NO_INPUT_ACK_OR_PERMISSION')
 require_r2_unused()

def bind_transport(b):
 need(b.ADB==USB_ADB and b.SERIAL==SERIAL,'UNCHANGED_ORIGINAL_DRIVER_SELECTOR')
 parent=b.Phone
 class FixedWirelessReadOnlyPhone(parent):
  def wire(self,argv,label,timeout=20,allowed=(0,),deadline=None,**kwargs):
   require_bound_transport(b,self.state,argv,kwargs)
   return parent.wire(self,argv,label,timeout,allowed,deadline,**kwargs)
 b.ADB=list(WIRELESS_ADB);b.Phone=FixedWirelessReadOnlyPhone
 return parent

def prepare():
 r2=load_reconnect();original=r2.load_original();require_r2_unused()
 m,b,proof=r2.prepare(original);wireless=wireless_evidence(original)
 need(b.ADB==USB_ADB and b.SERIAL==SERIAL,'ORIGINAL_DRIVER_HARDWARE_IDENTITY')
 proof=dict(proof,schema=SCHEMA+'.parent-proof',wireless_transport=wireless,r2_source={'path':str(R2_ENTRY),'bytes':9402,'sha256':R2_SHA},
  r2_never_armed=True,new_read_only_observation_domain=str(CANONICAL),phone_executed=False)
 return r2,original,m,b,proof

def execute(r2,original,m,b,proof,expected):
 need(ROOT==CANONICAL and ROOT.resolve()==ROOT and stat.S_ISDIR(ROOT.lstat().st_mode),'CANONICAL_WIRELESS_DOMAIN')
 need(expected==r2.STATE_SHA,'EXACT_ORIGINAL_STATE')
 require_r2_unused();bind_transport(b)
 # Only this process's fixed output-domain metadata changes. r2 files and markers stay untouched.
 r2.ROOT=ROOT;r2.CANONICAL=CANONICAL;r2.SCHEMA=SCHEMA;r2.__file__=str(Path(__file__))
 return r2.execute(original,m,b,proof,expected)

def main():
 import json
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('check-evidence','observe'))
 p.add_argument('--state-sha256');args=p.parse_args();r2,original,m,b,proof=prepare()
 if args.mode=='check-evidence':
  need(args.state_sha256 is None,'NO_UNRELATED_ARGUMENT')
  print(json.dumps(dict(proof,schema=SCHEMA+'.parent-proof',passed=True,phone_executed=False),ensure_ascii=False));return 0
 return execute(r2,original,m,b,proof,args.state_sha256)

if __name__=='__main__':raise SystemExit(main())
