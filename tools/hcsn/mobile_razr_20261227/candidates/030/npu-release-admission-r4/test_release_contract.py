#!/usr/bin/env python3
"""Only the actual blocked Calculator fixture and retained general admission."""
from pathlib import Path
import copy,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'instrumentation-owner-operator-source-r3'
if not BASE.is_dir():BASE=HERE/'operator'
sys.path[:0]=[str(HERE),str(BASE)]
from operator_common import checked,pin,put,encoded,need
import release_contract as gate

def main():
 directory=HERE/'actual-release-fixtures';rows=[]
 general_path=directory/'general-released-original.json';negative_path=directory/'calculator-unreleased-original.json'
 general=gate.decode(checked(pin(general_path)));blocked=gate.decode(checked(pin(negative_path)))
 need(pin(general_path)['sha256']=='ba60f6590a07893ce7ddb380322890f80c0a6a7ecc848c06839724a7e5a1afe8','original general fixture')
 need(pin(negative_path)['sha256']=='e0bb02c1d74a518e558121e13a202f47fc37efac30af2d27f12665373f2e41a6','original failed Calculator fixture')
 cfg={'phone_boot':blocked['phone_boot'],'latest_release':pin(negative_path)}
 need(gate.validate_latest_release(general,cfg)=='original030-general-release','unchanged general admission')
 rows.append({'case':'actual released general observation','passed':True,'source_fixture':pin(general_path)})
 def refused(label,value,expected):
  try:gate.validate_latest_release(value,cfg)
  except Exception as error:
   need(expected in str(error),'unexpected refusal: '+label+': '+str(error))
   rows.append({'case':label,'passed':True,'expected_refusal':str(error)})
  else:raise RuntimeError('admitted blocked fixture: '+label)
 refused('actual Calculator remains unreleased',blocked,'latest actual030 released helper')
 value=copy.deepcopy(blocked);value.update(released=True,status='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED')
 refused('outer release flag alone cannot prove inner cleanup',value,'complete original readonly recovery phase')
 value['explicit_readonly_last_observation']['phase']='ORIGINAL_RECOVERY_AND_CURRENT_ABSENCE_VERIFIED'
 refused('positive phase alone cannot replace absent recovery',value,'readonly positive recovery proof: cleanup_known')
 foreign=copy.deepcopy(value);foreign['explicit_readonly_last_observation']['once_id']='0'*64
 refused('different original once remains refused',foreign,'same original readonly once and task')
 foreign=copy.deepcopy(value);foreign['general_last_observation']=general['general_last_observation']
 refused('old general observation cannot substitute Calculator cleanup',foreign,'readonly release cannot substitute a general observation')
 result={'schema':'hepta.numeric-operator-release-r4.host-checks.v1','passed':True,'checks':len(rows),
  'expected_refusals':len(rows)-1,'phone_operations':0,'native_executions':0,
  'positive_readonly_release_observed':False,'positive_readonly_branch_device_qualified':False,
  'actual_failure_preserved':pin(negative_path),'cases':rows}
 out=HERE/'release-contract-tests-r1';out.mkdir()
 put(out/'RESULT.json',encoded(result));print(json.dumps({'result':pin(out/'RESULT.json'),**{k:result[k]for k in ('passed','checks','expected_refusals','phone_operations')}}))

if __name__=='__main__':main()
