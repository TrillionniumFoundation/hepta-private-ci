"""Only the unused suffix of the previously sealed public object set."""
from pathlib import Path
from collections import defaultdict,Counter
from urllib.parse import quote
import argparse
import sys
import json

HOME=Path(__file__).resolve().parent
DEV=HOME.parent/'causal_regret_20261229'
sys.path.insert(0,str(DEV))
from stream import CROSS,PREVIOUS,verify_data,load,check,save,sha,ARMS
from selection import select,OWNER,HOLD,prior_records,masked,unpack,pack,similarity,cached
from history import support
from cohort import request,verified
sys.path[:0]=[str(DEV),str(CROSS)]
from retrieve import tree


def inventory():
    first=select()
    check(first==load(CROSS/'selection.json'),'old panel')
    trees=load(CROSS/'trees.json')
    earlier=[item for a in load(CROSS/'older.json').values() for item in a]
    names={item[0] for item in earlier}
    ids={item[1] for item in earlier}
    used=[item for repo in ARMS for item in first[repo]['files']]
    old={r[1] for r in used}
    owners=defaultdict(set)
    for repo,t in trees.items():
        for name,blob,n in t['files']:
            owners[blob].add(repo)
    remaining={}
    checked=set()
    for repo,num in zip(ARMS,(27,184),strict=True):
        m=trees[repo]
        check(m['visibility']=='public' and repo!=HOLD,'restricted')
        seen={}
        for item in m['files']:
            name,blob,n=item
            if n>65536 and name not in names and blob not in ids and owners[blob]=={repo}:
                seen.setdefault(blob,item)
        check(sorted(seen[x] for x in sorted(seen)[:64])==first[repo]['files'],'partition')
        rows=sorted(seen[h] for h in sorted(seen)[64:])
        unique={x[1] for x in rows}
        check(len(unique)==len(rows)==num and not unique & (checked|old),'new objects')
        check(not {x[0] for x in rows} & {x[0] for x in used},'previous path')
        checked.update(unique)
        remaining[repo]=dict(commit=m['commit'],branch=m['branch'],files=rows,bytes=sum(x[2] for x in rows))
    check(sum(r['bytes'] for r in remaining.values())==32196866,'cache budget')
    return remaining


def verify():
    verify_data()
    for root,seal in ((HOME,'FREEZE.sha256'),(DEV,'RESULTS.sha256')):
        for row in (root/seal).read_text().splitlines():
            want,path=row.split('  ',1)
            check(want==sha(root/path),'artifact '+path)
    check(load(HOME/'selection.json')==inventory(),'selection')


def download(dest):
    verify()
    dest.mkdir(exist_ok=True)
    for repo,v in inventory().items():
        record=load(CROSS/'trees.json')[repo]
        api=f'https://api.github.com/repos/{OWNER}/{repo}'
        check(json.loads(request(api))['visibility']=='public','visibility')
        top=json.loads(request(api+'/git/trees/'+v['commit']))['tree']
        subtree=next(r for r in top if r['path']==record['prefix'])
        check(subtree['sha']==record['tree'] and
              tree(api,record['tree'],record['prefix'])==record['files'],'directory')
        for name,oid,n in v['files']:
            target=dest/(oid+'.hepta')
            if not target.is_file():
                raw=request(f'https://raw.githubusercontent.com/{OWNER}/{repo}/{v["commit"]}/{quote(name)}')
                with target.open('xb') as f:
                    f.write(raw)
            verified(dest,name,oid,n)


def extract(cache,dest):
    verify()
    dest.mkdir(exist_ok=False)
    for repo,data in inventory().items():
        panel={}
        features=[]
        for name,blob,n in data['files']:
            rows,x=cached(cache,name,blob,n)
            panel[name]=rows
            features.extend(x)
        save(dest/(repo+'.json'),panel)
        pack(dest/(repo+'.npz'),features)
        print(repo,len(panel),len(features),flush=True)


def stream(path,repo):
    panel=load(path/(repo+'.json'))
    check(list(panel)==[r[0] for r in inventory()[repo]['files']],'target order')
    usable={k:r for k,r in panel.items() if r}
    yield from zip(usable,unpack(path/(repo+'.npz'),usable),strict=True)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--download',type=Path)
    arg.add_argument('--extract',type=Path,nargs=2,metavar=('CACHE','DATA'))
    opts=arg.parse_args()
    if opts.download:
        download(opts.download)
    if opts.extract:
        extract(*opts.extract)
    if not opts.download and not opts.extract:
        save(HOME/'selection.json',inventory())
