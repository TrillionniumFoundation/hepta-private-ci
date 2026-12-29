"""Same host, same window orders. All tests are paired descriptive comparisons."""
import json,zlib,base64,hashlib,math,statistics
from pathlib import Path
P=Path(__file__).resolve().parent
def need(ok,label):
    if not ok:raise ValueError(label)
def raw(path,digest):
    b=(P/path).read_bytes()
    need(hashlib.sha256(b).hexdigest()==digest,path)
    return b
def decode(path,pin):
    return json.loads(zlib.decompress(base64.b64decode(raw(path,pin),validate=True)))
h=decode('../work453/control442.b64','138f02068c6a4f8b3237fd6f1b0b4b06984bf3a2a03a60b0d150b6e404bb0b9a')
g=decode('gru454.b64','4b2b0fae0acbc43ccd6990edbde0da51a6552c28fd65dc1485d94331ac30242a')
c=decode('../work450b/control447.b64','7df95f8aada0988ad28e6c2dcc49e7609f8952bfa241b7c13cfbf18f96a3ef9b')
for key in ('python','numpy','torch','threads'):need(g[key]==h[key],key)
need(h['stage']==g['stage']==g['phase']=='complete' and g['retrieval']=='provided','complete')
need(h['book']==g['source']==c['source'] and g['chapters']==c['chapters'],'source')
raw('same454.py',g['script'])
raw('../work447/control447.py',g['program'])
pre=json.loads((P.parent/'work453/preflight453.json').read_bytes())
need(all(v==h[k] for k,v in pre.items() if k not in ('stage','wall_ns')),'preflight')
need([r['spec']for r in g['runs']]==[[2931,32,400,100,i]for i in (3,10)],'grid')
need(h['seed']==2931 and h['selected']==h['steps']==400,'HCSN')
reports=[]
for a,b in zip(g['runs'],c['runs']):
    need(set(a)==set(b) and all(a[k]==b[k]for k in a if k!='seconds'),'cloud and host outputs')
    need(a['starts']==h['windows']['starts'] and sum(a['visits'])==104061 and a['visits']==h['windows']['exposure'],'observed windows')
    t=a['test']
    need(a['selected']==400 and t['n']==23638 and len(t['means'])==370,'number')
    m=[x-y for x,y in zip(t['means'],h['test_means'])]
    d=[x-y for x,y in zip(t['groups'],h['test_groups'])]
    need(len(m)==370 and len(d)==48 and all(map(math.isfinite,d+m)),'paired')
    parts=[]
    for l,r,i,z in ((0,174,368,33),(174,368,369,53)):
        val=(math.fsum(m[l:r])*64+z*m[i])/(64*(r-l)+z)
        parts.append(dict(n=64*(r-l)+z,delta_from_means=val,positive=sum(v>0 for v in m[l:r]+[m[i]])))
    gap=t['nll']-h['test'][-1]
    need(abs(math.fsum(d)/23638-gap)<1e-12,'reported totals')
    need(abs(sum(z['n']*z['delta_from_means']for z in parts)/23638-gap)<1e-6,'chapter reconstruction')
    need(sum(m[i]>0 for i in range(370))==sum(z['positive']for z in parts),'chapter wins')
    reports.append(dict(gru_lr=a['spec'][4]/1000,gru_nll=t['nll'],gru_minus_hcsn=gap,gru_timer_s=a['seconds'],
        full_only=math.fsum(d[:46])/23552,delta_median_chunk=statistics.median(m),
        hcsn_lower=sum(y>0 for y in m),ties=sum(y==0 for y in m),gru_lower=sum(y<0 for y in m),
        paired_chapters=parts,unchanged_cloud_quantities=len(a)-1))
print(json.dumps(dict(environment={k:h[k]for k in ('python','numpy','torch','threads')},
      hcsn_nll=h['test'][-1],hcsn_lr=.003,seed=2931,observed_same_starts=True,
      hcsn_instrumented_training_call_s=h['training_wall_ns']/1e9,hcsn_trainer_s=h['seconds'],
      controls=reports,paired_speed_claim=False),indent=2,sort_keys=True))
