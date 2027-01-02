"""Actual-parser HOST regression; all device reads are synthetic boundaries.

No Phone, process, ADB, mutex, installation or target App is invoked. The
original signed032 consumer's identity, once token and binary scope parser run
unchanged. Fixture results do not assert phone cleanup or business success.
"""
import argparse
import base64
import copy
import importlib.util
import json
import struct
import tempfile
import time
import types
from pathlib import Path

CHECKS=[]
REFUSALS=[]

def check(ok,name):
 if not ok:raise AssertionError(name)
 CHECKS.append(name)

def refuse(fn,name):
 try:fn()
 except (RuntimeError,ValueError,TypeError,KeyError,AttributeError):
  CHECKS.append(name);REFUSALS.append(name);return
 raise AssertionError('unexpected admission: '+name)

def module(path,name):
 spec=importlib.util.spec_from_file_location(name,path)
 out=importlib.util.module_from_spec(spec);spec.loader.exec_module(out);return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--entry',type=Path,required=True)
 p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 args=p.parse_args();r=module(args.entry,'readonly032_control_test')
 entry_raw=args.entry.read_bytes()
 check(r.pin(entry_raw)=={'bytes': 48547, 'sha256': 'ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f'},'frozen tested entry')
 raw=args.base.read_bytes();check(r.pin(raw)==r.BASE_PIN,'frozen actual032 base')
 policy=r.read_policy();entry=r.sha(entry_raw);b=r.build_base(raw,args.base,policy,entry)
 # The read_private/device_clock boundary below never uses the transport
 # protocol. Keep the original context constructor, without loading any host
 # dependency or permitting a transport call in this isolated local test.
 b.p=types.SimpleNamespace(HOST_ONLY_UNUSED_TRANSPORT_BOUNDARY=True)
 path=args.entry.parent/'ordinary_explicit_readonly.py';original_raw=path.read_bytes()
 check(r.pin(original_raw)=={'bytes':98293,'sha256':'0372346dcae938940c3fc1a146074f75d62a25a738a7e7feccc0eb824ecb1fc3'},'frozen actual v2 consumer')
 a=module(path,'actual032_explicit_control_test')
 state=r.create_state(b,types.SimpleNamespace(target_package='com.motorola.cn.calculator',dex=Path('/not-executed.dex')),policy,entry)
 state.update(ui_launch_attempted=True,display_id=1055,task={'task_id':1333,'display_id':1055},
  generation='11111111-2222-3333-4444-555555555555',phone_boot=r.PHONE_BOOT)
 inspection={'path':'/synthetic/inspection.json','bytes':123,'sha256':'a'*64}
 state.update(used_inspections=[inspection['sha256']],latest_inspection=None,
  last_input={'inspection':inspection,'target':{'text':r.OPEN},'readonly_ui_kind':'open'})
 selected={'package':state['target_package'],'user_id':10,'target_sha256':'b'*64,
  'choice_wire':'synthetic_choice_boundary','target_wire':'synthetic_target_boundary',
  'component':'com.motorola.cn.calculator/com.motorola.cn.calculator.Calculator'}
 prepared=dict(a.context_identity(state),selection=selected,baseline_tasks=[],boot_count=86,
  prepared_elapsed_ms=100,prepared_host_monotonic=time.monotonic())
 a.arm(state,prepared,inspection);a.mark_dispatch(state)
 check(a.require_intent(state)['dispatch_attempted'] is True,'actual arm and one-use token parsed')
 intent=state['explicit_readonly_attempt'];task='1'*32
 generation='aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee';created=200;expires=90200
 wire=b''.join(a.mutf(x) for x in ('hepta.public-own-group.scope.v1',task,
  a.sha(('hepta.explicit.readonly.home.v2\n'+selected['choice_wire']).encode()),generation,selected['target_sha256']))
 wire+=struct.pack('>iiiqq',10481,10,86,created,expires)
 journal=dict(schema='hepta.explicit-readonly-session.v2',capability='readonly_home.v1',
  task_id=task,generation=generation,owner_uid=10481,boot_count=86,
  created_elapsed_ms=created,expires_elapsed_ms=expires,
  choice_wire=selected['choice_wire'],target_wire=selected['target_wire'],target_sha256=selected['target_sha256'],
  scope_wire=base64.urlsafe_b64encode(wire).rstrip(b'=').decode(),scope_sha256=a.sha(wire),
  state='CLEANUP_UNKNOWN',spawn_attempted=True,launch_attempted=True,display_id=1056,
  last_response=None,retained_nonce_sha256='c'*64)
 journal_raw=r.encoded(journal);a.lease(journal_raw,intent,93000)
 a.bind_original(intent,journal,dict(r.pin(journal_raw),path='/synthetic/active-original.json'))
 check(True,'actual original 90-second lease and Java scope wire accepted')
 terminal={key:None for key in a.TERMINAL_KEYS.split()}
 terminal.update(schema='hepta.explicit-readonly-terminal.v2',**{key:journal[key] for key in
  ('task_id','generation','target_sha256','scope_sha256')},cleanup_known=False,
  broker_exit_observed=True,broker_output_eof=True,broker_output_overflow=False,
  broker_output_read_failed=False,broker_output_sha256='d'*64,initial_view_captured=False,
  ax_complete=False,business_goal_verified=False,model_inference_performed=False,
  physical_input_count=0,error='SYNTHETIC_NORMAL_CLOSE_UNKNOWN')
 adapter=r.RecoveryAdapter(b,lambda:a,b.readonly_check)
 counter=[0];read_calls=[]
 with tempfile.TemporaryDirectory(prefix='readonly032-control-fixture-') as directory:
  root=Path(directory)
  def invoke(action='recover',changed_state=None,changed_journal=None,changed_terminal='original',
             clock=93000,boot=86,markers=None,known=False,recoveries=None):
   current=copy.deepcopy(state) if changed_state is None else copy.deepcopy(changed_state)
   jr=journal if changed_journal is None else changed_journal
   tr=terminal if changed_terminal=='original' else changed_terminal
   def private(_phone,relative,dest,label,_api,**kwargs):
    read_calls.append(relative)
    if relative==a.JOURNAL:body=r.encoded(jr)
    elif relative==a.TASK_ROOT+'/'+task+'/RESULT.json':body=None if tr is None else r.encoded(tr)
    else:raise AssertionError('unexpected private fixture path: '+relative)
    return (body,{'missing':True} if body is None else {'file':dict(r.pin(body),path=str(dest/label))})
   a.read_private=private
   a.device_clock=lambda *_args,**_kwargs:{'elapsed_ms':clock,'boot_count':boot}
   adapter.list_recoveries=lambda *_args:([] if recoveries is None else recoveries,{'fixture':True})
   counter[0]+=1;out=root/str(counter[0]);out.mkdir()
   observation={'markers':{'explicit_readonly_v2':{}} if markers is None else markers,
    'explicit_readonly':{'cleanup_known':known}}
   return adapter.control_subject(object(),current,observation,out,'synthetic',action)
  subject=invoke();check(subject['task_id']==task and subject['action']=='recover','original terminal recovery admitted after lease plus 2 seconds')
  for clock in (90199,90200,92199,92200):
   refuse(lambda value=clock:invoke(clock=value),'recovery cannot precede strict expiry plus 2 seconds '+str(clock))
  for key,value in (('boot_count',87),('owner_uid',10482),('display_id',0),('display_id',1),('display_id',1055),
    ('display_id',1057),('task_id','2'*32),('generation','bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee'),
    ('scope_sha256','e'*64),('retained_nonce_sha256','f'*64),('expires_elapsed_ms',90320),
    ('created_elapsed_ms',199),('target_sha256','e'*64),('target_wire','other'),('choice_wire','other')):
   bad=dict(journal,**{key:value})
   refuse(lambda value=bad:invoke(changed_journal=value),'changed original lease '+key+' '+str(value))
  refuse(lambda:invoke(boot=87),'current device boot changed')
  for lifecycle in ('RESERVED','STARTING','ACTIVE'):
   refuse(lambda value=lifecycle:invoke(changed_journal=dict(journal,state=value)),'recovery cannot act on live '+lifecycle)
  refuse(lambda:invoke(changed_terminal=None),'recovery needs original failed terminal')
  for key,value in (('task_id','2'*32),('generation','bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee'),
    ('target_sha256','e'*64),('scope_sha256','f'*64),('cleanup_known',True),('model_inference_performed',True),
    ('business_goal_verified',True),('physical_input_count',1),('physical_input_count',False)):
   bad=dict(terminal,**{key:value})
   refuse(lambda value=bad:invoke(changed_terminal=value),'changed original terminal '+key)
  refuse(lambda:invoke(markers={'general_app_lease_v5':{}}),'foreign active task marker')
  refuse(lambda:invoke(known=True),'no control after verified current exit')
  refuse(lambda:invoke(recoveries=['12345678-1234-1234-1234-123456789abc']),'no adoption of earlier recovery attempt')
  for lifecycle in ('RESERVED','STARTING','ACTIVE'):
   value=invoke(action='stop',changed_journal=dict(journal,state=lifecycle),changed_terminal=None,clock=300)
   check(value['action']=='stop','normal Stop only original live '+lifecycle)
  refuse(lambda:invoke(action='stop',changed_journal=dict(journal,state='ACTIVE')),'Stop cannot repeat against terminal run')
  for lifecycle in ('CLOSING','CLEANUP_UNKNOWN','RELEASED'):
   refuse(lambda value=lifecycle:invoke(action='stop',changed_journal=dict(journal,state=value),changed_terminal=None),'Stop cannot restart terminal '+lifecycle)
  for key,value in (('display_id',1057),('phone_boot','other'),('apk_sha256','f'*64),('generation','bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee')):
   bad=copy.deepcopy(state);bad[key]=value
   refuse(lambda value=bad:invoke(changed_state=value),'outer/original identity changed '+key)
  bad=copy.deepcopy(state);bad['readonly_controls']={'recover':{'dispatch_attempted':True}}
  refuse(lambda:invoke(changed_state=bad),'same control cannot be retried')

 cmd=['input','-d','1055','tap','100','100']
 r.input_admission(state,cmd);check(True,'actual open arm permits only pending original UI transport')
 for key,value in (('dispatch_attempted',False),('dispatch_outcome','INPUT_COMMAND_RETURNED_ZERO'),('inspection_ref',{'sha256':'e'*64})):
  bad=copy.deepcopy(state);bad['explicit_readonly_attempt'][key]=value
  refuse(lambda value=bad:r.input_admission(value,cmd),'open transport cannot replay/change '+key)
 for action,text in (('recover',r.RECOVER),('stop','停止')):
  s=copy.deepcopy(state);s['last_input'].update(readonly_ui_kind=action,target={'text':text})
  bound=dict(subject,action=action);adapter.arm_control(s,bound,inspection);adapter.mark_control_dispatch(s,action)
  r.input_admission(s,cmd);check(True,'pending original '+action+' transport admitted')
  for key,value in (('dispatch_attempted',False),('dispatch_outcome','INPUT_COMMAND_RETURNED_ZERO'),('inspection',{'sha256':'e'*64})):
   bad=copy.deepcopy(s);bad['readonly_controls'][action][key]=value
   refuse(lambda value=bad:r.input_admission(value,cmd),'control transport cannot replay/change '+action+' '+key)
  bad=copy.deepcopy(s);bad['last_input']['target']['text']='开始任务'
  refuse(lambda:r.input_admission(bad,cmd),'cannot relabel Start as '+action)
 result={'schema':'hepta.explicit-readonly032.actual-parser-control-qualification.v1','passed':True,
  'checks':len(CHECKS),'expected_refusals':len(REFUSALS),'phone_operations':0,'adb_operations':0,
  'subprocesses':0,'production_mutex_touched':False,'fixture_private_read_count':len(read_calls),
  'synthetic_inputs_are_phone_evidence':False,'business_success_claimed':False,
  'actual_scope_parser_unmodified':True,'actual_once_parser_unmodified':True,
  'entry':r.pin(entry_raw),'actual_base':r.pin(raw),'actual_consumer':r.pin(original_raw),
  'check_names':CHECKS,'refusal_names':REFUSALS}
 args.output.write_bytes(r.encoded(result))
 print(json.dumps({key:value for key,value in result.items() if key not in ('check_names','refusal_names')}))

if __name__=='__main__':main()
