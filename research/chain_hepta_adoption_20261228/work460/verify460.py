"""Consolidate disjoint observations without deriving permission from a score."""
from pathlib import Path
import json,hashlib,collections,statistics
P=Path(__file__).resolve().parent
def need(v,s):
    if not v:raise ValueError(s)
def read(f):
    p=P.parent/f
    if not p.exists():p=P.parent/'bundle431'/f
    return json.loads(p.read_bytes())
def key(s):return hashlib.sha256(s.encode()).hexdigest()
def tests():
    p=read('work431/source431.json')
    full={(m,u)for _,m,u,t in p['passed']}
    sets=[]
    for path in ['typed_trace/verified421.json','typed_trace/verified424.json','typed_trace/verified448.json']:
        v=read(path)
        if '421' in path:
            lib=read('typed_trace/native421.json')
            seen={('library',key(s))for g in lib['groups'].values()for s in g['test']['passed']}
            tree=v['src']
        elif '424' in path:
            seen={(m,key(s))for m,names in v['selected'].items()for s in names}
            need(v['tree']==tree,'same integration tree')
        else:
            seen={('library',key(s))for names in v['cases'].values()for s in names}
            need(v['source']==tree,'same incremental tree')
        need(seen<=full and all(not seen & t for t in sets),'disjoint subset')
        sets.append(seen)
    rerun=set.union(*sets)
    need([len(x) for x in sets]==[108,6,3] and len(full)==366,'counts')
    return dict(source_tree=tree,archived_only=len(full-rerun),after_format=len(rerun),
        earlier_passes=len(full),unrepeated_by_target=dict(sorted(collections.Counter(m for m,_ in full-rerun).items())))
def delta():
    b=read('work443/heads443.json')
    a=read('work455/binding455.json')['heads']
    commits=[x[1] for x in (b['prior'],b['current'],a)]
    parts=[read('work443/index431.json'),read('work443/paths443.json')['hepta'],read('work455/index452.json')]
    need(all(x['merge']==x['base'] and x['paths']==len(p)for x,p in zip(commits,parts)),'endpoint paths')
    need(all(x['sha']==y['base'] for x,y in zip(commits,commits[1:])),'intervals')
    ci=json.loads((P/'checks460.json').read_bytes())
    need([x['sha']for x in a]==[x['commit_sha']for x in ci],'CI pins')
    rows=sum(parts,[])
    paths=set(x['path']for x in rows)
    need(not any(k.startswith('codex-rs/') for k in paths),'no net native paths')
    return dict(first=commits[0]['base'],last=commits[-1]['sha'],commits=sum(x['ahead']for x in commits),
        path_versions=len(rows),unique_paths=len(paths),unique_blobs=len({x['sha'] for x in rows}),
        bytes=sum(x['size']for x in rows),snapshot_ci=[{r['name']:r['conclusion']for r in x['runs']}for x in ci])
def matrix():
    a=read('work456/results456.json')
    need(a['complete'] and a['novel_blind_clusters']==0,'known comparison')
    def series(k):return {(r['seed'],r['milli']):r['nll']for r in a[k]}
    h,g=map(series,['HCSN','GRU'])
    need(h.keys()==g.keys() and len(h)==6,'full matrix')
    rows=[]
    for rate in (3,10):
        d=[g[i,rate]-h[i,rate]for i in (2931,2932,2933)]
        rows.append(dict(lr=rate/1000,gru_minus_hcsn=d,mean=statistics.mean(d),median=statistics.median(d),
            hcsn_lower=sum(x>0 for x in d)))
    return rows
def assembly():
    chain=read('work441/results441.json')
    replica=read('work450/results450.json')
    role=read('work440/results440.json')
    need(replica['per_slot_payload_B']==chain['TCV1']['body_bytes'],'TCV1')
    need(replica['owner_contract_qualification'] is None,'no owner')
    scores=[s['score']for s in chain['v5']['candidates']]
    need(scores==[200000,40000,0] and not chain['v5']['native_receipt_or_adoption_tested'],'development')
    return dict(v5=scores,same_slot_synthetic=replica['slots_read'],endpoint_history_replays=role['endpoint_replay_count'],
          contracts_proven=None,authority_inferred=False)
if __name__=='__main__':
    print(json.dumps(dict(registry=tests(),snapshots=delta(),same_book=matrix(),delivery=assembly()),
        sort_keys=True,indent=2))
