"""Narrow HOST tests for the r1 disconnection continuation; no Phone constructed."""
import ast,copy,hashlib,importlib.util,json,tempfile,types
from pathlib import Path

root=Path(__file__).resolve().parent
entry=root/'calculator030_reconnect_observer.py'
spec=importlib.util.spec_from_file_location('calculator030_reconnect_host_test',entry)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
original=m.load_original()
checks=[];refusals=[]
def check(label,value):
 if not value:raise AssertionError(label)
 checks.append(label)
def refuse(label,call):
 try:call()
 except (RuntimeError,ValueError,TypeError,KeyError,FileExistsError):checks.append(label);refusals.append(label);return
 raise AssertionError('accepted '+label)

records={role:original.raw(path,digest)for role,(path,size,digest)in m.PINS.items()}
status=original.parse(original.raw(root/'PARENT-JOB-STATUS.json',m.PARENT_STATUS_SHA))
output=original.parse(original.raw(root/'PARENT-JOB-OUTPUT.json',m.PARENT_OUTPUT_SHA))
reviewed=m.validate_records(original,records,status,output)
check('actual r1 first boot failure validates',reviewed['phone_boot']==m.PHONE_BOOT)
check('actual r1 result hash bound',original.sha(records['result'])==m.R1_RESULT_SHA)
check('same original task generation once and peer constants',
 original.TASK=='4691460428fa49019072b74e5685cc16'and original.GEN=='a77fd68b-04ff-4e20-9291-e1306ef522b2'
 and original.ONCE=='f21164bae212f0eb87ad1fbdb5dc1dd07ddc13024085cd5cc3cdb1ce8e1ae071'and original.PEER_PID==27566)
for label,role,key,value in [
 ('later process observation','result','processes',[]),('later census observation','result','censuses',[]),
 ('already successful observation','result','observation_complete',True),('prior cleanup claimed','result','cleanup_known',True),
 ('prior device input','result','UI_inputs',1),('prior journal retirement','result','journal_retired',True),
 ('wrong initial command exit','command','exit_code',0),('changed original once','once','state_sha256','0'*64),
 ('different phone boot','state','phone_boot','00000000-0000-0000-0000-000000000000')]:
 altered=dict(records);obj=original.parse(altered[role]);obj[key]=value;altered[role]=original.encoded(obj)
 refuse(label,lambda altered=altered:m.validate_records(original,altered,status,output))
for label,role,value in [('nonempty prior stdout','stdout',b'fake-boot\n'),
 ('different adb error','stderr',b'adb: device offline\n')]:
 altered=dict(records);altered[role]=value
 refuse(label,lambda altered=altered:m.validate_records(original,altered,status,output))
altered=dict(records);cmd=original.parse(altered['command']);cmd['argv']=list(cmd['argv']);cmd['argv'][6]='OTHER_SERIAL'
altered['command']=original.encoded(cmd)
refuse('different serial refused',lambda:m.validate_records(original,altered,status,output))
for label,key,value in [('different parent job','job_id','other-job'),('undurable parent job','output_durable',False)]:
 changed=dict(status);changed[key]=value
 refuse(label,lambda changed=changed:m.validate_records(original,records,changed,output))
changed=copy.deepcopy(output);changed['result']['sha256']='0'*64
refuse('parent job cannot point to another result',lambda:m.validate_records(original,records,status,changed))

state,refs=m.prior_failure(original)
check('actual directory contains only first phone boot records',set(refs)==set(m.PINS))
before={k:v for k,v in original.__dict__.items()}
function_ids={k:id(v)for k,v in before.items()if isinstance(v,types.FunctionType)}
m.bind_domain(original)
changed={k for k,v in before.items()if original.__dict__[k]!=v}
check('only four fixed receipt output metadata values rebound',changed=={'ROOT','CANONICAL','SCHEMA','__file__'})
check('all original reader and guard function objects unchanged',all(id(original.__dict__[k])==v for k,v in function_ids.items()))
check('new original observer once path is separate',original.ROOT/'OBSERVATION-ATTEMPT.json'!=m.R1/'OBSERVATION-ATTEMPT.json')
check('actual r1 once marker unchanged',m.load_original().sha(records['once'])==m.PINS['once'][2])
refuse('already rebound domain cannot rebound again',lambda:m.bind_domain(original))

# Only the entry ordering is exercised below; no original Phone or observe body runs.
calls=[]
with tempfile.TemporaryDirectory(prefix='hepta-calculator030-reconnect-test-')as tmp:
 sandbox=Path(tmp);saved=(m.ROOT,m.CANONICAL);m.ROOT=m.CANONICAL=sandbox
 frozen=m.load_original()
 stub=types.SimpleNamespace(ROOT=m.R1,CANONICAL=m.R1,__file__=str(m.R1_ENTRY),SCHEMA=frozen.SCHEMA,
  put_new=frozen.put_new,encoded=frozen.encoded,reference=lambda path:{'path':str(path),'sha256':'test-only'},
  observe=lambda mm,bb,expected:(calls.append(expected),1)[1])
 proof={'parent_job_id':m.R1_JOB,'parent_result_sha256':m.R1_RESULT_SHA,'grants_action_authority':False}
 refuse('changed reviewed session refused before intent',lambda:m.execute(stub,None,None,proof,'0'*64))
 check('refused state makes no observation or marker',not calls and not list(sandbox.iterdir()))
 check('entry returns original observer failure',m.execute(stub,None,None,proof,m.STATE_SHA)==1)
 marker=original.parse((sandbox/'RECONNECT-BINDING.json').read_bytes())
 check('new once marker names exact original failed job',marker['parent_job_id']==m.R1_JOB and marker['parent_result_sha256']==m.R1_RESULT_SHA)
 check('only one original read-only observe call',calls==[m.STATE_SHA])
 refuse('same continuation domain cannot be replayed',lambda:m.execute(stub,None,None,proof,m.STATE_SHA))
 check('failed prior observation does not get automatic retry',calls==[m.STATE_SHA])
 m.ROOT,m.CANONICAL=saved

tree=ast.parse(entry.read_bytes());calls_ast=[n for n in ast.walk(tree)if isinstance(n,ast.Call)]
check('entry calls no phone input or release mutation',not any(isinstance(n.func,ast.Attribute)and n.func.attr in
 ('command','wire','installed','persist','tap','release','recover','create_state','kill','unlink')for n in calls_ast))
check('CLI cannot choose task peer serial or boot',not any(x in entry.read_text()for x in
 ('--pid','--serial','--boot','--task','--generation','--cleanup','--reset')))
check('preparation did not arm real continuation markers',not (root/'RECONNECT-BINDING.json').exists()
 and not (root/'OBSERVATION-ATTEMPT.json').exists())
result={'schema':m.SCHEMA+'.host-qualification','passed':True,'checks':len(checks),'expected_refusals':len(refusals),
 'check_names':checks,'refusal_names':refusals,'phone_operations':0,'original_observe_executed':False,
 'real_continuation_armed':False,'r1_result_sha256':m.R1_RESULT_SHA,
 'source':{'path':str(entry),'bytes':entry.stat().st_size,'sha256':hashlib.sha256(entry.read_bytes()).hexdigest()}}
if __name__=='__main__':
 import sys
 if len(sys.argv)==2:
  with Path(sys.argv[1]).open('x')as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(result,ensure_ascii=False))
