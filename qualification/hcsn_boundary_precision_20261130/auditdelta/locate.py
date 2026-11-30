"""Find a verifiable commit and path for each newly reachable HCSN text."""
import argparse
import json
from pathlib import Path
import subprocess

def main():
    p=argparse.ArgumentParser();p.add_argument('mirror');p.add_argument('output',type=Path)
    a=p.parse_args()
    data=lambda f:json.loads((a.output/f).read_text())
    kinds=data('delta-metadata.json'); bodies=data('delta-blobs.json')
    delta=data('delta-objects.json')
    targets={oid for oid in delta['blobs']['added'] if bodies[oid][3]}
    commits=sorted(oid for oid in delta['meta']['added'] if kinds[oid][0]=='commit')
    primary='f400d2384831a3fb704fb0c2cff0e8a6175e00e4'
    if primary in commits:
        commits.remove(primary)
        commits.insert(0,primary)
    located={}
    for commit in commits:
        if len(located)==len(targets):break
        body=subprocess.check_output(['git','--no-lazy-fetch','-C',a.mirror,'ls-tree','-rz',commit])
        for line in body.rstrip(b'\0').split(b'\0'):
            info,path=line.split(b'\t',1); oid=info.split()[-1].decode()
            if oid in targets and oid not in located:
                located[oid]=dict(commit=commit,path=path.decode('utf8'),blob_sha256=bodies[oid][1])
    if set(located)!=targets:raise ValueError(f'unmapped {targets-set(located)}')
    (a.output/'new-marker-paths.json').write_text(json.dumps(located,sort_keys=True,indent=2)+'\n')
    print(len(located),len(targets),sum(r['commit']==primary for r in located.values()))
if __name__=='__main__':main()
