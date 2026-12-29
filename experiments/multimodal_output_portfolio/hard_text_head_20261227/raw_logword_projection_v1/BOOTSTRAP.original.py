import pathlib,json,hashlib,ast,sys,runpy
p=pathlib.Path(sys.argv[1]);raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()==sys.argv[2]
a=json.loads(raw);root=pathlib.Path(a['workspace']);root.mkdir(exist_ok=False);s=root/'source';s.mkdir()
for n,t in a['files'].items():
 assert pathlib.Path(n).name==n;v=t.encode();f=s/n;f.open('xb').write(v);assert f.read_bytes()==v
 if n.endswith('.py'):compile(ast.parse(t),str(f),'exec')
assert {'bytes':(s/'SOURCE_MANIFEST.json').stat().st_size,'sha256':hashlib.sha256((s/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}==a['source_manifest']
sys.argv=[str(s/'run_projection.py')];runpy.run_path(sys.argv[0],run_name='__main__')
