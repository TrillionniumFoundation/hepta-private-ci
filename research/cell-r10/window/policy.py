"""Constant-size batches. Labels never enter the router."""
import base64,struct,zlib,hashlib,json
from pathlib import Path

def choose(rows,room,accept=lambda a,b,k: a>b and k>0):
    # Rows contain (score, reference buy). Ties keep the reference action.
    out=[b for _,b in rows]
    give=sorted((s,i)for i,(s,b)in enumerate(rows)if b)
    take=sorted((-s,i)for i,(s,b)in enumerate(rows)if not b)
    gain=swaps=0
    for (lo,j),(negative,i)in zip(give,take):
        if not accept(-negative,lo,room-swaps): break
        gain+=-negative-lo
        out[i],out[j]=1,0
        swaps+=1
    return out,swaps,gain

def stream(rows,width,den,accept=None):
    n=used=0; buf=[]
    def flush():
        nonlocal used
        room=n//den-used if den else len(buf)
        out,m,g=choose(buf,room,*([accept] if accept else []))
        assert sum(out)==sum(b for _,b in buf) and 0<=m<=room and g>=0
        used+=m
        yield out,m,g
        buf.clear()
    for row in rows:
        buf.append(row);n+=1
        if len(buf)==width:yield from flush()
    if buf:yield from flush()

def run(tag,raw):
    data=list(struct.iter_unpack('<hB b B',raw))
    ref=sum(x[1] for x in data)
    allrows=[];summary={}
    for seed in range(19):
        if seed==0:order=data
        elif seed<=15:order=[data[i]for i in sorted(range(len(data)),key=lambda i:hashlib.sha256(struct.pack('<II',seed,i)).digest())]
        elif seed==16:order=sorted(data,key=lambda x:x[3])
        else:order=sorted(data,key=lambda x:x[0],reverse=seed==18)
        for w in (1,4,16,64,256,1024):
            for den in (40,10,0):
                b=bytearray();swaps=gross=gain=0
                for out,m,g in stream((r[:2]for r in order),w,den):
                    b.extend(out);swaps+=m;gross+=g
                gain=sum((y-x[1])*x[2]for y,x in zip(b,order))
                assert sum(b)==ref and abs(gain)<=2*swaps
                allrows.append([tag,seed,w,den,swaps,gross,gain,hashlib.sha256(b).hexdigest()])
    for w in (1,4,16,64,256,1024):
        for den in (40,10,0):
            v=[r[6] for r in allrows if r[2:4]==[w,den]]
            summary[str(w)+'/'+str(den)]=[v[0],min(v),max(v),sum(v[1:16]),v[16:]]
    stats=dict(name=tag,n=len(data),count=len(allrows),bought=ref,sha256=hashlib.sha256(json.dumps(allrows,separators=(',',':')).encode()).hexdigest(),gain=summary)
    return allrows,json.dumps(stats,sort_keys=True,separators=(',',':')).encode()

def cloud(tag,compressed):
    _,blob=run(tag,zlib.decompress(base64.b64decode(compressed)))
    Path('result.json').write_bytes(blob)
