"""Re-read one immutable main archive, its Git tree, and the current advertised refs."""
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request

REPO = 'TrillionniumFoundation/hepta-private-ci'
MAIN = '67303c23bf170fc0d9193865455efd0d262e9e1b'
def download(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'hcsn-scientific-recheck'}),timeout=180)
def main():
    with download('https://api.github.com/repos/'+REPO+'/git/trees/'+MAIN+'?recursive=1') as stream:
        tree=json.load(stream)
    assert tree['truncated'] is False
    paths={r['path']:r for r in tree['tree'] if r['type']=='blob'}
    seen=set()
    unique={}
    matches=[]
    term=re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk',re.I)
    with download('https://codeload.github.com/'+REPO+'/tar.gz/'+MAIN) as raw:
        with tarfile.open(fileobj=raw,mode='r|gz') as archive:
            for member in archive:
                if member.isdir(): continue
                name=member.name.partition('/')[2]
                if name not in paths or name in seen: raise ValueError(name)
                if member.issym():
                    data=os.fsencode(member.linkname)
                elif member.isfile():
                    data=archive.extractfile(member).read()
                else: raise ValueError((name,member.type))
                oid=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
                assert oid==paths[name]['sha'] and len(data)==paths[name]['size'],name
                unique[oid]=(len(data),hashlib.sha256(data).hexdigest())
                seen.add(name)
                if b'\0' not in data and term.search(data): matches.append(name)
    if set(paths)!=seen: raise RuntimeError(sorted(set(paths)-seen)[:25])
    ident=hashlib.sha256(''.join('%s\t%s\t%s\n'%(oid,*unique[oid]) for oid in sorted(unique)).encode()).hexdigest()
    refs=subprocess.run(['git','ls-remote','https://github.com/'+REPO+'.git'],capture_output=True,check=True,timeout=180).stdout
    pairs=[s.decode().split('\t') for s in refs.splitlines()]
    count=collections.Counter()
    for oid,name in pairs:
        if name.endswith('^{}'): count['peeled']+=1
        elif name.startswith('refs/heads/'): count['branches']+=1
        elif name.startswith('refs/tags/'): count['tags']+=1
        elif name.startswith('refs/pull/'): count['pr_'+name.split('/')[-1]]+=1
        else: count['other']+=1
    now=datetime.datetime.now(datetime.timezone.utc).isoformat()
    print(json.dumps(dict(utc=now,main=MAIN,advertised_main=next(oid for oid,name in pairs if name=='refs/heads/main'),
                          paths=len(seen),distinct_blobs=len(unique),distinct_bytes=sum(a for a,_ in unique.values()),
                          sorted_oid_size_sha256_ledger_sha256=ident,marker_paths=sorted(matches),ref_counts=count,
                          advertisement_lines=len(pairs),advertisement_sha256=hashlib.sha256(refs).hexdigest()),sort_keys=True))
if __name__=='__main__': main()
