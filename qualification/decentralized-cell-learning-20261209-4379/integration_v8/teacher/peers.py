"""Independent Linux processes, no external network. Only public synthetic flight data."""
from flight import *
from flight_test import report
from multiprocessing import get_context
from struct import Struct
WIRE=Struct('>IHHIQBBH')
assert WIRE.size==24
EPOCH=4379
def owner(i,t,n):
    return (int(sha('peer'+str(i)),16)+t)%n
def choose(old,day,mode):
    return 0 if mode=='refresh3' and day%3==0 else old
def step(fn,r,p):
    first=fn(p,r)
    second=fn(1-p,r) if first[0] is None else None
    answer=first[0] if second is None else second[0]
    state=(1-p if second and second[0]!=None else p)
    return state,(r,p,int(second is not None),answer)
def encode(i,t,k,n,mode):
    return WIRE.pack(EPOCH,i,owner(i,t+1,n),t,t+1,owner(i,t,n),k,1)
def decode(b,j,t,n):
    v,i,d,s,seq,src,k,flag=WIRE.unpack(b)
    assert v==EPOCH and d==j==owner(i,t,n) and s+1==t==seq and src==owner(i,t-1,n) and k in (0,1) and flag==1
    return i,k
def worker(pipe,j,n,inv,pairs,mode):
    mem={};cache={};sent=0
    def live(k,r):return query(inv,k,r)
    for t in range(14):
        mail=pipe.recv_bytes()
        assert len(mail)%WIRE.size==0
        seen=set()
        for a in range(0,len(mail),WIRE.size):
            i,k=decode(mail[a:a+WIRE.size],j,t,n)
            assert i not in seen
            seen.add(i);mem[i]=k
        out=[];wire=[]
        for i,(a,b) in enumerate(pairs):
            if owner(i,0 if mode=='affinity' else t,n)!=j:continue
            if mode in ('all','refresh3') and t:assert i in seen
            r=(a,b,'2024-05-'+str(16+t))
            old=mem.get(i,0)
            k,record=step(live,r,choose(old,t,mode))
            mem[i]=k;out.append(record)
            if t<13 and mode in ('all','refresh3','delta'):
                # Fixed cyclic route: next recipient never mutates this key between consecutive visits.
                # For delta, previous local cache at that recipient must be acknowledged explicitly, below.
                wire.append(encode(i,t,k,n,mode))
        pipe.send_bytes(b''.join(wire))
        pipe.send(out)
    pipe.close()
def actual(inv,pairs,n,mode):
    ctx=get_context('fork')
    pipes=[];processes=[]
    for j in range(n):
        parent,child=ctx.Pipe(duplex=True)
        task=ctx.Process(target=worker,args=(child,j,n,inv,pairs,mode))
        task.start();child.close();processes.append(task);pipes.append(parent)
    batch=[b'']*n
    counts=Counter();rows=[];cache={}
    try:
        for t in range(14):
            for j,pipe in enumerate(pipes):
                pipe.send_bytes(batch[j]);counts['down']+=len(batch[j])
            batch=[bytearray()for _ in pipes]
            for j,pipe in enumerate(pipes):
                b=pipe.recv_bytes();counts['up']+=len(b)
                for a in range(0,len(b),WIRE.size):
                    item=b[a:a+WIRE.size]
                    v,i,d,s,seq,src,k,flag=WIRE.unpack(item)
                    assert src==j and s==t
                    # Sender has overwritten its own cache in this step; next receiver did not.
                    cache[j,i]=k
                    if mode=='delta' and cache.get((d,i),0)==k:continue
                    batch[d].extend(item);cache[d,i]=k
                rows.extend(pipe.recv())
        for proc in processes:proc.join(5);assert proc.exitcode==0
    finally:
        for p in pipes:p.close()
        for proc in processes:
            if proc.is_alive():proc.terminate();proc.join()
    assert len(rows)==len({x[0]for x in rows})==14*len(pairs)
    return sorted(rows),dict(counts)

def offline(gold,pairs,n,mode,delay=1,omit=-1):
    out=[];tape=[];mem=defaultdict(int);latest=[0]*len(pairs)
    for t in range(14):
        if t==omit:
            tape.append(latest.copy());continue
        for i,(a,b) in enumerate(pairs):
            j=owner(i,t,n)
            if mode=='local':u=mem[(j,i)]
            elif mode=='rule':u=0
            else:u=tape[t-delay][(i+int(mode=='permute'))%len(pairs)] if t>=delay else 0
            k,rec=step(lambda act,r:gold[r][act],(a,b,'2024-05-'+str(16+t)),choose(u,t,mode))
            out.append(rec);mem[j,i]=latest[i]=k
        tape.append(latest.copy())
    return sorted(out)
def withdrawals(gold,pairs):
    old=offline(gold,pairs,8,'all')
    tape={r:(k,extra,answer)for r,k,extra,answer in old}
    res=[]
    for t in range(14):
        v=offline(gold,pairs,8,'all',omit=t)
        changed=missing=0;affected=set()
        for r,k,extra,answer in v:
            prev,more,_=tape[r]
            if k!=prev:
                changed+=1
                if not more:missing+=1;affected.add(r[:2])
        res.append(dict(omitted_day=16+t,changed_first=changed,missing_logged=missing,affected_routes=len(affected)))
    return res
def run():
    inv,c=load_inventory()
    pairs=sorted(set(r[:2]for r in orders(c,'test')))
    assert len(pairs)==67
    rows={};wire={};secs={}
    for m in ['local','all','delta','refresh3','affinity']:
        start=perf_counter()
        rows[m],wire[m]=actual(inv,pairs,8,m)
        secs[m]=perf_counter()-start
    assert rows['all']==rows['delta']==rows['affinity']
    gold=dict(panel(inv,c,'test')+panel(inv,c,'test_future'))
    for m in ('local','all','refresh3'):assert rows[m]==offline(gold,pairs,8,m)
    rows['rule']=offline(gold,pairs,8,'rule')
    rows['permute']=offline(gold,pairs,8,'permute')
    for n in [2,3,4,7,14]:rows['lag_'+str(n)]=offline(gold,pairs,8,'all',n)
    for n in [2,4,16]:rows['local_'+str(n)]=offline(gold,pairs,n,'local')
    summary={k:report(v,gold) for k,v in rows.items()}
    for m,z in summary.items():
        z['vs_local']=paired(z['by'],summary['local']['by'])
        z['vs_rule']=paired(z['by'],summary['rule']['by'])
        if m in wire and sum(wire[m].values())>0:
            z['max_cost_per_wire_byte']=(z['net']-summary['local']['net'])*z['n']/sum(wire[m].values())
    for v in summary.values():del v['by']
    wd=withdrawals(gold,pairs)
    result=dict(summary=summary,bytes_including_relay=wire,one_run_seconds=secs,withdrawal=wd)
    (D/'peers_result.json').write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
    for k,v in summary.items():print(k,v['hits'],v['calls'],round(v['net'],5),wire.get(k,{}))
    print(sum(row['changed_first']for row in wd),sum(row['missing_logged']for row in wd))
if __name__=='__main__':run()
