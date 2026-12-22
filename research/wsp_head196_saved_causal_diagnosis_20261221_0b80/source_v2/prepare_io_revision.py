"""Prepare isolated IO-only revision; no science modules imported or invoked."""
from pathlib import Path
import ast,hashlib,json,os,time
OLD=Path('/home/qian-qi/wsp0b80-head196-saved-diagnosis-preparation-v1')
ROOT=Path(__file__).resolve().parent
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,b):
 p=ROOT/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 os.umask(0o077);started=time.process_time()
 raw=(OLD/'PROTOCOL_DRAFT.json').read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='bb7611e82976b0f53705375f5628efe6c4f66dfb6dbda1175810d35272e185bc'
 old=json.loads(raw);write('retained_v1/PROTOCOL_DRAFT.json',raw)
 active={};source_names=('bounded_arithmetic.py','pinned_io.py','state_diagnostics.py','causal_diagnostics.py','diagnose.py')
 for name,ident in old['source_files'].items():
  b=(OLD/name).read_bytes();assert pin(b)==ident;write('retained_v1/'+name,b)
  if name in source_names:
   if name=='diagnose.py':
    text=b.decode();changes=[
     ('import argparse,hashlib,json,math,os,resource,signal,sys,time,traceback','import argparse,hashlib,json,math,os,resource,signal,sys,time,traceback\nimport encodings.cp437'),
     ("or name.startswith(self.out+os.sep)","or name.startswith(self.out+os.sep) or (name==self.out and not write and bool(flags&os.O_DIRECTORY))"),
     ("for name,identity in protocol['source_files'].items():load_checked(ROOT/name,identity)",
      "for name,identity in protocol['source_files'].items():load_checked(ROOT/name,identity)\n codec=protocol['runtime_dependencies']['cp437'];need(str(Path(encodings.cp437.__file__).resolve())==codec['path'],'preloaded codec path')\n load_checked(codec['path'],{k:codec[k] for k in ('bytes','sha256')})")]
    for a,c in changes:assert text.count(a)==1;text=text.replace(a,c)
    b=text.encode()
   ast.parse(b,filename=name);compile(b,name,'exec');active[name]=write(name,b)
 m=(OLD/'INPUT_MANIFEST_DRAFT.json').read_bytes();assert pin(m)=={k:old['input_manifest'][k] for k in ('bytes','sha256')}
 write('INPUT_MANIFEST_DRAFT.json',m)
 dep={'path':'/usr/lib/python3.14/encodings/cp437.py','bytes':34564,
  'sha256':'5c2a5015cd36cf7f561269f33dec4c323093d3d88b0673969accdabdcb9ce2cb'}
 assert pin(Path(dep['path']).read_bytes())=={k:dep[k] for k in ('bytes','sha256')}
 previous=Path('/home/qian-qi/wsp0b80-head196-saved-causal-diagnosis-v1');retained=[]
 for p in sorted(previous.rglob('*')):
  if not p.is_file():continue
  assert not p.is_symlink() and p.stat().st_nlink==1
  b=p.read_bytes();assert len(b)<8*1024**2
  name='retained_v1_event/'+str(p.relative_to(previous));write(name,b);retained.append({'name':name,**pin(b)})
 oldmain=ast.parse((OLD/'diagnose.py').read_bytes());newmain=ast.parse((ROOT/'diagnose.py').read_bytes())
 def functions(tree):return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
 oldf,newf=functions(oldmain),functions(newmain)
 unchanged=[k for k in oldf if oldf[k]==newf[k]];changed=[k for k in oldf if oldf[k]!=newf[k]]
 assert set(changed)=={'Scope','main'}
 assert all(active[n]==old['source_files'][n] for n in source_names if n!='diagnose.py')
 notes={'v1_protocol_sha256':pin(raw)['sha256'],'v1_event_job':'1a29b1bd508-d253-6a56','v1_failed_preserved':True,
  'v1_logical_scientific_inputs_read':0,'v1_states':0,'unchanged_modules':[n for n in source_names if n!='diagnose.py'],
  'changed_functions':changed,'unchanged_top_level_functions':unchanged,'scope_extension':'only exact own output root, readonly O_DIRECTORY',
  'dependency':'preload and exact source pin cp437, no broad stdlib read allowance',
  'active_sources':active,'runtime_dependency':dep,'retained_event_files':retained,'preparation_CPU_seconds':time.process_time()-started,
  'diagnosis_modules_imported_or_executed':False,'new_scientific_dispatch':0}
 write('REVISION_DIFF.json',jb(notes))
 draft=dict(old);draft['revision']='isolated-io-v2';draft['prior_failed_protocol_sha256']=pin(raw)['sha256']
 draft['prior_failed_job']='1a29b1bd508-d253-6a56';draft['source_files']=active;draft['runtime_dependencies']={'cp437':dep}
 draft['status']='PREPARED_IO_REVISION_AWAITING_IO_QUALIFICATION_AND_ROOT_REVIEW'
 write('PROTOCOL_V2_DRAFT.json',jb(draft))
 fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 print(json.dumps({'prepared':True,'sources':active,'new_scientific_dispatch':0,'protocol':pin(jb(draft))}),flush=True)
if __name__=='__main__':main()
