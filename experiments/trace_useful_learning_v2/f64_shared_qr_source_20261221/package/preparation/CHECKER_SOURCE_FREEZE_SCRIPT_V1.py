from pathlib import Path
import ast,hashlib,json,sys
root=Path('/private/tmp/hepta-p15-f64-shared-qr-d01ae8c518bc-v1/candidate-v1')
payload=json.loads(sys.stdin.read())
source=payload['source'].encode()
path=root/'source-v1/check_f64_shared_qr_v1.py'
with path.open('xb') as f:f.write(source)
tree=ast.parse(source,filename=str(path))
result={'path':str(path),'bytes':len(source),'sha256':hashlib.sha256(source).hexdigest(),'syntax':'Python AST parse only; module was not executed or imported','ast_top_level_nodes':len(tree.body),'new_solver_calls':0,'new_model_calls':0,'new_compiler_invocations':0}
out=root/'CHECKER_SOURCE_IDENTITY.json'
with out.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(result))
