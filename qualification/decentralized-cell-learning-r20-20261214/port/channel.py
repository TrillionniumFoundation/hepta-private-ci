"""Actual local-process framed top-1 exchange, excluding shared model and input fanout."""
if not __debug__:raise RuntimeError('assertions required')
import multiprocessing as mp
import struct,socket
T=10
U=29-T
M=2**28
HEADER=struct.Struct('>32sIHH')
def bits(fields):
    v=used=total=0
    buf=bytearray()
    for z,n in fields:
        if not (0<=z<2**n):raise ValueError('range')
        v=v<<n|z
        used+=n
        total+=n
        while used>=8:
            used-=8
            buf.append(v>>used)
            v&=(1<<used)-1
    if used:buf.append(v<<(8-used))
    return bytes(buf),total

def read(buf,n,widths):
    if len(buf)!=(n+7)//8 or n!=sum(widths):raise ValueError('length')
    v=int.from_bytes(buf,'big')
    pad=len(buf)*8-n
    if v&((1<<pad)-1):raise ValueError('padding')
    v>>=pad
    out=[]
    for k in widths:
        n-=k
        out.append((v>>n)&((1<<k)-1))
    return out

def receive(sock,n):
    b=b''
    while len(b)<n:
        x=sock.recv(n-len(b))
        if not x:raise EOFError('short frame')
        b+=x
    return b

def send(sock,digest,base,items,fields):
    data,n=bits(fields)
    frame=HEADER.pack(digest,base,items,n)+data
    sock.sendall(frame)
    return n,len(frame)

def recv(sock,digest,base,items,widths):
    stamp,k,s,n=HEADER.unpack(receive(sock,HEADER.size))
    if (stamp,k,s)!=(digest,base,items) or n!=sum(widths):raise ValueError('frame')
    return read(receive(sock,(n+7)//8),n,widths)

def batches(panel,size):
    for digest,rows in panel:
        for k in range(0,len(rows),size):
            yield digest,k,rows[k:k+size]

def peer(sock,panel,sizes):
    with sock:
        sock.settimeout(45)
        for size in sizes:
            for digest,k,rows in batches(panel,size):
                s=len(rows)
                if size==0:raise ValueError()
                send(sock,digest,k,s,[(b>>U,T) for b,j in rows])
                req=recv(sock,digest,k,s,[2]*s)
                suffix=[]
                for code,(b,j) in zip(req,rows):
                    if code not in (0,1,2):raise ValueError('opcode')
                    if code==2:suffix.append((b&((1<<U)-1),U))
                    if code:suffix.append((j-16,4))
                if suffix:send(sock,digest,k,s,suffix)

def exchange_all(panel,fn):
    # HIA receives either a full remote max or the relevant endpoint of its
    # coarse range. No whole-logit transfer. The child gets no local scores.
    sizes=(32,128,512)
    remote=[(d,[(b,j) for a,b,i,j in rows]) for d,rows in panel]
    first,second=socket.socketpair()
    first.settimeout(45)
    worker=mp.get_context('spawn').Process(target=peer,args=(second,remote,sizes))
    worker.start()
    second.close()
    results={}
    try:
        for size in sizes:
            total=payload=count=frames=0
            for digest,k,rows in batches(panel,size):
                s=len(rows)
                top=recv(first,digest,k,s,[T]*s)
                if max(top)>M>>U:raise ValueError('bad prefix')
                replies=[];widths=[]
                for (a,_,_,_),v in zip(rows,top):
                    left=v<<U
                    right=min(M,left+(1<<U)-1)
                    op=0 if right<=a else (1 if left>a else 2)
                    replies.append((op,2))
                    if op==2:widths.append(U)
                    if op:widths.append(4)
                n,bytes_sent=send(first,digest,k,s,replies)
                detail=iter(recv(first,digest,k,s,widths) if widths else [])
                payload+=s*T+n+sum(widths)
                total+=HEADER.size+(s*T+7)//8+bytes_sent+((HEADER.size+(sum(widths)+7)//8) if widths else 0)
                frames+=2+int(bool(widths))
                for (a,b,i,j),v,(op,_) in zip(rows,top,replies):
                    rb=(v<<U)+(next(detail) if op==2 else 0)
                    rj=16+(next(detail) if op else 0)
                    if rj>26 or rb>M:raise ValueError('range')
                    decision=fn(a,rb,i,rj)
                    assert decision==(i if a>=b else j)
                    count+=1
            results[size]=dict(rows=count,bits=payload,frames=frames,bytes=total,
                fixed32_bytes=sum(HEADER.size+4*len(rows) for _,_,rows in batches(panel,size)))
    finally:
        first.close()
        worker.join(timeout=50)
    if worker.exitcode!=0:raise RuntimeError('failed remote')
    return results

def tests():
    widths=[2,3,8,19,4]
    values=[1,7,33,345123,2]
    buf,n=bits(zip(values,widths))
    assert read(buf,n,widths)==values
    for bad in [buf[:-1],buf+b'x',buf[:-1]+bytes([buf[-1]|1])]:
        try:read(bad,n,widths)
        except ValueError:pass
        else:raise AssertionError()
