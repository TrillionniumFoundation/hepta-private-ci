"""Actual consumer and unchanged final-input API. Only explicit synthetic data; no phone/GPU."""
from pathlib import Path
import argparse, ast, copy, hashlib, importlib.util, json, sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
DEPS=ROOT/'reference/controller018'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--consumer',type=Path,default=ROOT/'candidate/source/ordinary_hcsn_jd_workflow.py')
parser.add_argument('--report',type=Path)
args=parser.parse_args()
SOURCE=args.consumer.resolve()
EXPECTED_CONSUMER='265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==EXPECTED_CONSUMER
ORIGINAL_SOURCE=DEPS/'ordinary_flight_calendar.py'
PINS={
 'hcsn_receipt_common.py':'433d98d7f0014ab861df9c93859404a10412d7eb49cee57ffba902f045a7192b',
 'hcsn_input_read_proof.py':'ed59d5edc7cf7ef85f0a1cef8f3c8a7737ee86bbb68a7f6f728e8b744ff0a32f',
 'hcsn_jd_result_verifier.py':'86e14256f3081b13cc439a4ba237874974871689dbc59844d71f6872482bc54d',
 'ordinary_flight_calendar.py':'b5f8c2fe2c4c14f354de6d4e0619780d95be32d7ca5be0655f8920db0cda69f1'}
for name,pin in PINS.items():assert hashlib.sha256((DEPS/name).read_bytes()).hexdigest()==pin
sys.path.insert(0,str(DEPS))
import hcsn_receipt_common as C
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path)
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
M=load('jd019_actual_consumer',SOURCE)
ORIGINAL=load('unchanged_original_final_input',ORIGINAL_SOURCE)
M.configure(ORIGINAL)
reference=ROOT/'reference/qualify_authentication_consumer.py'
fixture_source=ROOT/'reference/synthetic_fixture.py'
assert C.sha(reference.read_bytes())=='d1d424a4ed8db25984dcf4239406dded9744f00ba034519885ac8a2e55da8b24'
assert C.sha(fixture_source.read_bytes())=='8a00ee451daa421db99eaacaa971bd9cb494f05170dcc420b8663ed62c741e9d'
checks=[]
for path in (fixture_source,reference):
 tree=ast.parse(path.read_text())
 parts=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
 exec(compile(ast.Module(body=parts,type_ignores=[]),str(path),'exec'),globals())
# Run the unchanged 018 synthetic statements. The later private phone fixture
# and old parent-014 AST comparison are not part of this local-only test.
tree=ast.parse(reference.read_text())
parts=[n for n in tree.body if 261<=n.lineno and getattr(n,'end_lineno',n.lineno)<323]
exec(compile(ast.Module(body=parts,type_ignores=[]),str(reference),'exec'),globals())
inherited_checks=len(checks)

exec(compile((ROOT/'new_round_fixtures.py').read_text(),str(ROOT/'new_round_fixtures.py'),'exec'),globals())
new_positives=[]
for authentication in (False,True):
 f=build_new_round(authentication);result=validate(f)
 assert result['numeric_policy']['query_submission_and_fresh_read_verified']
 assert result['numeric_policy']['unclaimed_home_retirement_count']==1
 assert result['numeric_policy']['new_home_round_reads']==1
 assert result['numeric_policy']['typed_decisions']==4+int(authentication)
 assert result['numeric_policy']['accepted_inputs']==3+int(authentication)
 assert result['producer_goal_verified'] is False and result['application_e2e_success_claimed'] is False
 new_positives.append({'authentication':authentication,'result':result})
 ok('complete new round with original final-input validation authentication='+str(authentication))

exec(compile((ROOT/'new_round_negative_cases.py').read_text(),str(ROOT/'new_round_negative_cases.py'),'exec'),globals())

if __name__=='__main__':
 report={'schema':'hepta.jd019.consumer-local-qualification.v1','pass':True,
  'candidate':{'path':str(SOURCE),'bytes':SOURCE.stat().st_size,'sha256':C.sha(SOURCE.read_bytes())},
  'current_check_count':len(checks),'inherited_synthetic_subset':inherited_checks,
  'new_and_legacy_regression_checks':len(checks)-inherited_checks,
  'checks':checks,'frozen018_control_count':len(baseline_controls),'frozen018_controls':baseline_controls,
  'complete_positive_chains':[{'authentication':v['authentication'],
   'numeric_policy':v['result']['numeric_policy'],
   'producer_goal_verified':v['result']['producer_goal_verified'],
   'application_e2e_success_claimed':v['result']['application_e2e_success_claimed']} for v in new_positives],
  'partial_positive_chains':partial_positives,
  'final_input_validator':{'path':str(ORIGINAL_SOURCE),'sha256':C.sha(ORIGINAL_SOURCE.read_bytes()),'stubbed':False},
  'no_original_private_fixture_claim':True,'original_private_node_checks_not_reexecuted':110,
  'original_private_auth_fixture_checks_not_reexecuted':40,
  'model_calls':0,'phone_calls':0,'synthetic_evidence_only':True,
  'producer_java_compiled':False,'actual_application_jar_qualified':False,
  'phone_success_demonstrated':False,'new_protocol_locally_qualified':True}
 if args.report:
  with args.report.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n')
 print(json.dumps({'pass':True,'current_checks':len(checks),'inherited_subset':inherited_checks,
  'frozen018_controls':len(baseline_controls),'candidate_sha256':C.sha(SOURCE.read_bytes()),
  'phone_calls':0,'actual_application_jar_qualified':False}))
