"""Identity counts, with optional re-read of local connector checkout."""
import hashlib,json,sys,collections
from pathlib import Path
P=Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise ValueError(msg)
def git(b):return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
data=json.loads((P/'delta493.json').read_bytes())
need(sys.argv[1:] in ([],['--source']),'arguments')
need([d['step']for d in data]==[467,478,489],'steps')
base='8062c188d558b116635b6491d886f3ea558ce719'
chain='660e56ddb933c9a30740599d86ea932d07dc6f5e'
out=[];included=[]
for d in data:
    f,m=d['heads'];records=d['records']
    need(f['base']==chain==f['sha']==f['merge'] and not f['ahead'] and not f['paths'],'chain identity')
    need(m['merge']==m['base']==base and m['relation']=='ahead' and m['ahead']>0,'ancestry')
    for r,h in zip(d['push_recheck'],d['heads'],strict=True):
        need(r['commit_sha']==h['sha'] and r['repo_full_name']==h['repo_full_name'],'CI head')
        need({(i['id'],i['name']) for i in r['runs']}=={(i['id'],i['name'])for i in h['push']},'CI identity')
    need(m['paths']==len(records)==len(d['paths'])==len({x['path'] for x in records}),'complete')
    need({p for p,k in d['paths'] if k in ('added','modified','renamed')}=={x['path']for x in records},'paths')
    for x in records:
        rel=Path(x['path'])
        need(not rel.is_absolute() and '..' not in rel.parts and len(x['sha'])==40 and x['size']>=0,'identity')
        if sys.argv[1:]:
            body=(P.parent/('local%d'%d['step'])/rel).read_bytes()
            need(len(body)==x['size'] and git(body)==x['sha'],x['path'])
    included.extend(records)
    out.append(dict(sha=m['sha'],commits=m['ahead'],paths=m['paths'],size=sum(x['size']for x in records),
           by_status=collections.Counter(k for _,k in d['paths']),first_component=collections.Counter(k.split('/')[0] for k,s in d['paths'])))
    base=m['sha']
print(json.dumps(dict(chain=chain,hepta=base,steps=out,changes=sum(x['commits']for x in out),observations=len(included),
  distinct_paths=len({x['path']for x in included}),distinct_blobs=len({x['sha']for x in included}),size=sum(x['size']for x in included)),sort_keys=True,indent=2))
