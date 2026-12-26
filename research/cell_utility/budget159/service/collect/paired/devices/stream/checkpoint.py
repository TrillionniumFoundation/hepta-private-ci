"""Lossless checkpoints for the precommitted four-stage, five-collector exchange."""
from math import comb,isqrt
from pathlib import Path
import os
from .stream import ALL,M,STOPS,WIDTH,check,prefix,step,unpack,body,encode,decode


def slots(who,rounds,masks):
    check(who in ALL and 1<=rounds<=5 and len(masks)==min(rounds,4))
    last=0
    for r,mask in enumerate(masks):
        check(0<=mask<1<<WIDTH and (r==0 or mask|masks[r-1]==masks[r-1]))
        n=STOPS[r]-last
        last=STOPS[r]
        for peer in ALL:
            if (r==rounds-1 and peer!=who) or (rounds==5 and peer==(who+1)%M):
                continue
            full=peer==who
            limit=(n+1)*comb(n+3,3) if full else comb(n+2,2)
            for j in range(WIDTH):
                if mask>>j&1:
                    yield r,peer,j,full,n,limit


def digit(row,n,full):
    a,b,c,h,s=row
    check(min(row)>=0 and a+b+c==n and c<=h<=n-a and s<=n)
    z=a+(a+c)*(a+c+1)//2
    if not full:
        check((h,s)==(c,0))
        return z
    return (z+comb(a+h+2,3))*(n+1)+s


def expand(z,n,full):
    if full:
        z,s=divmod(z,n+1)
        left,right=0,n+1
        while left+1<right:
            mid=(left+right)//2
            if comb(mid+2,3)<=z:
                left=mid
            else:
                right=mid
        z-=comb(left+2,3)
    total=(isqrt(8*z+1)-1)//2
    a=z-total*(total+1)//2
    c=total-a
    return [a,n-total,c,left-a if full else c,s if full else 0]


def freeze(state):
    i,t,seed,hist,pending=state
    check(len(hist)==t-1 and (pending is None)==(t==5))
    data={}
    masks=[]
    for r,packets in enumerate(hist):
        for actual,epoch,peer,records in packets:
            check(seed==actual and epoch==r)
            data[r,peer]=records
        masks.append(body(data[r,i],True)[0])
    if t<5:
        packed=decode(pending)
        data[t-1,i]=unpack(packed,t-1,True)
        masks.append(packed[0])
    product=1
    word=0
    prev={}
    for r,peer,j,full,n,limit in slots(i,t,masks):
        row=data[r,peer][j]
        old=prev.get((peer,j),[0]*5)
        diff=[x-y for x,y in zip(row,old,strict=True)]
        word+=digit(diff,n,full)*product
        product*=limit
        prev[peer,j]=row
    head=prefix(t,i)+bytes.fromhex(seed)+bytes(masks)
    raw=head+word.to_bytes(((product-1).bit_length()+7)//8,"big")
    check(thaw(i,t,raw)==state)
    return raw


def thaw(i,t,raw):
    header=35+min(t,4)
    check(len(raw)>=header and raw[:3]==prefix(t,i))
    seed=raw[3:35].hex()
    masks=raw[35:header]
    word=int.from_bytes(raw[header:],"big")
    data={}
    prev={}
    product=1
    for r,peer,j,full,n,limit in slots(i,t,masks):
        word,z=divmod(word,limit)
        product*=limit
        diff=expand(z,n,full)
        old=prev.get((peer,j),[0]*5)
        row=[x+y for x,y in zip(diff,old,strict=True)]
        data.setdefault((r,peer),[None]*WIDTH)[j]=row
        prev[peer,j]=row
    check(word==0 and len(raw)-header==((product-1).bit_length()+7)//8)
    hist=[[[seed,r,k,data.get((r,k),[None]*WIDTH)]
           for k in ALL if t<5 or k!=(i+1)%M] for r in range(t-1)]
    pending=None if t==5 else encode(body(data.get((t-1,i),[None]*WIDTH),True))
    return [i,t,seed,hist,pending]


def compact(folder,i,t,message):
    root=Path(folder)
    check(root.is_absolute() and not root.is_symlink() and root.stat().st_uid==os.getuid()
          and not root.stat().st_mode&0o077)
    tag=root/"owner"
    check(tag.read_text()=="paired-v1-"+str(i))
    current=root/str(t)
    packet=current.read_bytes() if t else b""
    prior=thaw(i,t,packet) if t else None
    reply,value=step(message,i,t,prior)
    out=freeze(value) if value is not None else b""
    if out:
        with (root/str(t+1)).open("xb") as f:
            check(f.write(out)==len(out))
    if t:
        current.unlink()
    if t==5:
        tag.unlink()
        root.rmdir()
    return reply,len(packet),len(out)
