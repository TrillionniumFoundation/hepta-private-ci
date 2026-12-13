"""Crossover placement of the native buy gate. Same readout, worker image and FCFS order."""
from measure import *
def worker(fd,t,name):
    sock=socket.socket(fileno=int(fd))
    kernel=Engine(t,name)
    local=kernel.buy
    def paid(gap,cut):
        return 1
    send(sock,b'R')
    while True:
        packet=sock.recv(8192)
        if not packet or packet==b'!':break
        if packet==b'?':
            send(sock,encode(sample()));continue
        key=packet[0]
        assert key in (0,1)
        kernel.buy=local if key==0 else paid
        send(sock,kernel(packet[1:]))
def timeline(sockets,rows,expected,central,border,gate):
    pre=snapshots(sockets)
    pending=collections.deque(sockets);jobs={}
    done=[None]*len(rows)
    i=payload=sent=0;lat=[]
    tag=bytes([int(central)])
    start=clock();parent=cpu()
    while i<len(rows) or jobs:
        while pending and i<len(rows):
            req=rows[i];index=i;i+=1
            if central:
                buy=gate(struct.unpack_from('<i',req)[0],border+1)
                assert buy in (0,1)
                if not buy:
                    lat.append(clock()-start);done[index]=b'\0\0'
                    continue
            s=pending.popleft()
            send(s,tag+req);jobs[s]=index
            sent+=1;payload+=len(req)+3
        if not jobs:
            continue
        ready=select.select(list(jobs),[],[],15)[0]
        assert ready
        for s in ready:
            y=s.recv(8);lat.append(clock()-start)
            i0=jobs.pop(s)
            done[i0]=y;pending.append(s)
    span=clock()-start;manager=cpu()-parent
    post=snapshots(sockets)
    assert done==expected and len(lat)==len(rows)
    assert sent==(sum(y[1]for y in done)if central else len(rows))
    return dict(n=len(rows),sent=sent,message_bytes=payload,span_ns=span,cpu_ns=manager+post['cpu']-pre['cpu'],
                parent_cpu_ns=manager,worker_pss_kib=post['pss'],end_95_ns=quant(lat,95),
                response_sha=hashlib.sha256(b''.join(done)).hexdigest())
def run_all(t,out):
    events=[]
    for task in ('wiki','ins'):
        rows,answers=dataset(t,task)
        gate=ct.CDLL(str(t/'buy.so')).buy;gate.argtypes=[ct.c_int64]*2;gate.restype=ct.c_int64
        border=json.loads((t/'build.json').read_text())['tasks'][task]['gap']
        for n in SIZES:
            pool=[launch(Path(__file__).resolve(),'worker',t,task)for j in range(n)]
            try:
                sockets=[s for p,s in pool]
                for s in sockets:
                    assert s.recv(1)==b'R'
                    for i in range(16):
                        send(s,b'\0'+rows[i])
                        assert s.recv(8)==answers[i]
                for rep in range(8):
                    for central in ([0,1]if rep%2==0 else [1,0]):
                        r=timeline(sockets,rows,answers,central,border,gate)
                        events.append(dict(task=task,workers=n,rep=rep,central=central,**r))
            finally:
                for item in pool:stop(item)
            print(task,n,flush=True)
    save(out/'roles.csv',events)
if __name__=='__main__':
    if len(sys.argv)>2 and sys.argv[2]=='worker':
        worker(sys.argv[1],sys.argv[3],sys.argv[4])
    else:
        run_all(Path(sys.argv[1]),Path(sys.argv[2]))
