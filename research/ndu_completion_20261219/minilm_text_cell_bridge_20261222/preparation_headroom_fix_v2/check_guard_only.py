import ast,hashlib,json,types
from pathlib import Path
payload=json.loads(__import__('sys').stdin.read(1000000))
source=payload['source'];fixtures=payload['fixtures']
raw=source.encode('utf-8')
assert len(raw)==27194 and hashlib.sha256(raw).hexdigest()=='572f1d44080f0d13c2430b6a833153e63725d4fdb18f2eacae31afdeed898339'
tree=ast.parse(source,filename='prepare_start.headroom_v2.py')
compile(tree,'prepare_start.headroom_v2.py','exec')
functions=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='check_free']
assert len(functions)==1
node=functions[0];only=ast.Module(body=[node],type_ignores=[]);ast.fix_missing_locations(only)
records=[];calls=0;checks=0
for case in fixtures:
 record={};bio=types.SimpleNamespace(WRITE_CAP=512<<20,IO={'write_bytes':case['written']},check_time=lambda d:None)
 fakeos=types.SimpleNamespace(path=types.SimpleNamespace(lexists=lambda p:False),statvfs=lambda p:types.SimpleNamespace(f_bavail=case['free'],f_frsize=1))
 def need(ok,label):
  if not ok: raise RuntimeError(label)
 ns={'bio':bio,'FINAL':0,'os':fakeos,'ROOT':Path('/not_a_real_execution_root'),'need':need,'record':record}
 exec(compile(only,'check_free.extracted.py','exec'),ns)
 error=None
 try:
  calls+=1;ns['check_free'](case['reserve'])
 except RuntimeError as e:error=str(e)
 row={'id':case['id'],'error':error,'record':record};records.append(row)
 assert error==case['expected'];checks+=1
 assert record['required_free_observations']==[case['required']];checks+=1
 assert record['free_observations']==[case['free']];checks+=1
assert calls==6 and checks==18
print(json.dumps({'schema':'hepta.preparation.remaining-write-guard.fixed-result.v1','complete':True,'calls':calls,'checks':checks,'records':records,'actual_disk_reads':0,'workspace_copies':0,'original_preparation_replayed':False,'source_compile_only':True},separators=(',',':')),flush=True)
