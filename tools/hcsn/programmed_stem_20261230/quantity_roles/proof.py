"""Check every control word including impossible input combinations and local interventions."""
import numpy as np
from role_field import Bank,actor_index,memory_index

def proof(bits):
    bank=Bank(bits)
    a_count=0
    for i in range(2048):
        b=[(i>>j)&1 for j in range(11)]
        assert i==actor_index(*b)
        comp,l,r,x,y,total,gt,lt,both,axes,identity=b
        request=(x,y,total)
        data=(l,r,both)
        valid=bool(identity and axes and request.count(1)==1)
        if comp:valid &= data.count(1)==1 and gt!=lt
        else:valid &= data==(1,1,0) and not (gt or lt)
        w=bank.fetch(i)
        assert bool(w)==valid
        if valid:
            a_count+=1
            assert w&3==1+request.index(1)
            assert (w>>2)&7==(1+data.index(1) if comp else 4)
            assert w>>5==((8 if gt else 9) if comp else 0)
    m_count=0
    for i in range(2048,2560):
        b=[(i>>j)&1 for j in range(9)]
        have={j for j in range(3) if b[j]}
        ev=(i>>3)&7
        req=(i>>6)&3
        assert i==memory_index(i&7,ev,req,b[8])
        valid=bool(b[8] and ev and len(have)!=2)
        state=set(have)
        update=[0,0,0]
        close=False
        if 1<=ev<=3:
            update[ev-1]=1
            state.add(ev-1)
            if len(state)==2:state=set(range(3));close=True
        elif ev:
            valid &= bool(have-{0})
            delta=[0,-1,1] if ev in (4,6) else [0,1,-1]
            for j in have-{0}:update[j]={-1:3,1:2}[delta[j]]
        valid &= not req or req-1 in state
        w=bank.fetch(i)
        assert bool(w)==valid
        if valid:
            m_count+=1
            assert w&7==sum(1<<j for j in state)
            assert [(w>>(3+2*j))&3 for j in range(3)]==update
            assert (w>>9)&1==close and w>>10==req
    rejects=[]
    for key,m in [("flip",bits.copy()),("swap",np.roll(bits,28)),("truncate",bits[:-1]),
                  ("dtype",bits.astype("i1")),("shape",bits.reshape(-1,28))]:
        if key=="flip":m[12]^=1
        try:Bank(m)
        except ValueError:rejects.append(key)
        else:raise AssertionError("bad field")
    return dict(addresses=len(bank.read),actor_valid=a_count,storage_valid=m_count,
                invalid=2560-a_count-m_count,bad_inputs=rejects)
