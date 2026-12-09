import ast,datetime,hashlib,json
from pathlib import Path
d=Path.cwd()
names=['PLAN.json','THEORY.zh-CN.md','metric.py','experiment.py','verify_results.py','make_source.py','task.py','inner.cpp','native_edit.py','wide.py']
assert not (d/'salt.hex').exists() and not (d/'cloud-source.py').exists()
m={}
for n in names:
 b=(d/n).read_bytes();m[n]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
 if n.endswith('.py'):ast.parse(b,filename=n)
for n,sha in {'task.py':'3e735aa10361d990a82a7a7e0b6fc2c9e446e983037dfccf30e29f42267e7e1f','native_edit.py':'9f153533ab7a8f5f40d025d20aaab23b52042d30d4b949c35651e6f59ec29f93','inner.cpp':'6550652909df51f0d305879fee8fdb130b7bc05b7d4ec8761c0023a6dc5e86ef','wide.py':'45aacaed5511736917ec48781a2e6c6707c839462450d41b2216f5c37c775564'}.items():assert m[n]['sha256']==sha
old=(d/'task.py').read_text();seg=ast.get_source_segment(old,next(n for n in ast.parse(old).body if getattr(n,'name',None)=='solve'))
new=(d/'wide.py').read_text();seg2=ast.get_source_segment(new,next(n for n in ast.parse(new).body if getattr(n,'name',None)=='solve_wide'))
assert seg.count('256')==2 and seg.count('512')==1 and seg.replace('def solve(','def solve_wide(').replace('256','1024').replace('512','2048')==seg2
plan=json.loads((d/'PLAN.json').read_bytes());assert plan['n_cases']==48 and plan['salt_commitment']=='6ba4eae816fe221eff8953f1e21e3325d4dee7a0dfd1aacd743bce57532d5e77'
f=dict(files=m,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_tree_parent='127eb56769445cccc80b961f870f31e44e348978',salt_commit=plan['salt_commitment'],protected_graphs_generated=0,solver_calls=0)
with (d/'PRE_EXECUTION.json').open('x') as w:json.dump(f,w,sort_keys=True,indent=2);w.write('\n')
print(hashlib.sha256((d/'PRE_EXECUTION.json').read_bytes()).hexdigest(),json.dumps(m,sort_keys=True))
