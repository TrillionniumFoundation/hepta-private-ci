"""Optional download of public inert inputs from GitHub to an external cache."""
from gate import ROOT,PREVIOUS,check
from pathlib import Path
from urllib.parse import quote
import argparse
import json
import hashlib
from public_sources import request,inventory


def get(folder,prior):
    folder.mkdir(exist_ok=True)
    prior.mkdir(exist_ok=True)
    groups=json.loads((ROOT/'sources.json').read_bytes())
    old=json.loads((PREVIOUS/'sources.json').read_bytes())['cohorts']
    previous={g:inventory(prior,g,v['commit']) for g,v in old.items()}
    seen=set(h for files in previous.values() for _,h,_ in files)
    earlier=set(v for group in ('train','select') for row in previous[group] for v in row[:2])
    for group in ('causal_language_20261229','causal_context_20261229'):
        records=json.loads((ROOT.parent/group/'sources.json').read_bytes())
        for name,(blob,_) in records['blobs'].items():
            earlier.update(['examples/hia_bootstrap/'+name+'.hepta',blob])
    record=groups['runtime']
    runtime='TrillionniumFoundation/hepta-runtime'
    check(record['repo']==runtime,'public runtime only')
    tree=folder/'native-tree.json'
    if not tree.exists():
        def query(ref,deep=False):
            url=f'https://api.github.com/repos/{runtime}/git/trees/{ref}'
            r=json.loads(request(url+('?recursive=1' if deep else '')))
            check(not r.get('truncated',False),'incomplete tree')
            return r['tree']
        node=next(p for p in query(record['commit']) if p['path']=='hia')
        native=[['hia/'+z['path'],z['sha'],z['size']] for z in query(node['sha'],True)
                if z['path'].startswith('native/') and z['path'].endswith('.hepta')]
        with tree.open('x') as f:
            json.dump(native,f)
    native=json.loads(tree.read_bytes())
    check([a for a in native if a[2]<=65536 and a[1] not in seen]==record['files'],'runtime')
    check(groups['small']['repo']=='TrillionniumFoundation/Hepta','public examples only')
    check([r for r in previous['test'] if r[2]<8192 and r[0] not in earlier
          and r[1] not in earlier]==groups['small']['files'],'small')
    for key,info in groups.items():
        for name,blob,n in info['files']:
            dest=folder/(blob+'.hepta')
            if dest.is_file():
                data=dest.read_bytes()
            else:
                data=request(f'https://raw.githubusercontent.com/{info["repo"]}/{info["commit"]}/{quote(name)}')
            check(len(data)==n and hashlib.sha1(b'blob '+str(n).encode()+b'\0'+data).hexdigest()==blob,
                  name)
            if not dest.is_file():
                with dest.open('xb') as f:
                    f.write(data)
        print(key,len(info['files']))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('previous_cache',type=Path)
    args=ap.parse_args()
    get(args.folder,args.previous_cache)
