"""Original Java-only observation validator; no phone calls."""
import re
from operator_common import need
from recovery_protocol import decode as load_json

def observation(raw,rc,invocation):
 text=raw.decode('utf-8','strict');rows=re.findall(r'^INSTRUMENTATION_RESULT: receipt=(.*)$',text,re.M)
 need(rc==0 and len(rows)==1,'one actual standard instrumentation receipt');value=load_json(rows[0])
 need(value.get('observation_schema')=='hepta.numeric.instrumentation-observation.v2'
      and value.get('preflight_only') is True,'explicit version2 Java-only receipt')
 for field in ['probe_load_attempted','probe_loaded','native_entered','native_returned']:
  need(value.get(field) is False,'probe initialization/entry not excluded: '+field)
 need(value['nonce']==invocation['args']['nonce'] and value['uid']==10481
      and type(value['pid']) is int and value['pid']>0 and type(value['tid']) is int
      and value['tid']>0 and value['tid']!=value['pid'],'actual original App worker and nonce')
 deadline=int(invocation['args']['deadline_boottime_ns'])
 need(value['deadline_boottime_ns']==deadline and invocation['observed_device_boottime_ns']<=value['started_boottime_ns']<=value['finished_boottime_ns']<deadline,'one original boottime deadline')
 need(type(value['passed']) is bool,'boolean observed result')
 need(re.findall(r'^INSTRUMENTATION_CODE:\s*(-?\d+)\s*$',text,re.M)==['-1' if value['passed'] else '0']
      and re.findall(r'^INSTRUMENTATION_RESULT: passed=(.*)$',text,re.M)==['true' if value['passed'] else 'false'],'final standard result matches receipt')
 checks=value['canonical_checks'];roles=['target_apk','test_apk','target_files_dir','native_dir','dsp_dir','fixture','phone_reference','output_dir','probe_so']
 need(type(checks) is list and 1<=len(checks)<=len(roles) and [x['role']for x in checks]==roles[:len(checks)],'ordered original path observations')
 for index,item in enumerate(checks):
  need(isinstance(item.get('input'),str) and len(item['input'])<4096,'bounded path observation')
  if item['role'] in invocation['args']:need(item['input']==invocation['args'][item['role']],'observed supplied path differs')
  if 'canonical'in item:need(isinstance(item['canonical'],str) and type(item['equal']) is bool,'actual canonical path observation')
  if item['role']!='target_files_dir' and (index<len(checks)-1 or value['passed']):
   need(item.get('absolute') is True and item.get('equal') is True,'earlier strict canonical check must have passed')
 need(value['phase']=='preflight_complete' or value['phase']=='target_files_dir' or value['phase'].startswith('canonical:'),'no loading phase permitted')
 if value['passed']:
  need(len(checks)==9 and value['phase']=='preflight_complete' and value['preflight_only_passed'] is True
       and value['numeric_suite_executed'] is False and value['numeric_qualification_passed'] is False,'Java-only completion is not numerical qualification')
 elif value.get('error')=='java.lang.IllegalStateException: numeric instrumentation: canonical absolute path':
  last=checks[-1];need(value['phase']=='canonical:'+last['role'] and last['role']!='target_files_dir'
       and type(last.get('absolute')) is bool and type(last.get('equal')) is bool
       and not(last['absolute'] and last['equal']),'canonical refusal must carry its actual failed predicate')
 return value
