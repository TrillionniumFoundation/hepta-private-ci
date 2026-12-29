"""Offline reconciliation of the main snapshots, document indexes and tested coverage."""
import json,hashlib,re
from pathlib import Path
D=Path(__file__).resolve().parent
def need(ok,s):
    if not ok:raise ValueError(s)
def get(file,pin=None):
    b=(D/file).read_bytes()
    if pin:need(hashlib.sha256(b).hexdigest()==pin,file)
    return json.loads(b)
def main():
    inv=get('paths443.json','bc8034fc3094b8b8b1f3ba2da08a9a04e58230c572a1a26d74ce42f2afa6c18f')
    earlier=get('index431.json','4c90007f19c2abfa6f0b737a3f97f49880489af68f29681e997ac89ea24c05f1')
    p=get('documents443.json','697066429353d03c554e69302bebc828458b16ffb9c9aeba71c00ead8a0e97b5')
    evidence=get('../work441/projection441.json','5dec43b8a5c59462bfa0fb9c9d89e0f450a0ad19431d864482bf6882a58b0538')
    heads=get('heads443.json')
    a,b=heads['prior']
    c,d=heads['current']
    need(a['sha']==c['sha']==c['base']==evidence['commit'] and c['paths']==0,'same Chain')
    need(b['sha']==d['merge']==d['base'] and b['base']==b['merge'],'Hepta ancestry')
    need([b['ahead'],d['ahead']]==[23,18] and [b['paths'],d['paths']]==[len(earlier),len(inv['hepta'])],'intervals')
    rows=earlier+inv['hepta']
    for r in rows:need(re.fullmatch('[0-9a-f]{40}',r['sha']) and r['size']>=0,'object')
    names={r['path'] for r in rows}
    need(len(names)==235 and not any(n.startswith('codex-rs/') for n in names),'path count')
    docs=p['documents']
    allspec=set(docs)|set(evidence['files'])
    need(len(docs)==6 and len(p['crosslinks'])==9,'documents')
    for x in inv['chain']:need(docs[x['path']]['bytes']==x['size'],'document bytes')
    plan=evidence['plan_prior_metadata']
    need((plan['path'],plan['blob'])==(inv['chain'][0]['path'],inv['chain'][0]['sha']),'plan object')
    need([p['utf16_units'],p['h2']]==[plan['utf16_units'],plan['h2']],'prior index')
    total=0
    for k,x in p['crosslinks'].items():
        need(x['target'] in allspec and x['target'].endswith('/'+k+'.md'),'resolved link')
        need(x['rows'] and all(0<i<=docs[plan['path']]['lines'] for i in x['rows']),'position')
        total+=len(x['rows'])
    return dict(chain=c['sha'],hepta=d['sha'],hepta_from=b['base'],interval_commits=b['ahead']+d['ahead'],
        versions=len(rows),paths=len(names),distinct_blobs=len(set(r['sha'] for r in rows)),
        bytes_with_versions=sum(r['size']for r in rows),changed_codex_rs=0,
        master=dict(**docs[plan['path']],h2=p['h2'],specs=len(p['crosslinks']),link_occurrences=total),
        declared_components=['model','environment'],declared_replica_target=3,
        count_inference_from_reassembly=False,execution_granted=False)
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
