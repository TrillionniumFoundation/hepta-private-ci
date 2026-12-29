"""Offline #91 declaration and target projection. Never read build output in this stage."""
from pathlib import Path
import argparse,collections,hashlib,json,os,re,subprocess as sp,tomllib
D=Path(__file__).resolve().parent
spec=json.loads((D/'sources.json').read_bytes())
def need(x,m):
    if not x:raise ValueError(m)
def sha(data):return hashlib.sha256(data).hexdigest()
def filehash(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()
def digest(x):return sha(json.dumps(x,sort_keys=True,separators=(',',':')).encode())
def manifest(root):
    ws=root/'trillionnium'
    md=tomllib.loads((ws/'Cargo.toml').read_text())['workspace']
    out={}
    for p in md['members']:
        f=ws/p/'Cargo.toml';obj=tomllib.loads(f.read_text())
        out[obj['package']['name']]=dict(manifest_sha256=filehash(f),features=obj.get('features',{}))
    need(len(out)==len(md['members'])==26 and md['metadata']['trnm']['production_consensus_activation'] is False,'26 packages, no activation')
    return out

def git(t,b):
 return hashlib.sha1(f"{t} {len(b)}\0".encode()+b).digest()
def tree(d):
 def entry(k):
  v=d[k]
  mode,h=('40000',tree(v)) if isinstance(v,dict) else v
  return mode.encode()+b" "+k+b"\0"+h
 return git('tree',b''.join(entry(k) for k in sorted(d,key=lambda s:s+b'/' if isinstance(d[s],dict) else s)))
def index(root):
 data=sp.check_output(['git','--no-optional-locks','ls-files','--stage','-z'],cwd=root)
 out={}
 for row in data.rstrip(b'\0').split(b'\0'):
  index,name=row.split(b'\t',1); mode,oid,stage=index.split();d=out;pieces=name.split(b'/')
  if stage!=b'0':raise ValueError(name)
  for k in pieces[:-1]:d=d.setdefault(k,{})
  d[pieces[-1]]=(mode.decode(),bytes.fromhex(oid.decode()))
 return out
def resolve(x,path):
 for k in path.split('/'): x=x[k.encode()]
 return x


def remove_leaf(d,parts):
    if len(parts)==1:del d[parts[0]]
    else:
        child=d[parts[0]];remove_leaf(child,parts[1:])
        if not child:del d[parts[0]]
def identity(root):
    ix=index(root)
    sp.run(['git','--no-optional-locks','diff','--quiet','--no-ext-diff'],cwd=root,check=True)
    def exact(n):need(tree(ix).hex()==spec['commits'][str(n)]['tree'],('source tree',n))
    exact(91)
    route=spec['changes89to90'][2][0]
    inputs={}
    for path,state,added,deleted in spec['changes89to91'][2]:
        b=(root/path).read_bytes();oid=git('blob',b).hex()
        need(oid==resolve(ix,path)[1].hex() and deleted==0,'change '+path)
        if state=='added':need(len(b.splitlines())==added,'new body')
        else:
            need(state=='modified' and path==route and oid==spec['changed_test_blob'],'one modification')
            need(git('blob',b''.join(b.splitlines(keepends=True)[:-added])).hex()==spec['sources'][path],'append only')
        inputs[path]=dict(blob=oid,sha256=sha(b),bytes=len(b))
    for path,_,_,_ in spec['changes90to91'][2]:remove_leaf(ix,path.encode().split(b'/'))
    exact(90)
    parent,tail=route.rsplit('/',1)
    resolve(ix,parent)[tail.encode()]=(resolve(ix,route)[0],bytes.fromhex(spec['sources'][route]))
    exact(89)
    for path,h in spec['sources'].items():
        need(resolve(ix,path)[1].hex()==h,path)
        if path!=route:need(git('blob',(root/path).read_bytes()).hex()==h,path)
    b=bytes.fromhex((root/spec['changes90to91'][2][1][0]).read_text().strip())
    need(len(b)==172 and sha(b)=='fda498db4b4a3683ff5df5116f1302b863bf8d8c6a6a1afd3b3b52c002a3ffc2','fixture bytes')
    return inputs
def projects(rows,mode):
    matrix=[]
    tests={pkg for pkg,k,n,*_ in rows if k=='test'}
    for pkg,k,n,rel,test,req in rows:
        if mode in ('tests','check') and test:matrix.append([pkg,k,n,'test'])
        if k in ('lib','custom-build') or k=='bin' and (mode!='tests'or pkg in tests) or k=='example' and mode!='build':
            matrix.append([pkg,k,n,'other'])
    return sorted(matrix)
def project(root):
    root=root.resolve()
    bindings=identity(root)
    baseline=spec['reference85']
    declarations=manifest(root)
    need(digest(declarations)==baseline['manifest_digest'],'26 original package declarations')
    need(filehash(root/'trillionnium/Cargo.toml')==baseline['workspace_sha256']and filehash(root/'trillionnium/Cargo.lock')==baseline['lock'],'workspace and lock')
    flags={p:sorted(v['features'])for p,v in declarations.items()if v['features']}
    need(flags==baseline['feature_profile'],'unchanged all-features')
    raw=sp.check_output(['cargo','metadata','--format-version','1','--no-deps','--locked','--offline','--all-features',
       '--manifest-path','trillionnium/Cargo.toml'],cwd=root,env={**os.environ,'CARGO_NET_OFFLINE':'true','RUSTUP_OFFLINE':'1'},timeout=60)
    md=json.loads(raw); ix=index(root)
    items=[]
    need({p['name']for p in md['packages']}==set(declarations),'membership')
    for p in md['packages']:
        name=p['name']
        need(p['features']==declarations[name]['features'],'declared metadata')
        for x in p['targets']:
            kind,=x['kind'];f=Path(x['src_path']);rel=str(f.relative_to(root))
            need(resolve(ix,rel)[1]==git('blob',f.read_bytes()),'source of '+rel)
            items.append([name,kind,x['name'],rel,bool(x['test']),x.get('required-features',[])])
    items.sort()
    combos=[v[:3]for v in items]
    need(len(combos)==len(set(map(tuple,combos)))==468,'target triples')
    new=['trnm-data-availability','test','safetensors_080']
    full=[x[:3]for x in items if x[4]]
    bare=[x[:3]for x in items if x[4] and not x[5]]
    need(len(full)==389 and len(bare)==387 and new in full and new in bare,'tests projected')
    need(digest([r for r in full if r!=new])==baseline['test_target_sha256'],'old 388 triples')
    modes={}
    for m in ('check','build','tests'):
        projected=projects(items,m)
        modes[m]=dict(rows=len(projected),expected_sha256=digest(projected),profile_test=sum(r[3]=='test'for r in projected))
    prior=[r for r in projects(items,'tests')if r[:3]!=new]
    need(len(prior)==502 and digest(prior)==baseline['target_projection_sha256'],'old complete projection')
    where={tuple(r[:3]):r[3] for r in items}
    for label,p,t,case,ignored in spec['selectors']:
        src=(root/where[p,'test',t]).read_text()
        found=re.search(r'(?m)^#\[test\]\n(#\[ignore[^\n]*\]\n)?fn '+re.escape(case)+r'\(\)',src)
        need(found and bool(found[1])==ignored,('registered selector',label))
    return dict(sha=spec['commits']['91']['sha'],tree=spec['commits']['91']['tree'],identity='tracked index and bytes',
      input_changes=bindings,members=declarations,workspace_sha256=baseline['workspace_sha256'],lock=baseline['lock'],
      full_test_sha256=digest(full),full_test_count=len(full),default_test_count=len(bare),new_triple=new,
      registered=len(spec['selectors']),expected=modes,all_targets=items,executed_by_projection=0,
      sources_sha256=filehash(D/'sources.json'),production_activation=False,transferred_results=0)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--src',type=Path,required=True)
    ap.add_argument('--check',type=Path)
    args=ap.parse_args()
    data=(json.dumps(project(args.src),sort_keys=True,indent=1)+'\n').encode()
    if args.check:need(args.check.read_bytes()==data,'match retained declaration');print('PASS',sha(data))
    else:print(data.decode(),end='')
