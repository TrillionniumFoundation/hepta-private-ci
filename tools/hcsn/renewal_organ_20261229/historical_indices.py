"""Cross-check older branch/tree censuses against the current pinned identities."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json
import gzip
import argparse
import re
import subprocess
import artifact_census as raw

BASE=Path(__file__).parent
OLD='7c6385ffbb88e33cc61df084b984adaf329aea7e'
TEXT='380dfcca9a68759e64213ab48ce2866d51a7146d'
EARLY={'20261227':'3b4e798157db65d9a6027c5a75af1660a93f9c9c',
       '20261228':'a5ec1b015a63822619dd2b120b462d1caf9273d2'}


def compare_set(rows,lookup):
    paths=Counter()
    seen=set(lookup.values())
    for p,i in rows:
        outcome=('same' if lookup.get(p)==i else 'present_other_name' if i in seen
                 else 'changed' if p in lookup else 'missing')
        paths[outcome]+=1
    return dict(sorted(paths.items()))


def main(cache,manifest,extra,checkout):
    def prior(oid):
        source=cache/oid
        raw.require(raw.identity(source.read_bytes())==oid,'inventory')
        return gzip.open(source,'rt',encoding='utf-8')
    local=json.loads(manifest.read_text())
    named={p:i for p,i,n in local}
    refs=json.loads((BASE/'branch_heads.json').read_text())['heads']
    history={}
    for date,oid in EARLY.items():
        with prior(oid) as f:
            pairs=[line.rstrip().split('\t') for line in f]
        old={k.removeprefix('refs/heads/'):v for v,k in pairs if 'hcsn' in k.lower()}
        history[date]=dict(total=len(pairs),hcsn=len(old),unchanged=sum(refs.get(k)==v for k,v in old.items()),
                     missing=len(set(old)-set(refs)),added=len(set(refs)-set(old)))
    with prior(OLD) as f:
        rows=[json.loads(l) for l in f]
    branch=dict(path_blob_pairs=len(rows),unique_objects=len({t['blob'] for t in rows}),
                distinct_tip_indices=len({i for r in rows for i in r['tip_indices']}))
    matches=[(r['path'],r['blob']) for r in rows if 'hcsn' in r['path'].lower()]
    branch.update(hcsn_pairs=len(matches),under_named_paths_only=compare_set(matches,named))
    with prior(TEXT) as f:
        text=json.load(f)
    tagged={r['path']:r['git_blob'] for r in text if 'hcsn' in r['topics']}
    outside={k:v for k,v in tagged.items() if 'hcsn' not in k.lower()}
    if checkout:
        tree=subprocess.check_output(['git','-C',str(checkout),'ls-tree','-rlz',raw.PIN])
        fields={}
        for item in tree.split(b'\0'):
            if not item:
                continue
            meta,k=item.split(b'\t',1)
            path=k.decode()
            _,kind,oid,n=meta.decode().split()
            if path in outside and kind=='blob':
                fields[path]=(oid,int(n))
        table=[[p,*fields[p]] for p in outside if p in fields]
        with extra.open('x') as f:
            json.dump(table,f)
        for _,oid,n in table:
            path=cache/oid
            if not path.exists():
                with path.open('xb') as f:
                    f.write(subprocess.check_output(['git','-C',str(checkout),'cat-file','blob',oid]))
    other=json.loads(extra.read_text())
    raw.require(set(r[0] for r in other)==set(outside),'outside inventory')
    entries=[]
    for path,oid,n in sorted(other):
        b=(cache/oid).read_bytes()
        raw.require(len(b)==n and raw.identity(b)==oid,'extra blob')
        txt=b.decode('utf8')
        hits=len(re.findall('hcsn',txt,flags=re.I))
        entries.append((path,oid,n,hits))
    links=Counter()
    for path,oid,n,hits in entries:
        if hits:
            links[path.split('/')[0]]+=1
    audit=dict(tagged_paths=len(tagged),old_text_paths=len(text),outside_paths=len(other),
               outside_same_sha=sum(outside[p]==i for p,i,n in other),
               outside_with_literal=sum(hits>0 for p,i,n,hits in entries),
               outside_unique=len({i for p,i,n in other}),
               outside_additional_unique=len({i for p,i,n in other}-set(named.values())),
               outside_bytes_by_path=sum(n for _,_,n in other),by_root=dict(sorted(links.items())),
               verified_extra_index=sha256(json.dumps(entries,separators=(',',':')).encode()).hexdigest())
    return dict(base=raw.PIN,script=sha256(Path(__file__).read_bytes()).hexdigest(),earlier_heads=history,
        earlier_branch_pairs=branch,extra=audit,
        scope='Old branch evidence is an index only. Literal matches do not establish scientific relevance.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('extra',type=Path)
    p.add_argument('result',type=Path)
    p.add_argument('--checkout',type=Path)
    a=p.parse_args()
    result=main(a.cache,a.manifest,a.extra,a.checkout)
    with a.result.open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print(result)
