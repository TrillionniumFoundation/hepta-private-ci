#!/usr/bin/env python3
"""Create-only local qualification; no H, phone, Java build, network or publication."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys,traceback
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def pin(path):
 p=Path(path);return {'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':sha(p)}
def save(path,value):
 with Path(path).open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--consumer',type=Path,default=D/'candidate/source/ordinary_hcsn_jd_workflow.py')
 ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
 out=a.out.resolve();out.mkdir(parents=False);source=a.consumer.resolve()
 result={'schema':'hepta.jd019.consumer-qualification-summary.v1','pass':False,'phone_calls':0,
  'host_connector_calls':0,'model_calls':0,'java_build_or_actual_jar_qualification':False,
  'phone_success_demonstrated':False,'synthetic_data_only':True}
 commands=[]
 def run(label,argv):
  argv=list(map(str,argv));save(out/(label+'.ARGV.json'),argv)
  proc=subprocess.run(argv,cwd=D,stdin=subprocess.DEVNULL,capture_output=True,timeout=150)
  (out/(label+'.stdout')).write_bytes(proc.stdout);(out/(label+'.stderr')).write_bytes(proc.stderr)
  commands.append({'label':label,'argv':argv,'exit_code':proc.returncode,
   'stdout':pin(out/(label+'.stdout')),'stderr':pin(out/(label+'.stderr'))})
  assert proc.returncode==0,(label,proc.stderr.decode(errors='replace')[-4000:])
 try:
  inputs=json.loads((D/'QUALIFICATION-INPUTS.json').read_text())
  for rel,digest in inputs['files'].items():
   original=D/rel;p=original.resolve()
   assert p.is_relative_to(D) and not original.is_symlink() and sha(p)==digest,rel
  assert sha(source)==inputs['candidate_sha256']
  run('derive-reproduction',[sys.executable,'-B',D/'derive_consumer.py','--out',out/'reproduction'])
  recreated=out/'reproduction/candidate/source/ordinary_hcsn_jd_workflow.py'
  assert recreated.read_bytes()==source.read_bytes()
  run('consumer-regression',[sys.executable,'-B',D/'test_new_round.py','--consumer',source,'--report',out/'TEST-RESULT.json'])
  t=json.loads((out/'TEST-RESULT.json').read_text())
  assert t['pass'] and t['current_check_count']==235 and t['frozen018_control_count']==2
  run('pre-fix-counterexamples',[sys.executable,'-B',D/'probe_budget_limit.py','--out',out/'PRE-FIX-COUNTEREXAMPLES.json'])
  b=json.loads((out/'PRE-FIX-COUNTEREXAMPLES.json').read_text())
  assert len(b['cases'])==2 and all(v['incorrect_acceptance'] for v in b['cases'])
  result['pass']=True
  result.update(candidate=pin(source),inputs=pin(D/'QUALIFICATION-INPUTS.json'),
   current_checks=t['current_check_count'],inherited_synthetic_subset=t['inherited_synthetic_subset'],
   frozen018_controls=t['frozen018_control_count'],pre_fix_counterexample_controls=len(b['cases']),
   reproduction_byte_equal=True,test_result=pin(out/'TEST-RESULT.json'),
   pre_fix_result=pin(out/'PRE-FIX-COUNTEREXAMPLES.json'),
   legacy_recovery_functions_ast_unchanged=True,
   missing_original_private_fixture_checks_not_reexecuted={'node':110,'authentication':40},
   interpreter={'path':sys.executable,'version':sys.version})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 result['commands']=commands;save(out/'RESULT.json',result)
 print(json.dumps({'pass':result['pass'],'result':pin(out/'RESULT.json'),'error':result.get('error')}))
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
