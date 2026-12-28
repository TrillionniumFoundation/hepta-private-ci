from pathlib import Path
import hashlib,json,os,resource,runpy,signal,sys
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_CPU,(180,210))
signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
signal.alarm(225)
root=Path(sys.argv[1]); expected=sys.argv[2]; actual=sys.argv[3]; output=sys.argv[4]
b=(root/'SOURCE_MANIFEST.json').read_bytes()
if hashlib.sha256(b).hexdigest()!=expected: raise ValueError('Source manifest identity')
m=json.loads(b);total=0;seen=set()
for item in m['files']:
 name=item['name']; p=root/name
 if name in seen or Path(name).is_absolute() or '..' in Path(name).parts or p.is_symlink(): raise ValueError('Invalid source member')
 seen.add(name); data=p.read_bytes();total+=len(data)
 if len(data)!=item['bytes'] or hashlib.sha256(data).hexdigest()!=item['sha256'] or total>2*1024**2: raise ValueError('Complete source identity')
if len(seen)!=32: raise ValueError('Complete source inventory')
if any(x in sys.modules for x in ('profile','journal','words','experiment')): raise ValueError('Unexpected module identity')
sys.path.insert(0,str(root/'source'))
sys.argv=[str(root/'source/verify_saved.py'),'--actual',actual,'--output',output]
runpy.run_path(str(root/'source/verify_saved.py'),run_name='__main__')
