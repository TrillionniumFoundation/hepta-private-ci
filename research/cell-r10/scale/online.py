"""Prospective test at new rates. Forecast from the first quarter of completed events only."""
from measure import *
HELD=[75000,400000]
REPEATS=4
def timing(socks,rows,answers,gap):
    pending=collections.deque(socks)
    jobs={};done=[];sent=0
    n=len(rows);k=math.ceil(n/4)
    t0=clock()
    while sent<n or jobs:
        while sent<n and pending and clock()>=t0+sent*gap:
            s=pending.popleft()
            jobs[s]=(sent,clock());send(s,rows[sent]);sent+=1
        if not jobs:
            h=t0+sent*gap-clock()
            if h>0:time.sleep(h/1e9)
            continue
        timeout=10 if not pending or sent>=n else max(0.,(t0+sent*gap-clock())/1e9)
        ready=select.select(list(jobs),[],[],timeout)[0]
        assert ready or timeout<10
        for s in ready:
            y,a,b,now=receipt(s)
            i,issue=jobs.pop(s)
            pending.append(s)
            done.append((i,y,now-t0,now-t0-i*gap,now-issue))
    assert [v[1]for v in sorted(done)]==answers
    # Only the completion prefix is visible to features(). No event at a later instant enters.
    prior=features(done[:k],gap)
    return dict(n=n,observed=k,gap_ns=gap,**prior,
                actual_span_ns=done[-1][2],actual_tail_ns=quant([v[3]for v in done],95),
                response_sha=hashlib.sha256(b''.join(answers)).hexdigest())
def features(prefix,gap):
    def middle(v):return round(statistics.median(v))
    times=[r[3]for r in prefix]
    path=[r[4]for r in prefix]
    b=len(times)//4
    return dict(prefix_span_ns=prefix[-1][2],prefix_p95_ns=quant(times,95),
                lo_ns=middle(times[:b]),hi_ns=middle(times[-b:]),path_ns=middle(path))
def run(t,dest):
    records=[]
    for task in ('wiki','ins'):
        rows,ans=dataset(t,task)
        for rep in range(REPEATS):
            for n in (SIZES[rep:]+SIZES[:rep]):
                pool,_,_=start(t,task,n)
                try:
                    socks=[s for p,s in pool]
                    for i in range(16):
                        for s in socks:send(s,rows[i])
                        for s in socks:assert receipt(s)[0]==ans[i]
                    for gap in (HELD if rep%2==0 else HELD[::-1]):
                        values=timing(socks,rows,ans,gap)
                        records.append(dict(task=task,rep=rep,workers=n,**values))
                finally:
                    for item in pool:stop(item)
            print(task,rep,flush=True)
    save(dest/'online.csv',records)
if __name__=='__main__':
    run(*[Path(x).resolve()for x in sys.argv[1:3]])
