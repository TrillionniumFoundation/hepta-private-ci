"""Download selected public inert texts only. Optional proof of Git tree membership."""
from pathlib import Path
from urllib.parse import quote
import argparse
import json
from selection import HERE,OWNER,ARMS,select,check,load
from cohort import request,verified


def tree(api,sha,path):
    def query(ref,deep):
        tail='?recursive=1' if deep else ''
        r=json.loads(request(api+'/git/trees/'+ref+tail))
        check(r['sha']==ref,'tree SHA')
        return r
    response=query(sha,True)
    flat=bool(response.get('truncated'))
    if flat:
        response=query(sha,False)
        check(not response.get('truncated'),'tree')
    out=[]
    for entry in response['tree']:
        name=path+'/'+entry['path']
        if entry['type']=='blob' and name.endswith('.hepta'):
            out.append([name,entry['sha'],entry['size']])
        if flat and entry['type']=='tree':
            out.extend(tree(api,entry['sha'],name))
    return sorted(out)


def fetch(dest):
    dest.mkdir(exist_ok=True)
    groups=select()
    check(groups==load(HERE/'selection.json'),'selection')
    manifest=load(HERE/'trees.json')
    for repo in ARMS:
        rec=manifest[repo]
        api=f'https://api.github.com/repos/{OWNER}/{repo}'
        check(json.loads(request(api))['visibility']=='public','public only')
        root=json.loads(request(api+'/git/trees/'+rec['commit']))
        entry=next(x for x in root['tree'] if x['path']==rec['prefix'])
        check(entry['sha']==rec['tree'] and tree(api,rec['tree'],rec['prefix'])==rec['files'],'directory')
        for name,b,n in groups[repo]['files']:
            path=dest/(b+'.hepta')
            if not path.is_file():
                url=f'https://raw.githubusercontent.com/{OWNER}/{repo}/{rec["commit"]}/{quote(name)}'
                raw=request(url)
                with path.open('xb') as f:
                    f.write(raw)
            verified(dest,name,b,n)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    fetch(p.parse_args().cache)
