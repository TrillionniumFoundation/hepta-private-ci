"""Pure AST extraction of only the saved parent's boolean admission expression."""
from pathlib import Path
import ast,hashlib,json,time
ROOT=Path(__file__).resolve().parent
start=time.process_time()
raw=(ROOT/'reviewed_c4f6/run_once.py').read_bytes()
tree=ast.parse(raw.decode())
main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
node=next(n for n in main.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ok' for t in n.targets))
code=compile(ast.Expression(node.value),'saved_admission_expression','eval')
base={'terminal':{'reaped':True,'exit_code':0,'timed_out':False,'error':None},'unchanged':True,'read_errors':[]}
cases=[('empty_scientific_counts',{'scientific_completed':True},{'scientific_completed':True,'counts':{}}),
       ('nonmapping_counts',{'scientific_completed':True},{'scientific_completed':True,'counts':[]}),
       ('nonmapping_entry',[1],{'scientific_completed':True}),
       ('nonmapping_worker',{'scientific_completed':True},[1])]
results=[]
for name,entry,worker in cases:
 try:r={'accepted':eval(code,{'bool':bool},{**base,'entry':entry,'worker':worker})}
 except BaseException as e:r={'exception':type(e).__name__,'message':str(e)}
 results.append({'case':name,**r})
result={'reviewed_parent_sha256':hashlib.sha256(raw).hexdigest(),'results':results,
        'CPU_seconds':time.process_time()-start,'parent_launches':0,'Actor_calls':0,'DP_calls':0,
        'model_JSON_parses':0,'scope':'only AST-selected boolean expression, no author main or imports'}
(ROOT/'PARENT_SCHEMA_PURE_RESULT.json').open('x').write(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result))
