"""Independent owner reconstructs chronological targets from actual first-parent changes."""
import hashlib,json,os,subprocess
from pathlib import Path
b=Path.cwd();p=b/'cochange';p.mkdir(mode=0o700)
for sub in ('owner','public','source-blobs'):(p/sub).mkdir(mode=0o700)
g=['git','--git-dir',str(b/'objects.git')];env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}
def go(*args):return subprocess.check_output(g+list(args),env=env)
def enc(o):return (json.dumps(o,sort_keys=True,separators=(',',':'))+'\n').encode()
def put(path,obj):path.open('xb').write(enc(obj))
root='494689d10dde0883f9140b9ed6c42f1c97833fac';assert go('rev-parse',root+'^{tree}').decode().strip()=='33e293f02f9cceb339ffeb8aea77832d1cd924f5'
pre={h:set(data) for h,data in json.loads((b/'GIT-CHANGE-FEASIBILITY.json').read_bytes())['commits_with_typed_edits']}
heads=go('rev-list','--first-parent','--max-count=1000',root).decode().splitlines();assert len(heads)==1000
private={};anchors={};missing={};present={}
for h in reversed(heads):
 if h not in pre:continue
 ps=go('rev-list','--parents','-n','1',h).decode().split()[1:];a=ps[0];files=[]
 raw=go('diff-tree','--no-commit-id','--raw','--no-abbrev','--no-renames','-r','-z',a,h,'--','codex-rs').split(b'\0')[:-1]
 for meta,name in zip(raw[::2],raw[1::2]):
  m1,m2,old,new,status=meta.split();f=name.decode();v=f.split('/')
  if status not in (b'A',b'M') or len(v)<4 or not v[1].startswith('hepta-') or v[2]!='src' or not f.endswith('.rs') or 'test' in f:continue
  files.append((hashlib.sha256(b'hepta.git.cochange.anchor.v1|'+h.encode()+b'|'+name).digest(),f,v[1],new.decode()))
 cc={x[2] for x in files};assert cc==pre[h] and files
 _,path,crate,oid=min(files);i='evt-'+str(len(private)).zfill(4)
 private[i]=dict(commit=h,parent=a,merge=len(ps)>1,anchor_path=path,anchor_crate=crate,anchor_oid=oid,co_changed=sorted(cc-{crate}),y=int(len(cc)>1),eligible_files=len(files))
 anchors[i]=dict(oid=oid,crate=crate)
 if oid in present or oid in missing:continue
 r=subprocess.run(g+['cat-file','blob',oid],env=env,capture_output=True)
 if r.returncode:missing[oid]=dict(path=path,ref=h);continue
 data=r.stdout;assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==oid
 (p/'source-blobs'/oid).open('xb').write(data);present[oid]=len(data)
assert len(private)==369 and sum(r['y'] for r in private.values())==115
put(p/'owner'/'ALL-TARGETS.json',private);put(p/'ANCHOR-KEYS.json',anchors);put(p/'MISSING-ANCHOR-BLOBS.json',missing)
keys=list(private);n=len(keys);cut={}
for part,ks in (('train',keys[:3*n//5]),('validation',keys[3*n//5:3*n//5+n//5]),('confirm',keys[3*n//5+n//5:])):
 cut[part]=len(ks);put(p/'owner'/(part+'-labels.json'),{k:private[k]['y'] for k in ks})
out=dict(n=n,cut_sizes=cut,positive_total=115,unique_present=len(present),missing_blobs=len(missing),unique_source_oids=len({r['oid'] for r in anchors.values()}),merges=sum(r['merge'] for r in private.values()),public_anchor_queries=hashlib.sha256(enc(anchors)).hexdigest(),private_label_file=hashlib.sha256(enc(private)).hexdigest())
put(p/'PANEL-INDEX.json',out);print(json.dumps(out))
