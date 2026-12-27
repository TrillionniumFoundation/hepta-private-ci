import ast,hashlib,json,os,sys
from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-text-block-readonly-29c21622-20261227-v2')
raw=sys.stdin.buffer.read((1<<20)+1)
if len(raw)>1<<20 or hashlib.sha256(raw).hexdigest()!='ec037bcdc197ea673368f53fb1e2052bb1e44f8c534089b21595c41cd5ea3a52':raise ValueError('Exact frozen independent audit packet')
p=json.loads(raw)
if p['workspace']!=str(ROOT):raise ValueError('Owned fixed root')
os.umask(0o077);ROOT.mkdir(exist_ok=False)
def write(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=data:raise OSError('Original complete write readback')
write(ROOT/'SOURCE_PACKET.original.json',raw)
for name,text in p['files'].items():
 rel=Path(name)
 if rel.is_absolute() or '..' in rel.parts or rel.as_posix()!=name:raise ValueError('Exact bounded relative member')
 write(ROOT/rel,text.encode())
source=ROOT/'source';mf=(source/'SOURCE_MANIFEST.json').read_bytes()
if hashlib.sha256(mf).hexdigest()!=p['source_manifest']['sha256']:raise ValueError('Source MF')
files=json.loads(mf)['files'];actual={f.relative_to(source).as_posix() for f in source.rglob('*') if f.is_file()}
if actual!=set(files)|{'SOURCE_MANIFEST.json'}:raise ValueError('Source membership')
for name,pin in files.items():
 data=(source/name).read_bytes()
 if {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}!=pin:raise ValueError('Source member words')
 if name.endswith('.py'):ast.parse(data);compile(data,str(source/name),'exec')
write(ROOT/'PREPARATION.json',(json.dumps({'source':p['source_manifest'],'members':len(files)+1,'AST_compile_only':14,'no_candidate_or_science_import_in_preparation':True,'then_exec_independent_readonly':True},sort_keys=True,indent=2)+'\n').encode())
os.execv('/usr/bin/python3.14',['/usr/bin/python3.14','-I','-B',str(source/'run_t_readonly.py'),'--source-manifest',p['source_manifest']['sha256'],'--binding-sha256',p['binding']['sha256']])
