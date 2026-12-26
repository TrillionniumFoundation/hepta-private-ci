import sys,json,hashlib,tarfile,io
from pathlib import Path
r=json.load(sys.stdin);root=Path('/home/alex/work/cell-fcf2-learn-a1-native-20261223-v1')
def check(ok,msg):
 if not ok: raise RuntimeError(msg)
def ident(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
raw=(root/'A1_SOURCE_STATIC_V1.tar.gz').read_bytes()
check(len(raw)==106952 and ident(raw)['sha256']==r['archive_sha256'],'archive')
praw=(root/'A1_SOURCE_STATIC_V1_PACKAGE.json').read_bytes();check(ident(praw)['sha256']==r['package_sha256'],'package')
p=json.loads(praw)
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
 ms=t.getmembers();check(len(ms)==46 and len({m.name for m in ms})==46,'members')
 check(all(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts for m in ms),'paths')
 data={m.name:t.extractfile(m).read() for m in ms}
check(set(data)=={m['path'] for m in p['members']},'complete package')
for m in p['members']:
 x=ident(data[m['path']]);check(x['bytes']==m['bytes'] and x['sha256']==m['sha256'],'member '+m['path'])
s=data['freeze-v1/SOURCE_MANIFEST_V1.json'];check(ident(s)['sha256']==r['source_manifest_sha256'],'source manifest')
m=json.loads(s);check(m['file_count']==23 and m['files']==r['files'],'frozen source identities')
for f in m['files']:
 b=data['source/'+f['path']];i=ident(b);check(i['bytes']==f['bytes'] and i['sha256']==f['sha256'],'source '+f['path'])
check(raw==(root/'A1_SOURCE_STATIC_V1.tar.gz').read_bytes(),'archive unchanged')
out={'schema':'hepta.learn.a1.root-archive-review.v1','status':'PASS_EXISTING_ARTIFACTS_ONLY','archive':ident(raw),'source_manifest_sha256':r['source_manifest_sha256'],'member_count':46,'source_files':23,'members':{k:ident(v) for k,v in data.items()},'new_compiler_invocations':0,'new_native_application_calls':0,'new_reader_forwards':0,'new_oracle_executions':0,'public_data_reads':0}
dest=root/'root-publication-v1';dest.mkdir(exist_ok=True)
for n,b in [('ROOT_ARCHIVE_REVIEW_V1.json',(json.dumps(out,indent=2,sort_keys=True)+'\n').encode()),('check_archive_v1.py',r['script'].encode()),('REQUEST_V1.json',(json.dumps(r,indent=2,sort_keys=True)+'\n').encode())]:
 with (dest/n).open('xb') as f:f.write(b)
print(json.dumps({k:v for k,v in out.items() if k!='members'}))
