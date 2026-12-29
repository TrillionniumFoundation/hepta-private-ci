"""Cross-check each distinct original test label across six receipt sources."""
from pathlib import Path
import json,hashlib,collections
P=Path(__file__).resolve().parent
R=P.parent
T=R/'bundle431/typed_trace'
def read(p):return json.loads(p.read_bytes())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def keyset(by_target):
    a=[(k,digest(n)) for k,names in by_target.items() for n in names]
    need(len(a)==len(set(a)),'duplicate case')
    return set(a)
def tag(keys):return digest(json.dumps(sorted(keys),separators=(',',':')))
tree='b4f371b24ff93f8bbd0d25852c62f5e3b48079d4'
registered=read(T.parent/'work431/source431.json')['passed']
allkeys={(k,h)for _,k,h,_ in registered}
need(len(registered)==len(allkeys)==366,'registry')
def counts(keys):
    lib=sum(k=='library'for k,h in keys)
    return dict(library=lib,integration=len(keys)-lib,total=len(keys),per_target=dict(sorted(collections.Counter(k for k,h in keys).items())),id=tag(keys))
groups={}
for n in [421,448,424]:
    d=read(T/f'native{n}.json')
    need(d['compiled_source']==tree and d['complete'],'first tree')
    if n==424:rows={k:v['passed']for k,v in d['targets'].items()}
    else:rows={'library':[x for g in d['groups'].values()for x in g['test']['passed']]}
    groups[str(n)]=keyset(rows)
for n in [480,486]:
    d=read(P/f'verified{n}.json')
    need(d['source']==tree,'library tree')
    groups[str(n)]=keyset({'library':d['passed']})
d=read(R/'work476/verified476.json')
need(d['tree']==tree,'integration tree')
groups['476']=keyset(d['cases'])
seen=set()
for n,size in [('421',108),('424',6),('448',3),('480',89),('486',47),('476',5)]:
    batch=groups[n]
    need(len(batch)==size and not batch&seen and batch<=allkeys,n)
    seen|=batch
left=allkeys-seen
need(counts(seen)['library']==247 and len(seen)==258 and len(left)==108,'totals')
print(json.dumps(dict(compiled=tree,registry=counts(allkeys),batches={k:counts(v) for k,v in groups.items()},
         verified=counts(seen),remaining=counts(left),remaining_ids=sorted(left)),sort_keys=True,indent=2))
