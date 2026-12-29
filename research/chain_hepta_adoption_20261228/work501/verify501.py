"""Same-book checks and per-target summaries for captured CPU trials."""
from pathlib import Path
import base64,collections,hashlib,json,statistics,zlib
P=Path(__file__).resolve().parent
seeds=[2963,2965,2967]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def load(f):return json.loads(zlib.decompress(base64.b64decode(f.read_bytes().strip(),validate=True)))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def summarize(cases,n):
    want=[[s,s if j<4 else seeds[(i+1)%3],j*100]for i,s in enumerate(seeds)for j in range(5)]
    need([g['key']for g in cases]==want,'pairs')
    lengths=[min(4096,n-i)for i in range(0,n,4096)]
    stats=[]
    for idx,x in enumerate(cases):
        g=x['key']
        modes=x['modes'];chosen=x['length']
        f,d=chosen
        need(len(f)==len(d)==len(lengths)==len(modes[0])==len(modes[1]),'pieces')
        need(all(0<z<=y<=q for z,y,q in zip(d,f,lengths)),'row bounds')
        need(set(modes[0])<=set('012')and set(modes[1])<=set('01234'),'methods')
        for i,(code1,code2) in enumerate(zip(*modes)):
            need((d[i]==f[i] and code1==code2)or(d[i]<f[i] and code2 in '34'),'order')
            if code1=='0':need(f[i]==lengths[i],'uncompressed')
        need(x['sizes'][0]==n and min(x['sizes'])>=sum(d) and min(x['sizes'][:3])>=sum(f),'column sums')
        need(len(x['timings'])==4 and all(len(ts)==12 and min(ts)>0 for ts in x['timings']),'samples')
        first=cases[(idx//5)*5]
        need(first['length'][0]==f and first['sizes'][:3]==x['sizes'][:3] and modes[0]==first['modes'][0],'target')
        tm=list(map(statistics.median,x['timings']))
        diff=tm[3]-tm[2];saved=sum(f)-sum(d)
        stats.append(dict(key=g,full=sum(f),delta=sum(d),saved=saved,counts=collections.Counter(modes[1]),
           median_ns=tm,extra_vector_ns=diff,serial_threshold_Bps=round(saved*10**9/diff)if diff>0 and saved else None))
    def finish(group):
        return dict(n=len(group),saved=[x['saved']for x in group],
           vector_faster_vs_scalar=sum(x['median_ns'][3]<x['median_ns'][1]for x in group),
           positive_savings=sum(x['saved']>0 for x in group),
           vector_full_median_ns=statistics.median(x['median_ns'][2]for x in group),
           vector_delta_median_ns=statistics.median(x['median_ns'][3]for x in group),
           scalar_delta_median_ns=statistics.median(x['median_ns'][1]for x in group))
    return dict(cases=stats,same=finish([x for x in stats if x['key'][0]==x['key'][1]]),
        other=finish(stats[4::5]),recent=finish(stats[3::5]),targets=3,
        monotone_savings=sum(all(a['saved']<b['saved']for a,b in zip(stats[i:i+3],stats[i+1:i+4]))for i in [0,5,10]),
        reconstructions=len(stats)*4*(12+1),timed=len(stats)*4*12)
def verify():
    x=load(P/'multi501.b64')
    before=load(P.parent/'work497/delta497.b64')
    need(x['schema']=='P501-v1' and x['removed'] and x['complete'] and x['phase']=='complete','run')
    need(x['pre']==before['pre'] and x['program']==sha((P/'multi501.py').read_bytes()),'identity')
    for name,h in x['dependencies'].items():
        q=P/name if name!='run497.py'else P.parent/'work497/run497.py'
        need(sha(q.read_bytes())==h,'dependency')
    for s,r in zip(seeds,x['seeds'],strict=True):
        old=load(P.parent/f'work471/host{s}.b64')
        row=next(g for g in old['runs']if g['name']=='default'and g['mode']=='C')
        fields={k:v for k,v in row.items() if k not in ('whole','after','cpu_ns','wall_ns')}
        need(r['seed']==s and sha(canonical(fields))==r['row'] and len(fields)==r['fields']==18,'trajectory')
        need(len(set(r['states']))==len(r['states'])==5 and fields['initial']==r['states'][0] and fields['final']==r['states'][4],'states')
        need(r['wall']>0 and r['cpu']>0,'fit')
    need(x['seeds'][0]['states'][3:]==[y['manifest']['tensor_sha']for y in before['versions']],'known state')
    g=x['cases'][3]
    for i,j in enumerate((3,5)):
        need(g['length'][i]==[min(a[:j])for a in before['trial']['lengths']],'same sizes')
        need(g['modes'][i]==''.join(str(a.index(min(a[:j]))) for a in before['trial']['lengths']),'same modes')
    return summarize(x['cases'],100352)
if __name__=='__main__':print(json.dumps(verify(),sort_keys=True,indent=2))
