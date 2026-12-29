"""Optional public source reproduction. No authentication, no source execution."""
from corpus import META,COHORTS,LANG,CTX,check
from urllib.request import Request,urlopen
from urllib.parse import quote
import argparse
from pathlib import Path
import json
import hashlib

REPO='TrillionniumFoundation/Hepta'


def request(url):
    with urlopen(Request(url,headers={'User-Agent':'public-hia-replay/1'}),timeout=90) as r:
        return r.read()


def inventory(path,group,commit):
    archive=path/(group+'-tree.json')
    if not archive.is_file():
        url=f'https://api.github.com/repos/{REPO}/git/trees/{commit}?recursive=1'
        obj=json.loads(request(url))
        check(not obj.get('truncated',False),'incomplete tree')
        files=[[z['path'],z['sha'],z['size']] for z in obj['tree'] if z['path'].endswith('.hepta')]
        with archive.open('x') as f:
            json.dump(files,f,separators=(',',':'))
            f.write('\n')
    return json.loads(archive.read_bytes())


def check_and_fetch(path):
    check(META['repository']==REPO,'public repo only')
    blocked=set()
    for folder in (LANG,CTX):
        for name,(blob,n) in json.loads((folder/'sources.json').read_bytes())['blobs'].items():
            blocked.add('examples/hia_bootstrap/'+name+'.hepta')
            blocked.add(blob)
    for group in COHORTS:
        rec=META['cohorts'][group]
        tree=inventory(path,group,rec['commit'])
        expected=[z for z in tree if z[0] not in blocked and z[1] not in blocked and
                  z[0].startswith(('benchmarks/','experiments/','examples/','hepta/'))
                  and 8192<=z[2]<=147456]
        check(expected==rec['files'],'tree selection '+group)
        for name,blob,n in tree:
            blocked.update([name,blob])
        for name,blob,n in expected:
            dest=path/(blob+'.hepta')
            if dest.is_file():
                data=dest.read_bytes()
            else:
                url=f'https://raw.githubusercontent.com/{REPO}/{rec["commit"]}/{quote(name)}'
                data=request(url)
            identity=hashlib.sha1(b'blob '+str(n).encode()+b'\0'+data).hexdigest()
            check(identity==blob and len(data)==n,'blob '+name)
            if not dest.is_file():
                with dest.open('xb') as f:
                    f.write(data)
        print(group,len(tree),len(expected))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    args=ap.parse_args()
    args.cache.mkdir(exist_ok=True)
    check_and_fetch(args.cache)
