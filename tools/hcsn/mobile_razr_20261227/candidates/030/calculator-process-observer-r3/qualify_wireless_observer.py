"""HOST-only exact selector tests; production Phone.wire is never executed."""
import ast,hashlib,importlib.util,json,tempfile,types
from pathlib import Path
root=Path(__file__).resolve().parent;entry=root/'calculator030_wireless_observer.py'
spec=importlib.util.spec_from_file_location('calculator030_wireless_host_test',entry)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
r2,original,read_only,b,proof=m.prepare()
checks=[];refusals=[]
def check(name,value):
 if not value:raise AssertionError(name)
 checks.append(name)
def refuse(name,call):
 try:call()
 except (RuntimeError,ValueError,TypeError,KeyError):checks.append(name);refusals.append(name);return
 raise AssertionError('accepted '+name)
check('actual r1 failure and wireless evidence validate',proof['r1_stopped_at_first_phone_boot']and proof['r2_never_armed'])
check('endpoint and hardware identity separate',m.WIRELESS_ADB[-1]==m.ENDPOINT and b.SERIAL==m.SERIAL and m.ENDPOINT!=m.SERIAL)
records={name:original.raw(root/name,digest)for name,(size,digest)in m.EVIDENCE_PINS.items()}
for name,label,old,new in [
 ('unknown endpoint','WIRELESS-ENUMERATION.stdout',m.ENDPOINT.encode(),b'192.168.0.4:45001'),
 ('different transport record','WIRELESS-ENUMERATION.stdout',b'transport_id:2',b'transport_id:3'),
 ('different hardware serial','WIRELESS-IDENTITY.stdout',m.SERIAL.encode(),b'OTHER_SERIAL'),
 ('different phone boot','WIRELESS-IDENTITY.stdout',m.PHONE_BOOT.encode(),b'00000000-0000-0000-0000-000000000000'),
 ('different installed product','WIRELESS-IDENTITY.stdout',b'568766030',b'568766032')]:
 changed=dict(records);changed[label]=changed[label].replace(old,new)
 refuse(name,lambda changed=changed:m.validate_wireless_records(original,changed))
changed=dict(records);j=original.parse(changed['WIRELESS-IDENTITY-STATUS.json']);j['job_id']='wrong-job'
changed['WIRELESS-IDENTITY-STATUS.json']=original.encoded(j)
refuse('identity job cannot change',lambda:m.validate_wireless_records(original,changed))

# Original command builder with a collecting wire, never the production transport.
parent=b.Phone;state=original.parse(original.raw(original.SESSION/'STATE.json',r2.STATE_SHA))
p=object.__new__(parent);p.state=state;p.scripts=set();recorded=[]
p.wire=lambda argv,label,*a,**kw:(recorded.append((argv,label,a,kw)),(0,b'fixture'))[1]
parent.command(p,['cat','/proc/sys/kernel/random/boot_id'],'fixture-boot');argv=recorded[0][0]
check('actual command builder preserves serial and boot prefix',argv[2]==m.GUARD_PREFIX+'exec cat /proc/sys/kernel/random/boot_id')
before=dict(b.__dict__);old_methods={name:getattr(parent,name)for name in ('command','allow','installed','lock_check','private','__init__')}
check('bind retains original parent class',m.bind_transport(b)is parent)
check('only selector and guard subclass change',{k for k,v in before.items()if b.__dict__[k]!=v}=={'ADB','Phone'})
check('hardware serial unchanged',b.SERIAL==m.SERIAL)
check('old methods and permissions inherited unchanged',all(getattr(b.Phone,k)is v for k,v in old_methods.items()))
check('original census function unchanged',b.release_absence_census is before['release_absence_census'])
check('original eight second window unchanged','deadline=time.monotonic()+8'in original.raw(r2.R1_ENTRY).decode())
check('full exact prefix passes guard',m.require_bound_transport(b,state,argv,{})is None)

# Fake parent records delegation. No actual wire, subprocess or Phone constructor runs.
calls=[]
class FakeParent:
 def wire(self,argv,label,timeout=20,allowed=(0,),deadline=None,**kw):
  calls.append((argv,label,timeout,allowed,deadline,kw));return 0,b'fake'
fake=types.SimpleNamespace(ADB=list(m.USB_ADB),SERIAL=m.SERIAL,Phone=FakeParent)
m.bind_transport(fake);fp=fake.Phone();fp.state=state
check('timeout allowed deadline delegated exactly',fp.wire(argv,'fixture',3.25,(0,40),1234.5,observation_audit=False)==(0,b'fake')
 and calls==[(argv,'fixture',3.25,(0,40),1234.5,{'observation_audit':False})])
for name,field,value in [('unapproved selector','ADB',m.USB_ADB[:-1]+['192.168.0.4:45001']),
 ('transport id instead of endpoint','ADB',m.USB_ADB[:-2]+['-t','2']),('replaced hardware serial','SERIAL',m.ENDPOINT)]:
 old=getattr(fake,field);setattr(fake,field,value)
 refuse(name,lambda:fp.wire(argv,'fixture'));setattr(fake,field,old)
changed_state=dict(state);changed_state['phone_boot']='other-boot';fp.state=changed_state
refuse('changed runtime boot before wire',lambda:fp.wire(argv,'fixture'));fp.state=state
for name,bad in [('missing hardware prefix',['shell','-T','exec cat /proc/sys/kernel/random/boot_id']),
 ('endpoint in hardware check',['shell','-T',argv[2].replace(m.SERIAL,m.ENDPOINT)]),
 ('missing boot guard',['shell','-T',argv[2].replace(m.PHONE_BOOT,'')]),('connect operation',['connect',m.ENDPOINT])]:
 refuse(name,lambda bad=bad:fp.wire(bad,'fixture'))
refuse('input ACK refused',lambda:fp.wire(argv,'fixture',input_ack_wait=True))
check('refusals never reach parent wire',len(calls)==1)
with tempfile.TemporaryDirectory(prefix='hepta-wireless-r2-marker-test-')as tmp:
 old=m.R2;m.R2=Path(tmp)
 for name in ('RECONNECT-BINDING.json','OBSERVATION-ATTEMPT.json','observation-claimed'):
  p=m.R2/name;p.touch();refuse('r2 marker '+name,m.require_r2_unused);p.unlink()
 m.R2=old
m.require_r2_unused()
check('r2 real markers remain absent',not(m.R2/'RECONNECT-BINDING.json').exists()and not(m.R2/'OBSERVATION-ATTEMPT.json').exists())
check('r3 real markers never armed',not(root/'RECONNECT-BINDING.json').exists()and not(root/'OBSERVATION-ATTEMPT.json').exists())
tree=ast.parse(entry.read_bytes());calls_ast=[n for n in ast.walk(tree)if isinstance(n,ast.Call)]
check('no connect cleanup or direct subprocess',not any(isinstance(n.func,ast.Attribute)and n.func.attr in
 ('run','Popen','connect','pair','persist','tap','release','recover','kill','unlink')for n in calls_ast))
check('no endpoint or hardware CLI overrides',all(flag not in entry.read_text()for flag in
 ('--endpoint','--serial','--boot','--transport','--reset','--cleanup')))
result={'schema':m.SCHEMA+'.host-qualification','passed':True,'checks':len(checks),'expected_refusals':len(refusals),
 'check_names':checks,'refusal_names':refusals,'phone_operations':0,'production_wire_executed':False,
 'real_observation_armed':False,'source':{'path':str(entry),'bytes':entry.stat().st_size,'sha256':hashlib.sha256(entry.read_bytes()).hexdigest()}}
if __name__=='__main__':
 import sys
 if len(sys.argv)==2:
  with Path(sys.argv[1]).open('x')as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(result,ensure_ascii=False))
