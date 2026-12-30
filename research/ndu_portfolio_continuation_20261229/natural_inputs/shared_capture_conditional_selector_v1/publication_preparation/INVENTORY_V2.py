import hashlib,json,os,subprocess,sys
from pathlib import Path
c=json.load(sys.stdin)
os.environ['GIT_NO_LAZY_FETCH']='1'
os.environ['GIT_TERMINAL_PROMPT']='0'
P=Path(c['preparation_directory']); P.mkdir(exist_ok=False)
def ident(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha1':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def read(p,pin=None):
 p=Path(p);assert p.is_file() and not p.is_symlink(),str(p)
 b=p.read_bytes()
 if pin: assert len(b)==pin['bytes'] and ident(b)['sha256']==pin['sha256'],str(p)
 return b
def dump(n,obj):
 b=(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
 with (P/n).open('xb') as f:f.write(b)
 return {'path':str(P/n),**ident(b)}
R=Path(c['publication_checkout']);base=c['approved_base']
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=R).decode().strip()==base
assert not subprocess.check_output(['git','status','--porcelain=v1','--untracked-files=all'],cwd=R)
tree=subprocess.check_output(['git','ls-tree','-r','-z',base],cwd=R)
objects={};names=set()
for row in tree.split(b'\0'):
 if not row:continue
 left,name=row.split(b'\t',1);mode,kind,oid=left.decode().split()
 name=name.decode();names.add(name)
 if kind=='blob':objects.setdefault(oid,[]).append(name)
assert not any(n==c['canonical'] or n.startswith(c['canonical']+'/') for n in names)
instructions=[]
for n in sorted(names):
 if n=='AGENTS.md' or n.endswith('/AGENTS.md') and c['canonical'].startswith(n.rsplit('/',1)[0]+'/'):
  b=subprocess.check_output(['git','show',base+':'+n],cwd=R)
  instructions.append({'path':n,**ident(b),'text':b.decode()})
A=Path(c['actual']);ret=json.loads(read(c['retention']['path'],c['retention']))
src={x['relative_path']:x for x in ret['source_rows']}
assert len(ret['public_copies'])==678 and len(src)==814
entries=[];aliases=[];index={}
secret={'launch_nonce','lease_key','access_token','refresh_token','password','session_key'}
def scan(v,p):
 if isinstance(v,dict):
  for k,x in v.items():
   if k.lower() in secret and x:raise ValueError('credential field '+k+' in '+p)
   scan(x,p)
 elif isinstance(v,list):
  for x in v:scan(x,p)
def add(path,dest,expected,category,original=None,alias=False):
 b=read(path,expected);info=ident(b);txt=b.decode('utf-8');rel=Path(dest)
 assert not rel.is_absolute() and '..' not in rel.parts
 assert rel.suffix not in {'.pt','.npz','.npy','.zip','.db','.sqlite','.f32','.bin'},dest
 if rel.suffix=='.json':scan(json.loads(txt),dest)
 if rel.suffix=='.jsonl':
  for line in txt.splitlines():
   if line:scan(json.loads(line),dest)
 key=(Path(path).name,info['sha256'])
 if alias and key in index:
  aliases.append({'original_path':str(path),'public_relative_path':index[key],**info});return
 prior=objects.get(info['git_blob_sha1'],[])
 machine=rel.suffix in {'.json','.jsonl','.tsv','.csv','.log','.stdout','.stderr'} or rel.name in {'stdout','stderr'}
 count=0 if machine or prior else len(txt.splitlines())
 row={'source_path':str(path),'original_path':str(original or path),'relative_path':dest,**info,'category':category,'physical_lines':len(txt.splitlines()),'counted_handwritten_lines':count,'existing_identical_git_paths':prior[:3],'existing_identical_commit':base if prior else None,'line_classification':('exact previously published blob copy' if prior else 'machine data or process log copy' if machine else 'full text lines conservatively counted')}
 entries.append(row);index.setdefault(key,dest)
for rel in sorted(ret['public_copies']):
 x=src[rel];assert x['classification']=='public'
 original=read(A/rel,x);copy=read(A/'public_review'/rel,x);assert original==copy
 category='science_source' if rel.startswith('science_repo/') else 'transport_source' if rel.startswith('transport/') else 'actual_result'
 add(A/'public_review'/rel,'actual/'+rel,x,category,A/rel)
redacted={}
for x in c.get('redactions',[]):
 raw=read(x['path'],x)
 projection={'schema':'hepta.private-preparation-failure-public-projection.v1','original':{k:x[k] for k in ('path','bytes','sha256')},'publication_copy_is_original':False,'reason':'Original preparation tool record contains launch_nonce and remains in private storage. No credential value is copied.','scope':'Pre-freeze metadata builder preparation; not a model/native scientific run. Frozen historical source manifest still binds the unchanged private original.'}
 pin=dump(Path(x['relative_path']).name,projection)
 redacted[x['path']]=pin
 add(pin['path'],x['relative_path'],pin,'source_history_projection')
for x in c['extras']:
 if x['path'] in redacted:
  aliases.append({'original_path':x['path'],'bytes':x['bytes'],'sha256':x['sha256'],'private_original':True,'public_projection':next(r['relative_path'] for r in c['redactions'] if r['path']==x['path']),'byte_identical_public_copy':False})
 else:add(x['path'],x['relative_path'],x,x['category'],alias=True)
for d in c.get('discover',[]):
 files=subprocess.check_output(['/usr/bin/rg','--files',d['directory']]).decode().splitlines()
 matches=[]
 for p in files:
  if Path(p).is_file() and Path(p).stat().st_size==d['bytes'] and ident(read(p))['sha256']==d['sha256']:matches.append(p)
 assert len(matches)==1,(d['sha256'],matches)
 add(matches[0],d['relative_path'],d,d['category'],alias=True)
assert len(set(x['relative_path'] for x in entries))==len(entries)
for x in entries:read(x['source_path'],x)
record={'redactions':c.get('redactions',[]),'schema':'hepta.selector-publication-inventory.v1','passed':True,'base':base,'canonical':c['canonical'],'actual_public_count':678,'files':entries,'aliases':aliases,'retention':c['retention'],'science_reruns':0,'git_mutations':0}
pin=dump('INVENTORY_V1.json',record)
dump('INPUT_CONFIG_V2.json',{k:v for k,v in c.items() if k not in {'inventory_source','failure_history'}})
(P/'INVENTORY_V2.py').write_text(c['inventory_source'])
H=P/'preparation_history_v1';H.mkdir()
for n,text in c['failure_history'].items():
 (H/n).write_text(text)
dump('APPLICABLE_INSTRUCTIONS_V1.json',instructions)
print(json.dumps({'passed':True,'inventory':pin,'files':len(entries),'bytes':sum(x['bytes'] for x in entries),'aliases':len(aliases),'handwritten_lines':sum(x['counted_handwritten_lines'] for x in entries),'large_handwritten':[{'path':x['relative_path'],'lines':x['counted_handwritten_lines']} for x in entries if x['counted_handwritten_lines']>500],'categories':{k:sum(x['category']==k for x in entries) for k in sorted({x['category'] for x in entries})},'instructions':instructions},ensure_ascii=False))
