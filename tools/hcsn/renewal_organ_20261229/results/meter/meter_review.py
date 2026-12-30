"""Regenerate stored choices from measured selected replies. Statistics with fixed denominators."""
from pathlib import Path
from math import comb,ceil
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from meter_score import q,e,need,answerer
def load(file=None):
    if file:return json.loads(Path(file).read_bytes())
    head=json.loads((ROOT/'meter_timing.json').read_bytes())
    samples=[]
    for n,h in enumerate(head.pop('parts')):
        part=json.loads((ROOT/f'meter_raw_{n:02}.json').read_bytes())
        need(e.digest(part)==h,'timing part')
        samples.extend(part)
    head['samples']=samples
    return head
def split(filename):
    doc=load(filename)
    ss=doc.pop('samples')
    parts=[]
    for n,i in enumerate(range(0,len(ss),16)):
        part=ss[i:i+16]
        with (ROOT/f'meter_raw_{n:02}.json').open('xb') as f:f.write(e.code(part)+b'\n')
        parts.append(e.digest(part))
    with (ROOT/'meter_timing.json').open('xb') as f:f.write(e.code(dict(doc,parts=parts))+b'\n')
    need(load()==load(filename),'split exact')
def sign(diff):
    w,n=sum(v>0 for v in diff),sum(v!=0 for v in diff)
    top=sum(comb(n,x) for x in range(w,n+1))
    return [w,n,top,1<<n,min(12*top,1<<n)]
def quantile(v,x):return sorted(v)[max(0,ceil(x*len(v))-1)]
def details(trace,channel,d,start,steps,name):
    s=q.Meter(d,start,name,5_000_000 if channel=='wire' else 50_000_000)
    paid=trace['paid']
    need(len(paid)==e.T,'coverage')
    switched=0
    for (a,n,w,c),(target,flips) in zip(paid,steps,strict=True):
        need(s.begin()==a and w>0 and c>0,'paid action')
        out=q.drive(d,s.parent,a,answerer(d,target,flips[a]))
        need(out==(target,n),'on-policy replay')
        switched+=int(a!=s.b)
        s.finish(out[0],n,w)
    need(e.digest(s.rows)==trace['rows'] and [s.blocked,s.veto,s.writes]==trace['decisions'],'edits')
    need(trace['actual']==[s.spend,s.tail] and max(u-v for u,v in zip(s.spend,s.tail))<s.limit,'cap')
    service=[sum(x[i] for x in paid) for i in (2,3)]
    need(all(t>=p for t,p in zip(trace['total'],service)),'timer nesting')
    return dict(queries=sum(x[1] for x in paid),changes=switched,steps=len(paid),veto=s.veto,
           highest_group=max(s.spend),max_before=max(u-v for u,v in zip(s.spend,s.tail)),
           total=trace['total'],inside=service,answer_wall=[x[2] for x in paid])
def review(doc):
    q.install()
    seen=set()
    groups={}
    orders={}
    for trace in doc['samples']:
        level,chan,d,f,i=trace['index']
        key='/'.join(map(str,(level,chan,d,f)))
        tag=key+'/'+str(i)
        need(tag not in seen,'repeated')
        seen.add(tag)
        order=['bank','prior','clock']
        e.rng('order',level,chan,d,f,i).shuffle(order)
        need(order==trace['order'],'schedule')
        start,steps=e.cases(chan,d,f,i)
        agg={m:details(trace['methods'][m],chan,d,start,steps,m) for m in order}
        groups.setdefault(key,[]).append(agg)
        orders.setdefault(level,[]).append((chan,d,f,i))
    for level in (0,1):
        v=[(chan,d,f,i) for chan,d,f in e.timing_groups() for i in range(e.N)]
        e.rng('groups',level).shuffle(v)
        need(v==orders[level],'blocked order')
    proofs={}
    for key,rows in groups.items():
        need(len(rows)==e.N,'instances')
        panel={}
        for name in ('prior','bank','clock'):
            z=[x[name] for x in rows]
            m={j:sum(y[j] for y in z) for j in ('queries','changes','steps','veto')}
            for j in ('max_before','highest_group'):m[j]=max(y[j] for y in z)
            times=[t for y in z for t in y['answer_wall']]
            m['service_p50_p99_max']=[quantile(times,u) for u in (.5,.99,1)]
            for i,unit in enumerate(('wall','cpu')):
                all_times=[x['total'][i] for x in z]
                reference=[x['prior']['total'][i] for x in rows]
                diff=[a-b for a,b in zip(reference,all_times)]
                m[unit]=dict(total=sum(all_times),service=sum(y['inside'][i] for y in z),
                       gain=sum(diff),sign=sign(diff),median_pair_gain2=sum(sorted(diff)[7:9]),
                       tail=max(all_times),worst=min(diff))
            panel[name]=m
        proofs[key]=panel
    return dict(receipt=e.digest(doc),boot=doc['boot'],panels=proofs)
if __name__=='__main__':print(e.code(review(load(*sys.argv[1:]))).decode())
