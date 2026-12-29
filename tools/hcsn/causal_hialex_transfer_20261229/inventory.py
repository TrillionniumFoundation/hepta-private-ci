"""Metadata-only cross-repository assignment. Does not access candidate contents."""
import hashlib,json
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
HISTORY=HERE.parent/'causal_crosshia_20261229'
LATER=HERE.parent/'causal_regret_test_20261229'
LEX=HERE.parent/'causal_hialex_20261229'
CROSS=HERE.parent/'causal_crosslex_20261229'
GROUPS=('HeptaBao','HeptaKernel')
OWNER='TrillionniumFoundation'
WIDTH=385
WINDOWS=16


def need(ok,why):
    if not ok:raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def offsets(blob,n):
    slots=range(0,n-WIDTH+1,WIDTH)
    ranked=sorted(slots,key=lambda k:sha(f'hepta-hialex-transfer-v1/{blob}/{k}'.encode('ascii')))
    need(len(ranked)>=WINDOWS,'insufficient windows')
    return ranked[:WINDOWS]


def select():
    earlier=[row for group in load(HISTORY/'older.json').values() for row in group]
    prior_sha={row[1] for row in earlier}
    prior_name={row[0] for row in earlier}
    need((len(prior_sha),len(prior_name))==(928,870),'prior coverage')
    for path in (HISTORY/'selection.json',LATER/'selection.json'):
        selections=load(path)
        for item in selections.values():
            for p,oid,n in item['files']:
                prior_sha.add(oid)
                prior_name.add(p)
    for row in load(CROSS/'INPUTS.json')['development']:
        prior_sha.add(row['blob'])
        prior_name.add('examples/hia_bootstrap/'+row['file'])
    known=load(HERE.parent/'causal_language_20261229'/'sources.json')
    prior_sha.update(v[0] for v in known['blobs'].values())
    trees=load(HISTORY/'trees.json')
    owners=defaultdict(set)
    for repo,tree in trees.items():
        need(tree['visibility']=='public','public inventory')
        for path,oid,n in tree['files']:
            owners[oid].add(repo)
    rows={}
    for repo in GROUPS:
        entry=trees[repo]
        pool={}
        candidates=0
        for path,oid,n in entry['files']:
            need(path.startswith(entry['prefix']+'/') and path.endswith('.hepta') and '..' not in path,
                 'public path')
            if not (n>65536 if repo=='HeptaBao' else 49152<n<=65536):continue
            candidates+=1
            if oid in prior_sha or path in prior_name or len(owners[oid])>1 or oid in pool:continue
            pool[oid]=dict(path=path,blob=oid,bytes=n,positions=offsets(oid,n))
        files=sorted(pool.values(),key=lambda r:r['path'])
        rows[repo]=dict(repo=OWNER+'/'+repo,commit=entry['commit'],tree=entry['tree'],
                        prefix=entry['prefix'],metadata_count=candidates,
                        bytes=sum(r['bytes'] for r in files),files=files)
    return dict(known_blobs=len(prior_sha),known_paths=len(prior_name),windows_per_file=WINDOWS,groups=rows)


if __name__=='__main__':
    print(json.dumps(select(),indent=2))
