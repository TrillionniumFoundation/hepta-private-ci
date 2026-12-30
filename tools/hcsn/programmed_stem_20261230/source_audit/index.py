"""Rebuild 725 pinned subtrees independently, with no blob checkout."""
from pathlib import Path
import sys,csv,os,json,hashlib,subprocess,re
from packs import REPO
HERE=Path(__file__).resolve().parent
SOURCE=re.compile(r'\.(py|rs|hepta|hia|kt|kts|toml|cs|c|h|cpp|hpp|go|js|ts|swift|java|sh|ps1|r|dart|mm|scala|cmake|cu|proto|s|mjs|rb)$',re.I)
TEXT=re.compile(r'\.(md|mdx|rst|log|json|jsonl|csv|tsv|txt|lock|stdout|stderr|yaml|yml|html|htm|patch|svg|xml|ipynb|jsonl|css|dot|ini|spec|tex)$',re.I)
ENV={'PATH':'/usr/bin:/bin','HOME':str(Path.cwd()),'LC_ALL':'C','GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0','GIT_PROTOCOL_FROM_USER':'0','GIT_ALLOW_PROTOCOL':'https','GIT_CONFIG_GLOBAL':os.devnull}
def check(x):
    if not x:raise ValueError('identity or count mismatch')
def digest(b):return hashlib.sha256(b).hexdigest()
def git(root,args,data=b''):
    return subprocess.run(['git',*args],env=ENV,cwd=root,input=data,capture_output=True,timeout=300,check=True).stdout
def build(root,output):
    if not root.exists():
        git(Path.cwd(),['init','--bare','-q',str(root.resolve())])
    check(not root.is_symlink() and root.is_dir())
    index=HERE.parent/'history_audit'/'CHILDREN.tsv'
    check(digest(index.read_bytes())=='cbdd2402aa0c8b68d29c03ada2b3191608d2dc647f522f87a1d9dab9d7062b69')
    rows=[r for r in csv.DictReader(index.open(encoding='utf8'),delimiter='\t',quoting=csv.QUOTE_NONE) if r['type']=='tree']
    keys=[r['object'] for r in rows]
    check(len(rows)==len(set(keys))==725)
    cmd=['-c','protocol.version=2','fetch','--filter=blob:none','--no-tags','--no-write-fetch-head',
         '--no-auto-maintenance','--no-recurse-submodules','--stdin',REPO]
    for start in range(0,len(keys),100):
        subset=keys[start:start+100]
        git(root,cmd,(''.join(x+'\n' for x in subset)).encode())
        print('fetched up to',start+len(subset),file=sys.stderr,flush=True)
    groups={}
    entries=blobs=0
    for r in rows:
        k=r['object']
        b=git(root,['cat-file','tree',k])
        check(hashlib.sha1(b'tree '+str(len(b)).encode()+b'\0'+b).hexdigest()==k)
        children=git(root,['ls-tree','-rtz',k]).split(b'\0')[:-1]
        check(len(children)==int(r['recursive_entries']))
        entries+=len(children)
        for line in children:
            meta,path=line.split(b'\t',1)
            mode,kind,oid=meta.decode('ascii').split()
            if kind=='tree':continue
            check(kind=='blob')
            blobs+=1
            path=path.decode()
            cls=0 if SOURCE.search(path) else 1 if TEXT.search(path) else 2
            groups.setdefault(oid,cls)
    check((entries,blobs,len(groups))==(183608,162733,46476))
    sizes=b''.join((HERE/f'SIZE_{i}.txt').read_bytes() for i in range(7)).splitlines()
    bins=[[],[],[]]
    for key,line in zip(sorted(groups),sizes,strict=True):
        size,g=map(int,line.split())
        check(g==groups[key])
        bins[g].append(f'{key}\t{size}\t{g}\n'.encode())
    output.mkdir(exist_ok=True)
    receipts={}
    for name,parts in zip(('SOURCE','DATA','OTHER'),bins):
        b=b''.join(parts)
        p=output/(name+'.tsv')
        if p.exists():check(p.read_bytes()==b)
        else:
            with p.open('xb') as f:f.write(b)
        receipts[name]=dict(items=len(parts),digest=digest(b))
    return dict(entries=entries,blobs=blobs,unique=len(groups),trees=len(rows),groups=receipts)
if __name__=='__main__':print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
