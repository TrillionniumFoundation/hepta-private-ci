#!/usr/bin/env python3
"""HOST-only original HIA execution -> actual unchanged032 Java consumer causality."""
import argparse,hashlib,json,subprocess,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
JAR_SHA='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'

def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--baseline-jar',required=True,type=Path);p.add_argument('--android-jar',required=True,type=Path)
 p.add_argument('--jdk-bin',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
 a=p.parse_args();out=a.output.absolute();out.mkdir(parents=True,exist_ok=False)
 commands=[];report={'schema':'hepta.android.hia-budget-causal-host.v1','passed':False,'commands':commands,
   'phone_calls':0,'apk_builds':0,'handoffs':0,'model_inference':False,'android_native_execution':False}
 def run(label,argv,timeout=40):
  done=subprocess.run(argv,cwd=ROOT,capture_output=True,timeout=timeout)
  (out/(label+'.stdout')).write_bytes(done.stdout);(out/(label+'.stderr')).write_bytes(done.stderr)
  commands.append({'label':label,'argv':argv,'exit_code':done.returncode,
    'stdout':ref(out/(label+'.stdout')),'stderr':ref(out/(label+'.stderr'))})
  if done.returncode!=0:raise RuntimeError(label+' failed: '+done.stderr.decode(errors='replace')[-3000:])
 try:
  jar=ref(a.baseline_jar);assert jar['bytes']==8368658 and jar['sha256']==JAR_SHA,'actual032 JAR differs'
  report['inputs']=[jar,ref(a.android_jar),ref(a.jdk_bin/'javac'),ref(a.jdk_bin/'java')]
  run('budget-abi-tests',[sys.executable,'-B',str(ROOT/'tests-r2/test_budget_abi.py'),'--root',str(ROOT),'--output',str(out/'ABI-RESULT.json')])
  cp=str(a.baseline_jar)+':'+str(a.android_jar);cases={}
  for name in 'ABC':
   case=out/name;case.mkdir();prepared=case/'prepared';classes=case/'classes';classes.mkdir()
   run('prepare-'+name,[sys.executable,'-B',str(ROOT/'source-r2/execute_hia_budget.py'),
     '--formal-root',str(ROOT/'formal-d5d9b688'),'--source',str(ROOT/('fixtures-r2/'+name+'.hia')),
     '--request',str(ROOT/'fixtures-r2/BUDGET-REQUEST.json'),'--output',str(prepared)])
   run('javac-'+name,[str(a.jdk_bin/'javac'),'--release','8','-encoding','UTF-8','-Xlint:all','-Werror',
     '-classpath',cp,'-d',str(classes),str(ROOT/'source-r2/java/org/trillionnium/hepta/local/HiaBoundOwnerAdmission.java'),
     str(prepared/'HiaCompiledOwnerBinding.java')])
   if name=='A':
    testclasses=out/'test-classes';testclasses.mkdir()
    run('compile-probe',[str(a.jdk_bin/'javac'),'-encoding','UTF-8','-Xlint:all','-Werror','-classpath',str(classes)+':'+cp,
      '-d',str(testclasses),str(ROOT/'tests-r2/java/org/trillionnium/hepta/local/HiaBudgetConsumerProbe.java')])
   run('actual032-consumer-'+name,[str(a.jdk_bin/'java'),'-classpath',str(testclasses)+':'+str(classes)+':'+cp,
     'org.trillionnium.hepta.local.HiaBudgetConsumerProbe',str(prepared)])
   actual=json.loads((out/('actual032-consumer-'+name+'.stdout')).read_text())
   binding=json.loads((prepared/'BINDING.json').read_text());execution=json.loads((prepared/'CORE-EXECUTION.json').read_text())
   assert actual['passed'] is True and actual['handoffs']==actual['phone_calls']==0
   assert actual['budget_id']==binding['selected_budget_id']
   assert execution['values']==[binding['scalar_result']] and execution['program_sha256']==binding['references']['core']['sha256']
   cases[name]={'source':ref(prepared/'program.hia'),'binding':ref(prepared/'BINDING.json'),
     'execution':ref(prepared/'CORE-EXECUTION.json'),'execution_value':execution['values'][0],
     'core_sha256':execution['program_sha256'],'actual_consumer':actual,
     'actual_consumer_stdout':ref(out/('actual032-consumer-'+name+'.stdout')),
     'generated_binding':ref(prepared/'HiaCompiledOwnerBinding.java')}
  assert [cases[k]['execution_value'] for k in 'ABC']==[0,1,0]
  assert [(cases[k]['actual_consumer']['ttl_ms'],cases[k]['actual_consumer']['max_rounds']) for k in 'ABC']==[(300000,20),(600000,40),(300000,20)]
  assert len({cases[k]['core_sha256'] for k in 'ABC'})==3
  assert len({cases[k]['actual_consumer']['owner_sha256'] for k in 'ABC'})==1
  assert len({cases[k]['actual_consumer']['authorization_sha256'] for k in 'ABC'})==1
  assert cases['A']['actual_consumer']['intent_sha256']==cases['C']['actual_consumer']['intent_sha256']
  assert cases['A']['actual_consumer']['intent_sha256']!=cases['B']['actual_consumer']['intent_sha256']
  report.update(passed=True,cases=cases,abi_tests=ref(out/'ABI-RESULT.json'),
    execution_kind='unchanged_upstream_hosted_Core_interpreter',
    changed_program_result_changes_actual_typed_budget=True,
    different_program_same_result_keeps_actual_typed_budget=True,
    unchanged_owner_and_tool_authorization=True,
    mapping_scope='explicit authorized INITIAL budget candidates only; no App opcode or active lease update')
 except BaseException as error:
  report.update(error=type(error).__name__+': '+str(error),traceback=traceback.format_exc())
 finally:
  result=out/'RESULT.json';result.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
  print(json.dumps({'passed':report['passed'],'result':ref(result),'error':report.get('error'),'phone_calls':0}))
 return 0 if report['passed'] else 1
if __name__=='__main__':sys.exit(main())
