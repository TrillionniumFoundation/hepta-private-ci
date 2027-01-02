"""One read-only continuation of the exact Calculator030 disconnected r1.

This module changes only the diagnostic output domain of the frozen r1 reader.
It does not reset r1, replay cleanup, release a task, or write session state.
"""
import argparse, json, stat, sys, types
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CANONICAL=Path('/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-process-observer-r2')
R1=CANONICAL.parent/'calculator-process-observer-r1'
R1_ENTRY=R1/'calculator030_process_observer.py'
R1_OUTPUT=R1/'observation-1798849830788772112'
R1_JOB='1a2d3ce1d7d-5600-2fb4'
R1_SOURCE_SHA='48e860377419dad245e345f5310f162550337e51b4146a4c3ca3de40c41b8f13'
R1_RESULT_SHA='f1e95e8216f74b0dc9c51ad725095c5d9ceda7d8e92235473fda27a4e30dd1a2'
STATE_SHA='e0bb02c1d74a518e558121e13a202f47fc37efac30af2d27f12665373f2e41a6'
SERIAL='ZY22LS7WZT'
PHONE_BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
HOST_BOOT='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
SCHEMA='hepta.calculator030.disconnected-r1-continuation.v1'
PARENT_STATUS_SHA='dff18dce59ca7000971d432524010593c1dc8c2ea1f0000a3bf5620f7254802a'
PARENT_OUTPUT_SHA='39f72c0365d1d77264f6b440a0fe80708dd043572db5f525ad5cdc5d58e1a259'
EXPECTED_COMMAND=[
 '/usr/lib/android-sdk/platform-tools/adb','-H','127.0.0.1','-P','5037','-s',SERIAL,'shell','-T',
 '[ "$(getprop ro.serialno)" = ZY22LS7WZT ] || exit 97; [ "$(cat /proc/sys/kernel/random/boot_id)" = bb5a93d4-42c9-4b5c-98fa-b56646967ade ] || exit 98; exec cat /proc/sys/kernel/random/boot_id']
PINS={
 'result':(R1_OUTPUT/'RESULT.json',42242,R1_RESULT_SHA),
 'state':(R1_OUTPUT/'STATE-REVIEWED.json',37746,STATE_SHA),
 'once':(R1/'OBSERVATION-ATTEMPT.json',600,'c43ac3b423d5f2a54564b73910737bdc3756783e936fc8f5749931b7630791c6'),
 'command':(R1_OUTPUT/'commands/0001-phone-boot.json',503,'9d31268284839ad6f03c18342997f77ec942798de52e1a1f0d8c9e9ee748c578'),
 'stdout':(R1_OUTPUT/'commands/0001-phone-boot.stdout',0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
 'stderr':(R1_OUTPUT/'commands/0001-phone-boot.stderr',35,'b7889ee6db2fff60bf6f25f888f3e06bec27991693b31f357775fcabdb5a6980')}

def need(ok,reason):
 if not ok:raise RuntimeError('CALCULATOR030_RECONNECT_'+reason)

def load_original():
 # No import-cache writes and no execution of r1's __main__ entry.
 import hashlib
 a=R1_ENTRY.lstat()
 need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and R1_ENTRY.resolve()==R1_ENTRY,'ORIGINAL_SOURCE_FILE')
 source=R1_ENTRY.read_bytes();z=R1_ENTRY.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),
  'ORIGINAL_SOURCE_UNCHANGED')
 need(len(source)==19403 and hashlib.sha256(source).hexdigest()==R1_SOURCE_SHA,'ORIGINAL_SOURCE_PIN')
 module=types.ModuleType('calculator030_frozen_r1_for_continuation');module.__file__=str(R1_ENTRY)
 sys.modules[module.__name__]=module;exec(compile(source,str(R1_ENTRY),'exec'),module.__dict__)
 return module

def validate_records(original,records,job_status,job_output):
 result=original.parse(records['result']);state=original.parse(records['state'])
 once=original.parse(records['once']);command=original.parse(records['command'])
 need(result.get('schema')=='hepta.calculator030.original-process-observer.v1.result'
  and result.get('error')=='RuntimeError: phone-boot: return=1; no automatic retry','FIRST_BOOT_FAILURE')
 for field in ('observation_complete','cleanup_known','owned_release_verified','journal_retired',
  'business_goal_verified','grants_action_authority','automatic_retry','original_failures_rewritten','session_state_written'):
  need(result.get(field)is False,'NO_PRIOR_AUTHORITY_'+field)
 for field in ('UI_inputs','device_mutations','cleanup_requests_dispatched'):
  need(type(result.get(field))is int and result[field]==0,'ZERO_PRIOR_MUTATIONS_'+field)
 need(not any(k in result for k in ('installed_before','clock_before','active_before','candidate_process_rows',
  'processes','census_window_seconds','censuses','clock_after','active_after','installed_after')),'NO_LATER_OBSERVATION')
 need(result.get('diagnostic_state')==state,'ORIGINAL_STATE_UNMODIFIED')
 need(state.get('phone_boot')==PHONE_BOOT and state.get('host_boot')==HOST_BOOT,'ORIGINAL_BOOTS')
 need(once=={'schema':'hepta.calculator030.original-process-observer.v1.intent','automatic_retry':False,
  'phone_mutations':0,'output':str(R1_OUTPUT),'state_sha256':STATE_SHA,
  'source':{'path':str(R1_ENTRY),'bytes':19403,'sha256':R1_SOURCE_SHA}},'ORIGINAL_ONCE_BINDING')
 need(command.get('argv')==EXPECTED_COMMAND and type(command.get('exit_code'))is int
  and command['exit_code']==1 and command.get('automatic_retry')is False,'ONLY_EXACT_BOOT_COMMAND')
 started,finished=command.get('host_started_monotonic'),command.get('host_finished_monotonic')
 need(type(started)in(int,float) and type(finished)in(int,float) and 0<started<=finished,'ORIGINAL_COMMAND_CLOCK')
 need(records['stdout']==b'' and records['stderr']==b"adb: device 'ZY22LS7WZT' not found\n",'EXACT_DEVICE_NOT_FOUND')
 need(job_status.get('job_id')==R1_JOB and job_status.get('state')=='failed' and job_status.get('exit_code')==1
  and job_status.get('output_complete')is True and job_status.get('output_durable')is True
  and job_status.get('terminal_publication_confirmed')is True and job_status.get('timed_out')is False
  and job_status.get('automatic_retry')is False,'ORIGINAL_DURABLE_JOB')
 need(job_output=={'schema':'hepta.calculator030.original-process-observer.v1.output','observation_complete':False,
  'result':{'path':str(R1_OUTPUT/'RESULT.json'),'bytes':42242,'sha256':R1_RESULT_SHA},
  'cleanup_known':False,'device_mutations':0,'error':'RuntimeError: phone-boot: return=1; no automatic retry'},
  'ORIGINAL_JOB_OUTPUT_BINDING')
 return state

def prior_failure(original):
 records={};refs={}
 for role,(path,size,digest)in PINS.items():
  data=original.raw(path,digest);need(len(data)==size,'ORIGINAL_LENGTH_'+role)
  records[role]=data;refs[role]={'path':str(path),'bytes':size,'sha256':digest}
 for directory,expected in [(R1_OUTPUT,{'RESULT.json','STATE-REVIEWED.json','commands'}),
  (R1_OUTPUT/'commands',{'0001-phone-boot.json','0001-phone-boot.stdout','0001-phone-boot.stderr'})]:
  a=directory.lstat();need(stat.S_ISDIR(a.st_mode)and directory.resolve()==directory,'ORIGINAL_DIRECTORY')
  need({p.name for p in directory.iterdir()}==expected,'NO_PROCESS_OR_CENSUS_FILES')
 job_status=original.parse(original.raw(ROOT/'PARENT-JOB-STATUS.json',PARENT_STATUS_SHA))
 job_output=original.parse(original.raw(ROOT/'PARENT-JOB-OUTPUT.json',PARENT_OUTPUT_SHA))
 state=validate_records(original,records,job_status,job_output)
 return state,refs

def bind_domain(original):
 need(ROOT==CANONICAL and ROOT.resolve()==ROOT and stat.S_ISDIR(ROOT.lstat().st_mode),'CANONICAL_CONTINUATION_DOMAIN')
 need(original.ROOT==R1 and original.CANONICAL==R1 and original.__file__==str(R1_ENTRY),'UNMODIFIED_ORIGINAL_DOMAIN')
 # Four fixed output/receipt metadata values only; every reader/guard function remains the frozen r1 object.
 original.ROOT=ROOT;original.CANONICAL=CANONICAL;original.SCHEMA=SCHEMA;original.__file__=str(Path(__file__))

def prepare(original):
 state,refs=prior_failure(original)
 m,b=original.load();original.historical(m,b);original.exact_state(m,b,state)
 current=original.raw(original.SESSION/'STATE.json',STATE_SHA)
 need(original.parse(current)==state,'SAME_ORIGINAL_REVIEWED_SESSION')
 return m,b,{'schema':SCHEMA+'.parent-proof','parent_job_id':R1_JOB,'parent_result_sha256':R1_RESULT_SHA,
  'parent_records':refs,'original_source':{'path':str(R1_ENTRY),'bytes':19403,'sha256':R1_SOURCE_SHA},
  'same_serial':SERIAL,'same_phone_boot':PHONE_BOOT,'same_host_boot':HOST_BOOT,
  'task_id':original.TASK,'generation':original.GEN,'once_id':original.ONCE,'scope_sha256':original.SCOPE,
  'recovery_id':original.RECOVERY,'peer_pid':original.PEER_PID,'reviewed_state_sha256':STATE_SHA,
  'r1_stopped_at_first_phone_boot':True,'r1_process_or_census_completed':False,
  'r1_once_and_result_preserved':True,'original_reader_functions_unchanged':True,
  'new_read_only_observation_domain':str(CANONICAL),'phone_operations_during_preparation':0,
  'cleanup_known':False,'owned_release_verified':False,'journal_retired':False,'grants_action_authority':False,
  'device_mutations':0,'UI_inputs':0,'cleanup_requests_dispatched':0,'automatic_retry':False,
  'session_state_written':False,'helper_created':False,'business_started':False}

def execute(original,m,b,proof,expected):
 need(expected==STATE_SHA,'EXACT_ORIGINAL_REVIEWED_STATE_REQUIRED')
 need(ROOT==CANONICAL,'CANONICAL_EXECUTOR_LOCATION')
 # This new domain has its own durable once gate. Neither old once marker is removed or repurposed.
 original.put_new(ROOT/'RECONNECT-BINDING.json',original.encoded(dict(proof,source=original.reference(Path(__file__)))))
 bind_domain(original)
 return original.observe(m,b,expected)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('check-evidence','observe'))
 p.add_argument('--state-sha256');args=p.parse_args();original=load_original();m,b,proof=prepare(original)
 if args.mode=='check-evidence':
  need(args.state_sha256 is None,'NO_UNRELATED_ARGUMENT')
  print(json.dumps(dict(proof,passed=True,phone_executed=False),ensure_ascii=False));return 0
 return execute(original,m,b,proof,args.state_sha256)

if __name__=='__main__':raise SystemExit(main())
