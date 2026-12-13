"""Admission, queueing, cutoff and CPU costs under a fixed readout."""
from engine import *
import select,random,statistics,platform,collections
HERE=Path(__file__).resolve().parent
REPS=5
SIZES=[1,2,4,8]
GAPS=[0,60000,250000]
def dataset(t,name):
    cfg=json.loads((t/'build.json').read_text())
    facts=(t/(name+'.rows')).read_bytes()
    truth=(t/(name+'.truth')).read_bytes()
    assert all(cfg['files'][name+'.'+k]['sha']==hashlib.sha256(v).hexdigest()for k,v in [('rows',facts),('truth',truth)])
    rows=[];at=0
    while at<len(facts):
        _,n=struct.unpack_from('<ii',facts,at)
        end=at+8+128*n
        rows.append(facts[at:end]);at=end
    answers=[truth[i:i+2]for i in range(0,len(truth),3)]
    assert len(answers)==len(rows)
    assert hashlib.sha256(b''.join(answers)).hexdigest()==cfg['tasks'][name]['response_sha']
    return rows,answers
def start(t,name,n):
    mark=clock();begin=cpu()
    pool=[launch(HERE/'engine.py',t,name)for i in range(n)]
    for proc,s in pool:assert s.recv(1)==b'R'
    return pool,clock()-mark,cpu()-begin
def receipt(s):
    out=s.recv(128)
    seen=clock()
    assert len(out)==18
    a,b=struct.unpack_from('<QQ',out,2)
    return out[:2],a,b,seen
def snapshots(socks):
    workers=[stats(s)for s in socks]
    return {k:sum(w[k]for w in workers)for k in workers[0]}
def direct(t,name,rows,answers):
    f=Engine(t,name);out=[]
    for rep in range(REPS):
        lat=[];answer=[];begin=clock()
        for row in rows:
            now=clock()
            y=f(row)
            lat.append(clock()-now);answer.append(y)
        wall=clock()-begin
        assert answer==answers
        out.append(dict(task=name,rep=rep,n=len(rows),wall_ns=wall,service_ns=sum(lat),
                 p50_ns=quant(lat,50),p95_ns=quant(lat,95),p99_ns=quant(lat,99)))
    return out
def singles(t,name,rows,answers):
    one=[]
    for j in range(24):
        k=(j*131)%len(rows)
        ts=clock()
        pool,ready,parent=start(t,name,1)
        try:
            s=pool[0][1]
            send(s,rows[k]);y,a,b,seen=receipt(s);assert y==answers[k]
            z=stats(s)
        finally:
            stop(pool[0])
        one.append(dict(task=name,rep=j,paid=y[1],ready_ns=ready,first_ns=seen-ts,service_ns=b-a,
                        cpu_ns=parent+z['cpu'],pss_kib=z['pss'],exit_ns=clock()-seen))
    return one
def schedule(socks,rows,answers,gap):
    # Jobs are released on a deterministic clock even if the coordinator cannot yet dispatch.
    n=len(rows);got=[None]*n;next_job=0;running={}
    pending=collections.deque(socks)
    latency=[];wait=[];work=[];ipc=[];freq=collections.Counter()
    pre=snapshots(socks);t_cpu=cpu();begin=clock()
    while next_job<n or running:
        while next_job<n and pending:
            due=begin+next_job*gap
            now=clock()
            if now<due:break
            s=pending.popleft()
            send(s,rows[next_job])
            running[s]=(next_job,due,now)
            next_job+=1;freq[s]+=1
        if not running:
            remain=begin+next_job*gap-clock()
            if remain>0:time.sleep(remain/1e9)
            continue
        timeout=10
        if pending and next_job<n:
            timeout=max(0.,(begin+next_job*gap-clock())/1e9)
        ready=select.select(list(running),[],[],timeout)[0]
        if timeout==10 and not ready:raise TimeoutError()
        for s in ready:
            got_answer,a,b,c=receipt(s)
            i,due,dispatched=running.pop(s)
            assert due<=dispatched<=a<=b<=c
            got[i]=got_answer
            latency.append(c-due);wait.append(dispatched-due);work.append(b-a)
            ipc.append(a-dispatched+c-b)
            pending.append(s)
    end=clock();parent=cpu()-t_cpu;post=snapshots(socks)
    assert got==answers and sum(latency)==sum(wait)+sum(work)+sum(ipc)
    assert sum(work)<=len(socks)*(end-begin)
    out=dict(n=n,wall_ns=end-begin,parent_cpu_ns=parent,worker_cpu_ns=post['cpu']-pre['cpu'],
        worker_pss_kib=post['pss'],worker_rss_kib=post['rss'],master_pss_kib=sample()['pss'],
        smallest_worker_load=min(freq[s]for s in socks),largest_worker_load=max(freq[s]for s in socks),
        response_sha=hashlib.sha256(b''.join(got)).hexdigest())
    for key,seq in [('end',latency),('wait',wait),('service',work),('ipc',ipc)]:
        out[key+'_sum_ns']=sum(seq)
        for q in (50,95,99):out[key+'_'+str(q)+'_ns']=quant(seq,q)
    return out
def run(t,out):
    direct_rows=[];cold=[];starts=[];full=[]
    for name in ('wiki','ins'):
        rows,answers=dataset(t,name)
        direct_rows+=direct(t,name,rows,answers)
        cold+=singles(t,name,rows,answers)
        for rep in range(REPS):
            for n in (SIZES if rep%2==0 else SIZES[::-1]):
                pool,setup,cost=start(t,name,n)
                socks=[s for p,s in pool]
                try:
                    t0=clock();ap=cpu()
                    for i in range(16):
                        for s in socks:
                            send(s,rows[i])
                        for s in socks:
                            assert receipt(s)[0]==answers[i]
                    warmed=clock()-t0
                    cost+=cpu()-ap
                    ready=snapshots(socks)
                    tag=dict(task=name,rep=rep,workers=n)
                    starts.append(dict(**tag,boot_ns=setup,warm_ns=warmed,
                        boot_warm_cpu_ns=ready['cpu']+cost,idle_pss_kib=ready['pss'],idle_rss_kib=ready['rss']))
                    for delta in GAPS[rep%3:]+GAPS[:rep%3]:
                        r=schedule(socks,rows,answers,delta)
                        full.append(dict(**tag,gap_ns=delta,**r))
                finally:
                    for node in pool:stop(node)
            print(name,rep,len(full),flush=True)
    for title,records in [('direct',direct_rows),('first',cold),('startup',starts),('pool',full)]:
        save(out/(title+'.csv'),records)
if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
