"""Read-only qualification of the exact pre-fix consumer budget discrepancy."""
from pathlib import Path
import argparse,ast,copy,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent
ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args()
S=D/'reference/pre-budget-fix-consumer.py'
assert hashlib.sha256(S.read_bytes()).hexdigest()=='5d224034af4342f787081a160f2685b9fce6202bac10b0c50fbf229c1166a695'
deps=D/'reference/controller018';sys.path.insert(0,str(deps))
import hcsn_receipt_common as C
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
M=load('budget_counterexample_original_consumer',S)
ORIGINAL=load('unchanged_original_final_input',deps/'ordinary_flight_calendar.py');M.configure(ORIGINAL)
for path in (D/'reference/synthetic_fixture.py',D/'reference/qualify_authentication_consumer.py'):
 tree=ast.parse(path.read_text());parts=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
 exec(compile(ast.Module(body=parts,type_ignores=[]),str(path),'exec'),globals())
exec(compile((D/'new_round_fixtures.py').read_text(),str(D/'new_round_fixtures.py'),'exec'),globals())
cases=[]
for authentication in (False,True):
 f=retirement_at_model_budget_limit(authentication)
 try:
  v=validate(f)
  cases.append({'authentication':authentication,'incorrect_acceptance':True,
   'model_rounds':f['terminal']['model_rounds'],'max_model_rounds':f['terminal']['max_model_rounds'],
   'numeric_policy':v['numeric_policy']})
 except ValueError as e:
  cases.append({'authentication':authentication,'incorrect_acceptance':False,'refusal':str(e)})
report={'schema':'hepta.jd019.consumer-pre-fix-counterexample.v1','candidate_sha256':hashlib.sha256(S.read_bytes()).hexdigest(),
 'cases':cases,'phone_calls':0,'model_calls':0,'synthetic_data_only':True}
assert all(v['incorrect_acceptance'] for v in cases),cases
with args.out.open('x') as file:json.dump(report,file,indent=2);file.write('\n')
print(json.dumps(report))
