"""Request each one-byte vote from a separate process. No precomputed evaluation responses."""
import multiprocessing as mp
import struct
from tree import *
from short import order,decide,exact

def worker(channel):
    try:
        model=None
        processed=0
        while True:
            frame=channel.recv_bytes()
            if frame==b'quit':
                channel.send_bytes(struct.pack('<I',processed))
                break
            if len(frame)>2 and frame[:1]==b'F':
                model=d.rebuild(np.frombuffer(frame[1:],'<i4'))
                channel.send_bytes(b'K')
                continue
            assert len(frame)==2 and model is not None
            row=struct.unpack('<H',frame)[0]
            raw=d.scores(model,np.array([row]))
            channel.send_bytes(encode(raw[:,None,:],False))
            processed+=1
    finally:
        channel.close()

class Mailbox:
    def __init__(self,ports,j):
        self.ports=ports
        self.seen=[]
        self.index=int(j)
    def __getitem__(self,i):
        if i not in range(3) or i in self.seen:raise ValueError(i)
        self.seen.append(i)
        self.ports[i].send_bytes(struct.pack('<H',self.index))
        value,=self.ports[i].recv_bytes()
        if value>=243:raise ValueError(value)
        return value

def run(ports):
    alias=np.unique(X,axis=0,return_inverse=True)[1]
    methods=['tree','early','full']
    agg={u:Counter() for u in methods}
    digest=hashlib.sha256()
    for f,blocks,te in d.splits(True):
        outer=np.concatenate(blocks)
        link=outer[d.fold[outer]==(f%5+1)%5]
        fitrows=outer[(d.fold[outer]!=(f%5+1)%5)&~np.isin(d.prefix[outer],d.prefix[link])&~np.isin(alias[outer],alias[link])]
        for p,s in zip(ports,sorted(set(d.source[fitrows])),strict=True):
            p.send_bytes(b'F'+fitrows[d.source[fitrows]==s].astype('<i4').tobytes())
        assert all(p.recv_bytes()==b'K' for p in ports)
        examples=train(f)
        policy=fit(examples,1,1)
        early=order(examples)
        for j in te:
            read=Mailbox(ports,j)
            a,path=serve(policy,read)
            assert list(path)==read.seen
            q=Mailbox(ports,j)
            b,n=decide(q,early)
            assert n==len(q.seen)
            all3=Mailbox(ports,j)
            c=exact([all3[i] for i in range(3)])
            assert b==c
            for u,v,mailbox in zip(methods,[a,b,c],[read,q,all3],strict=True):
                t=int(y[j])
                k=agg[u]
                k['count']+=1
                k['hits']+=int(t==v)
                k['false']+=int(t==0 and v!=0)
                k['requests']+=len(mailbox.seen)
                for i in mailbox.seen:k['slot'+str(i)]+=1
                digest.update(bytes([v,len(mailbox.seen),*mailbox.seen]))
    return agg,digest.hexdigest()

def check():
    ctx=mp.get_context('spawn')
    nodes=[]
    ports=[]
    try:
        for _ in range(3):
            a,b=ctx.Pipe()
            p=ctx.Process(target=worker,args=(b,))
            p.start()
            b.close()
            nodes.append(p)
            ports.append(a)
        rows,h=run(ports)
        for i,p in enumerate(ports):
            p.send_bytes(b'quit')
            assert struct.unpack('<I',p.recv_bytes())[0]==sum(v['slot'+str(i)] for v in rows.values())
        for p in nodes:
            p.join()
            assert p.exitcode==0
        assert [(r['hits'],r['false'],r['requests']) for r in rows.values()]==[(10202,582,27554),(10407,782,37502),(10407,782,46821)]
        return dict(results=rows,digest=h)
    finally:
        for p in ports:p.close()
        for p in nodes:
            if p.is_alive():p.terminate()
            p.join()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(check(),indent=2,sort_keys=True))
