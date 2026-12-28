"""Guard checks and independent enumeration for a 256-event prefix."""
from hashlib import sha256
from struct import pack
import json
import random
import sys
import numpy as np

from feedback_experts import ORIGIN
from feedback_readout import Q,S,Readout
from prefix_update import OUT,WORK,Update,answer,brute,frame,head,initial,model,need,state,stats


def audit(image,read):
    op,reader=Update(image),Readout(read)
    count=[0]*4
    moves=[0]*4
    digest=sha256()
    rng=random.Random(933281)

    def one(raw,rc=0,out=OUT,tmp=WORK):
        result=op.invoke(raw,out,tmp,expected=OUT)
        expected=brute(raw,out,tmp)
        code,payload=result
        need(code==rc and result==expected,("mismatch",sum(count),rc,code,expected[0]))
        count[code]+=1
        if not code:
            digest.update(payload)
            st,picks,new=answer(payload)
            diff=head(new)-head(raw[72:312])
            for j,(gain,*triple) in enumerate(picks):
                r=int(np.abs(diff[:,j]).sum())
                need(r==sum(c!=0 for c in triple)<=3 and bool(r)==bool(gain),"budget")
                moves[r]+=1
            n,A,B=state(st)
            need(np.abs(head(new)).sum(0).max()<=3*n,"norm")
            x=[rng.randrange(Q+1) for _ in range(8)]
            a=reader.evaluate(raw[72:312],x)
            b=reader.evaluate(new,x)
            need(max(abs(p-q) for p,q in zip(a["drive"],b["drive"],strict=True))<=3*S,"drift")
            return st,new

    st=initial()
    center=[Q//2]*8
    zero=[0]*4
    packet=frame(ORIGIN,center,zero,st)
    for size in range(1288):
        one(packet[:size],1)
    one(packet+b"X",1)
    for size in (0,1,8,943,944,1072,1311):
        one(packet,1,size)
    for size in (0,1,64,136,143):
        one(packet,1,OUT,size)
    one(packet,0,OUT+23,WORK+32)
    for k in list(range(8))+list(range(72,240)):
        test=bytearray(packet)
        test[k]^=1
        one(bytes(test),2)
    for i in range(8):
        for v in (Q+1,2**64-1):
            x=center.copy()
            x[i]=v
            one(frame(ORIGIN,x,zero,st),2)
    for i in range(4):
        for v in (-Q-1,Q+1,-2**63,2**63-1):
            y=zero.copy()
            y[i]=v
            one(frame(ORIGIN,center,y,st),2)
    for j in range(9):
        w=head(ORIGIN)
        w[j,j%4]=1
        one(frame(model(w),center,zero,st),3)
    for n in (256,2**64-1):
        one(packet[:344]+pack("<Q",n)+packet[352:],2)
    for offset in (352,360,432,992,1000,1280):
        for bad in (-2**63,2**63-1):
            one(packet[:offset]+pack("<q",bad)+packet[offset+8:],2)
    for n in (0,255):
        _,A,B=state(st)
        A=A.copy()
        A[-1,-1]=(n+1)*Q
        for u,v in ((1,0),(1,1),(8,8)):
            a=A.copy()
            a[u,v]+=1
            if u==v==1:
                a[u,v]=Q-1
            one(frame(ORIGIN,center,zero,stats(n,a,B)),2)
    # A true rank-one prefix on the extremal repeated row; choose maximal input heads.
    h=np.array([S,-S]*4+[S],dtype=np.int64)
    y=np.array([Q,-Q]*2,dtype=np.int64)
    x=[Q,0]*4
    bound=stats(255,Q*np.eye(9,dtype=np.int64)+255*np.outer(h,h),255*np.outer(h,y))
    w=head(ORIGIN)
    w[0]=[765,-765,765,-765]
    one(frame(model(w),x,y.tolist(),bound))
    w[8,0]=1
    one(frame(model(w),x,zero,bound),3)
    # Prefix at the word rounding half. Equal objectives retain the active word.
    tie,kept=one(frame(ORIGIN,center,[S,-S,0,0],st))
    need(kept==ORIGIN,"ties")
    for d in (1,2,3):
        _,picked=one(frame(ORIGIN,center,[2*S*d,-2*S*d]*2,st))
        need(head(picked)[-1].tolist()==[d,-d]*2,"bias")
    active=ORIGIN
    prior=st
    for i in range(256):
        x=[rng.randrange(Q+1) for _ in range(8)]
        label=[rng.randrange(-18*S,18*S+1) for _ in range(4)]
        prior,active=one(frame(active,x,label,prior))
    one(frame(active,center,zero,prior),2)
    need(all(moves) and all(count),"coverage")
    return dict(image=op.image,readout=reader.image,returns=count,moves=moves,
                evaluated_columns=4*count[0],candidates=4*count[0]*1159,
                path=sha256(prior+active).hexdigest(),outputs=digest.hexdigest())


if __name__=="__main__":
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=2))
