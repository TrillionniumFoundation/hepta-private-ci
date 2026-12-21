import pathlib,json,hashlib,difflib,sys
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-durable')
changes=json.loads(sys.stdin.read());manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
for name,pin in manifest['files'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==pin['sha256'],name
patch=[]
for name,c in changes.items():
 p=root/'temporal'/name;assert p.read_text()==c['before']
 patch+=list(difflib.unified_diff(c['before'].splitlines(True),c['after'].splitlines(True),fromfile='a/'+name,tofile='b/'+name))
 p.write_text(c['after']);raw=p.read_bytes();manifest['files']['temporal/'+name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
(root/'REVISION2_INPUTS.json').write_text(json.dumps(changes,indent=2)+'\n')
(root/'REVISION2_DIFF.patch').write_text(''.join(patch))
manifest['revision']=2;manifest['revision_reason']='Borrow non-Copy budget in owners codec; clone bounded budget for the controlled fixture call.'
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'changed':list(changes),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
