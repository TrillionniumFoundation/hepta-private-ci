"""Publication identities only; does not execute candidate or scientific code."""
from pathlib import Path
import hashlib
import json
R=Path('/workspace/scratch/722d298732ac/.audit_tmp')
P='experiments/multimodal_output_portfolio/control/continuation_20261217'
O=R/'closure_preparation_publication_v1'
checks=[]
entries=[]
def check(name, value):
    checks.append({'name':name,'passed':bool(value)})
    if not value: raise AssertionError(name)
def ident(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}
def entry(path,sha):
    entries.append({'path':path,'mode':'100644','type':'blob','sha':sha})
def check_identity(path, meta, sha_key='git_blob'):
    got=ident(path)
    check('git:'+str(path.relative_to(R)),got['git_blob']==meta[sha_key])
    for key in ('bytes','sha256'):
        if key in meta: check(key+':'+str(path.relative_to(R)),got[key]==meta[key])
d=json.loads((R/'same_ce_cached_breakpoint_v2/FINAL_SOURCE_DELIVERY.json').read_text())
for row in d['files']:
    check_identity(R/'same_ce_cached_breakpoint_v2'/row['name'],row)
    entry(P+'/same_ce_cached_breakpoint_v2/prepared/'+row['name'],row['git_blob'])
entry(P+'/same_ce_cached_breakpoint_v2/prepared/DELIVERY.json','14dcc25c4583378749e1527406b0aeea4b4b6a5e')
check('v2_author_index_git',ident(R/'same_ce_cached_breakpoint_v2/FINAL_SOURCE_DELIVERY.json')['git_blob']=='14dcc25c4583378749e1527406b0aeea4b4b6a5e')
p=json.loads((R/'cached_breakpoint_v2_control_peer/DELIVERY.json').read_text())
check('v2_peer_final_pins',p['source']==d['operative']['source']['git_blob'] and p['launcher']==d['operative']['launcher']['git_blob'] and p['input']==d['operative']['input']['git_blob'])
for row in p['payloads']:
    check_identity(R/'cached_breakpoint_v2_control_peer'/row['name'],row)
    entry(P+'/same_ce_cached_breakpoint_v2/prepared/peer/'+row['name'],row['git_blob'])
entry(P+'/same_ce_cached_breakpoint_v2/prepared/peer/DELIVERY.json','47f7f7d08c496cf9efc1fe58427a474173be68bf')
check('v2_peer_index_git',ident(R/'cached_breakpoint_v2_control_peer/DELIVERY.json')['git_blob']=='47f7f7d08c496cf9efc1fe58427a474173be68bf')
for name,sha in [('cached_breakpoint.pre_review_7990.py','7990fa857ba008df3ab6b80a1d6c998341100c56'),('INPUT.pre_review_7c3c.json','7c3c71ebff85b7e601234ed5f33cb846cefe9c1a')]:
    check('historical:'+name,ident(R/'same_ce_cached_breakpoint_v2'/name)['git_blob']==sha)
    entry(P+'/same_ce_cached_breakpoint_v2/prepared/history/'+name,sha)
for local,sha,kind in [('hamilton_local_hull_peer_v1','605f2e3f00ef539f9556f8dcff5d882a792af585','hamilton_local_hull_v1/independent_peer'),('memory_consumer_closure_v1','ab18df7a9b6cef9cd43360fb7cabd74c9d7b9e2f','integration_memory_consumer_4e3_v1')]:
    dd=json.loads((R/local/'DELIVERY.json').read_text())
    check(local+':index',ident(R/local/'DELIVERY.json')['git_blob']==sha)
    for row in dd['publication_entries']:
        check_identity(R/local/row['path'].split('/')[-1],row,'sha')
        entry(row['path'],row['sha'])
    entry(P+'/'+kind+'/DELIVERY.json',sha)
proof=R/'hamilton_local_hull_v1/HAMILTON_LOCAL_HULL_ZH.md'
check('hull_root_proof_git',ident(proof)['git_blob']=='36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5')
entry(P+'/hamilton_local_hull_v1/HAMILTON_LOCAL_HULL_ZH.md','36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5')
h=json.loads((R/'hamilton_local_hull_peer_v1/PURE_INTEGER_CHECKS.json').read_text())
check('hull21savedchecks',h['passed'] and len(h['checks'])==21 and all(x['passed'] for x in h['checks']))
for name,count,sub in [('ROOT_PREFLIGHT.json',33,'same_ce_cached_breakpoint_v2'),('ROOT_CARRIER_PREFLIGHT.json',30,'same_ce_cached_breakpoint_v2'),('CHECKS.json',90,'cached_breakpoint_v2_control_peer'),('CARRIER_CHECKS.json',52,'cached_breakpoint_v2_control_peer')]:
    v=json.loads((R/sub/name).read_text())
    check('saved_check_count:'+sub+'/'+name,len(v['checks'])==count and all(x.get('passed',False) for x in v['checks']))
check('unique_publication_paths',len(entries)==len({r['path'] for r in entries}))
out={'schema':'hepta.root.closure-preparation-publication-bindings.v1','passed':True,'checks':checks,'count':len(checks),'candidate_or_scientific_execution':False,'prepared_paths':len(entries),'new_scientific_result':None}
(O/'ROOT_BINDINGS.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
(O/'PUBLICATION_ENTRIES.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':True,'checks':len(checks),'paths':len(entries)},ensure_ascii=False))
