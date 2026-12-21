from pathlib import Path
import hashlib,json,os,stat,sys,resource,time
start=time.monotonic()
root=Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/batch33_independent_reception_peer_v1')
inv=json.loads((root/'TRANSPORT_INVENTORY.json').read_bytes())
rows=inv['rows']+[{'original_path':str(root/'INPUT.json'),'bytes':5641,'sha256':'b25dbf7471cef86754153097c8bea40afd448d6d4ecab2e4ebe733d96b4bc69c','git_blob':'a98e6032c700e6a9539aab79387127d4f8298c74'}]
passed=[];missing=[];different=[]
for row in rows:
 p=Path(row['original_path'])
 if not p.exists():missing.append(row);continue
 a=p.stat()
 if not stat.S_ISREG(a.st_mode):different.append({'path':str(p),'reason':'not_regular'});continue
 raw=p.read_bytes();b=p.stat()
 sha=hashlib.sha256(raw).hexdigest();git=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
 ok=(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns) and len(raw)==row['bytes'] and git==row['git_blob'] and ('sha256' not in row or sha==row['sha256'])
 observed={'path':str(p),'bytes':len(raw),'sha256':sha,'git_blob':git}
 (passed if ok else different).append(observed)
result={'normal':not missing and not different,'metadata_only':True,'files_expected':len(rows),'files_verified':len(passed),'verified_bytes':sum(x['bytes'] for x in passed),'missing':missing,'different':different,'files':passed,'receiver_executions':0,'source_imports':0,'AST_compile_project_science_H_ref_calls':0,'actual_one_exists':(root/'actual_one').exists(),'python_executable':sys.executable,'python_version':sys.version,'inherited_RLIMIT_CPU':resource.getrlimit(resource.RLIMIT_CPU),'elapsed_seconds':time.monotonic()-start}
out=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode()
p=root/'DEPENDENCIES_PREFLIGHT.json'
if p.exists():assert p.read_bytes()==out,'exclusive preflight receipt'
else:
 with p.open('xb') as f:f.write(out)
print(json.dumps({'normal':result['normal'],'files_verified':len(passed),'verified_bytes':result['verified_bytes'],'missing':missing,'different':different,'actual_one_exists':result['actual_one_exists'],'receiver_executions':0,'python_executable':sys.executable,'python_version':sys.version,'inherited_RLIMIT_CPU':result['inherited_RLIMIT_CPU'],'receipt':{'path':str(p),'bytes':len(out),'sha256':hashlib.sha256(out).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(out)).encode()+b'\0'+out).hexdigest()}}))
