"""Cross-check the frozen Colab reference, witness assignments and sharp cut bounds."""
import collections,base64,json,hashlib,runpy,sys,zlib
from pathlib import Path
root=Path(__file__).resolve().parent
sched=runpy.run_path(str(root/'grouped_delivery.py'))['schedule']
def require(x,label):
    if not x:raise ValueError(label)
def sha(x):return hashlib.sha256(x).hexdigest()
def compact(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def check_route():
    raw=(root/'cuts402.b64').read_bytes()
    info=json.loads((root/'observed402.json').read_bytes())
    require(sha((root/'cuts402.py').read_bytes())==info['script_sha256']=='42529bac314186620217906f6875dba1711a24f3fc1722692a7e71327264e4fa','registered generator')
    phases=info['phases']
    require([v['state']for v in phases]==['PLANNED','REMOTE_TERMINAL','COLLECTED','COLLECTED'],'phase state')
    require({v['provider'] for v in phases}=={'colab'} and len({v['digest']for v in phases})==1,'provider continuity')
    for v in phases[1:]:
        require(v['success'] is True and v['artifact']==dict(sha256=sha(raw),size=len(raw)),'result')
    return json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
def verify(d,result,answer):
    size,header,links,rows=d
    n=len(links)
    optimum,subset,deficit=answer
    full=(1<<n)-1
    require(0<=subset<=full,'subset')
    counts=[0]*n
    if optimum is None:
        missing=sum(max(0,q-mask.bit_count()) for mask,q in rows)
        require(missing==deficit>0 and result is None and subset==0,'coverage shortfall')
        return dict(status='infeasible',deficit=missing)
    time,assign=result
    require(time==optimum and len(assign)==len(rows),'minimum')
    for (mask,q),sel in zip(rows,assign):
        require(sel&mask==sel and sel.bit_count()==q,'stripe')
        for j in range(n):
            counts[j]+=sel>>j&1
    times=[delay+((c*size+header)*10**9+rate-1)//rate if c else 0 for c,(rate,delay) in zip(counts,links)]
    require(max(times)==time,'realizes earliest completion')
    if time==0:
        require(sum(counts)==deficit==subset==0,'empty')
        return dict(status='empty')
    t=time-1
    forced=sum(max(0,q-(mask&(~subset)).bit_count()) for mask,q in rows)
    supplied=0
    for j,(rate,delay)in enumerate(links):
        if subset>>j&1:
            # Direct enumerative capacity at the previous nanosecond.
            supplied+=sum((k*size+header)*10**9<=(t-delay)*rate for k in range(1,len(rows)+1))
    require(forced-supplied==deficit>0,'sharp bound')
    return dict(status='served',ns=time,loads=counts,subset=subset,forced=forced,capacity=supplied,
                assigned_sha256=sha(compact(assign)),payload=sum(counts)*size,
                overhead=sum(c>0 for c in counts)*header,stripes=len(rows))
def main():
    ref=check_route()
    sample=runpy.run_path(str(root/'cuts402.py'))['sample']
    grid=[(n,k,s) for n in range(3,9) for k in (1,6,64,257,1024) for s in range(6)]
    cases=[sample(*z)for z in grid]
    require(len(cases)==len(ref['answers'])==180 and sha(compact(cases))==ref['inputs'],'coverage')
    rows=[verify(d,sched(*d),a) for d,a in zip(cases,ref['answers'])]
    if '--rows' in sys.argv:
        print(compact(rows).decode())
        return
    served=[r for r in rows if r['status']=='served']
    print(json.dumps(dict(inputs=ref['inputs'],rows=sha(compact(rows)),all=len(rows),
        counts=collections.Counter(x['status']for x in rows), per_width={k:collections.Counter(
        row['status'] for row,g in zip(rows,grid) if g[1]==k)for k in [1,6,64,257,1024]},
        stripe_records=sum(len(z[-1]) for z in cases),served_scenarios_stripes=sum(r['stripes']for r in served),
        nonempty_served_stripes=sum(q>0 for d,r in zip(cases,rows) if r['status']=='served' for m,q in d[-1]),
        assigned_shares=sum(sum(z['loads']) for z in served),
        sharp_cut_histogram=collections.Counter(z['forced']-z['capacity']for z in served),
        used_role_count=collections.Counter(sum(k>0 for k in z['loads'])for z in served),
        demand_shortfall=sum(z['deficit'] for z in rows if z['status']=='infeasible')),
        sort_keys=True,indent=2))
if __name__=='__main__':main()
