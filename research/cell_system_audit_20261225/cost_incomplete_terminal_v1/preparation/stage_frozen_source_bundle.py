"""Create one new bounded source bundle without executing any bundled source."""
import base64, hashlib, json, os, stat, sys, traceback
from pathlib import Path, PurePosixPath
def require(ok, message):
    if not ok: raise ValueError(message)
def ordinary_parent(path):
    for p in (path, *path.parents):
        if os.path.lexists(p):
            require(stat.S_ISDIR(p.lstat().st_mode), 'ordinary directory ancestor: '+str(p))
def put(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    s=path.lstat();check=path.read_bytes()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and check==raw, 'actual retained source bytes')
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
    require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,'source-only isolated interpreter')
    request_raw=sys.stdin.buffer.read(1024**2+1);require(len(request_raw)<=1024**2,'bounded complete request')
    request=json.loads(request_raw);root=Path(request['root'])
    require(root.is_absolute() and '..' not in root.parts and root.parent in (Path('/home/qian-qi'),Path('/home/alex/work')),'explicit source parent')
    require(root.name.startswith(('hepta-cell-fcf2-','cell-fcf2-')) and not os.path.lexists(root),'fresh named source bundle')
    ordinary_parent(root.parent)
    files=request['files'];require(type(files) is list and 1<=len(files)<=128,'bounded source roster')
    seen=set();values=[];total=0
    for row in files:
        name=PurePosixPath(row['path']);require(not name.is_absolute() and str(name)==row['path'] and all(v not in ('','..','.') for v in name.parts),'relative member')
        require(row['path'] not in seen and row['path']!='STAGING_RESULT.json','unique source member')
        seen.add(row['path']);data=base64.b64decode(row['base64'],validate=True)
        require(len(data)==row['bytes'] and len(data)<=1024**2 and hashlib.sha256(data).hexdigest()==row['sha256'],'source pin')
        total+=len(data);values.append((name,data))
    require(total<=700*1024 and all(not any(str(a).startswith(str(b)+'/') for b,_ in values if a!=b) for a,_ in values),'bounded nonoverlapping source members')
    root.mkdir(mode=0o700)
    pins=[put(root/name,data) for name,data in values]
    result={'schema':'hepta.frozen-source-stage.v1','status':'SOURCE_READY_NOT_EXECUTED','root':str(root),'source_files':pins,'file_count':len(pins),'total_source_bytes':total,'compiler_test_native_model_calls':0,'request_sha256':hashlib.sha256(request_raw).hexdigest()}
    result_pin=put(root/'STAGING_RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
    for p in sorted({root.parent,root,*[Path(v['path']).parent for v in pins]},key=str):
        fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    print(json.dumps({'status':result['status'],'file_count':len(pins),'total_source_bytes':total,'result':result_pin},sort_keys=True))
try:main()
except BaseException:
    traceback.print_exc();raise
