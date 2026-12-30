"""Align archived tree metadata by exact tip, then add direct tree comparisons."""
from pathlib import Path
from hashlib import sha256
import argparse
import gzip
import json
import re
import subprocess
from collections import Counter
from artifact_census import PIN,identity,require

HERE=Path(__file__).parent
AUDIT='80d6cd811434efb333cee92a027ae5cd053f6094'
INDEX='7c6385ffbb88e33cc61df084b984adaf329aea7e'
MAIN='41e74bb8d91fd141a7f46301d84de165810a85354e15c31b8f5fe9c046199ad5'
EXACT=re.compile('hcsn',re.I)
RULE=re.compile('hcsn|rrsnn|rollover|continuous[-_]?spik|hepta-neuron|hepta-ndu|wsp',re.I)


def collect(checkout,commit):
    data=subprocess.check_output(['git','-C',str(checkout),'ls-tree','-rlz',commit])
    rows=[]
    for r in data.split(b'\0'):
        if not r:
            continue
        meta,path=r.split(b'\t',1)
        _,kind,oid,n=meta.decode('ascii').split()
        if kind=='blob':
            rows.append([path.decode('utf8'),oid,int(n)])
    return rows


def compare(repo,commit,main):
    rows=collect(repo,commit)
    paths={p for p,_,_ in rows}
    tags=[(p,o) for p,o,_ in rows if RULE.search(p)]
    changed=[p for p,o in tags if main.get(p)!=o]
    removed=[p for p in main if RULE.search(p) and p not in paths]
    tree=subprocess.check_output(['git','-C',str(repo),'rev-parse',commit+'^{tree}']).decode().strip()
    return [(p,o) for p,o in tags if EXACT.search(p) and main.get(p)!=o],dict(tree=tree,all=len(rows),tagged=len(tags),exact=sum(bool(EXACT.search(p)) for p,_ in tags),
         tagged_diff=len(changed),exact_diff=sum(bool(EXACT.search(p)) for p in changed),
         tagged_removed=len(removed),exact_removed=sum(bool(EXACT.search(p)) for p in removed))


def audit(cache,manifest,summary,checkout,pairs):
    refs=json.loads((HERE/'branch_heads.json').read_text())['heads']
    wanted=set(refs.values())
    main_rows=json.loads(manifest.read_text()) if manifest else collect(checkout,PIN)
    digest=sha256(json.dumps(sorted(main_rows),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    require(digest==MAIN,'invalid main tree')
    main={p:o for p,o,n in main_rows}
    objects=set(main.values())
    def raw(oid):
        data=(cache/oid).read_bytes()
        require(identity(data)==oid,oid)
        return data
    meta=json.loads(gzip.decompress(raw(AUDIT)))
    index=raw(INDEX)
    require(sha256(index).hexdigest()==meta['content_index_sha256'] and meta['path_rule']==RULE.pattern,
            'archived tree inventory')
    ordered=meta['branches']
    selected={i for i,row in enumerate(ordered) if row['tip'] in wanted}
    require(all(row['tree_review_completed'] for row in ordered),'archived coverage')
    trees_path=HERE/'results/branch_roots.json'
    trees=json.loads(trees_path.read_text())
    require(set(trees)==wanted,'root tree coverage')
    require(all(trees[ordered[i]['tip']]==ordered[i]['tree'] for i in selected),'archived root mismatch')
    changes=set()
    hits=Counter()
    exact=Counter()
    changed=Counter()
    aggregate=Counter()
    old_ids={row['tip'] for row in ordered}
    for line in gzip.decompress(index).splitlines():
        row=json.loads(line)
        ids=row['tip_indices']
        require(len(set(ids))==len(ids),'duplicate tip')
        hits.update(ids)
        keep=selected.intersection(ids)
        if not keep:
            continue
        path,oid=row['path'],row['blob']
        aggregate['distinct_tagged_entries']+=1
        if not EXACT.search(path):
            continue
        exact.update(keep)
        aggregate['exact_entries']+=1
        if main.get(path)!=oid:
            changes.add((path,oid))
            changed.update(keep)
            aggregate['different_exact_entries']+=1
            if oid not in objects:
                aggregate['different_and_blob_absent']+=1
    require(set(hits)==set(range(len(ordered))) and
            all(hits[i]==r['path_rule_blobs'] for i,r in enumerate(ordered)),'tip reconstruction')
    fresh=json.loads(summary.read_text())
    require(set(fresh)==wanted-old_ids,'overlap or missing tip')
    require(all(v['tree']==trees[k] for k,v in fresh.items()),'direct tree identities')
    if pairs:
        direct=json.loads(pairs.read_text())
    else:
        require(checkout,'local Git objects or cached difference lists required')
        direct={}
        for k,v in fresh.items():
            direct[k],observed=compare(checkout,k,main)
            require(all(v[name]==value for name,value in observed.items()),k)
    require(set(direct)==set(fresh),'direct list')
    for k,rows in direct.items():
        require(len(rows)==fresh[k]['exact_diff'] and len({p for p,i in rows})==len(rows),'counts')
        require(all(EXACT.search(p) and main.get(p)!=i for p,i in rows),'identity')
        changes.update((p,i) for p,i in rows)
    union=dict(distinct_path_objects=len(changes),paths=len({p for p,i in changes}),
          objects=len({i for p,i in changes}),objects_absent_from_baseline=len({i for p,i in changes}-objects),
          sorted_pair_sha256=sha256(json.dumps(sorted(changes),separators=(',',':')).encode()).hexdigest())
    statuses={ordered[i]['tip']:dict(all=ordered[i]['all_tracked_blobs'],exact=exact[i],
                 exact_diff=changed[i],source='archived_exact_tip') for i in sorted(selected)}
    for k,v in sorted(fresh.items()):
        statuses[k]=dict(all=v['all'],exact=v['exact'],exact_diff=v['exact_diff'],source='fresh')
    require(set(statuses)==wanted,'coverage')
    def summarize(values):
        return dict(tips=len(values),exact_paths=sum(r['exact'] for r in values),
                    with_exact_delta=sum(r['exact_diff']>0 for r in values),
                    changed_or_added_path_instances=sum(r['exact_diff'] for r in values))
    return dict(script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),snapshot=PIN,
       snapshot_index_sha256=digest,root_ids=sha256(trees_path.read_bytes()).hexdigest(),union=union,
       archived_tree=AUDIT,archived_index=INDEX,
       archived_index_tip_memberships=sum(hits.values()),archive_selected_entries=dict(aggregate),
       direct_sha256=sha256(summary.read_bytes()).hexdigest(),
       inherited=summarize([r for r in statuses.values() if r['source']!='fresh']),
       direct=summarize(list(fresh.values())),combined=summarize(list(statuses.values())),
       scope='Current path/blob identity only. Includes no semantic correctness or diff deletion claims.',
       heads=statuses)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('direct',type=Path)
    p.add_argument('out',type=Path)
    tree=p.add_mutually_exclusive_group(required=True)
    tree.add_argument('--manifest',type=Path)
    tree.add_argument('--checkout',type=Path)
    p.add_argument('--direct-pairs',type=Path)
    a=p.parse_args()
    data=audit(a.cache,a.manifest,a.direct,a.checkout,a.direct_pairs)
    with a.out.open('x') as f:
        json.dump(data,f,indent=2)
        f.write('\n')
    for name in ['archive_selected_entries','inherited','direct','combined']:
        print(name,data[name])
