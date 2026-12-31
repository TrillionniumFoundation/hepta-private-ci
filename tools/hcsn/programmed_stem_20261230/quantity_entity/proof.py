"""Check every field word against semantic truth, including invalid permutations."""
import numpy as np
from entity_field import EntityBank,address,selection
def prove(bits):
    e=EntityBank(bits)
    # each route is (device, needed secondary participant, effect A, effect B, relation).
    facts=[(0,0,8,0,0),(0,0,9,0,0),(0,0,10,0,0),(0,1,10,9,0),(0,1,9,10,0),
           (1,0,1,0,0),(1,0,2,0,0),(1,0,3,0,0),(1,0,4,0,0),(1,0,5,0,0),
           (1,1,5,4,0),(1,1,12,4,0),(0,1,11,11,8),(0,1,11,11,9),(0,1,11,11,12)]
    events=selectors=0
    for i in range(2048):
        op=i&15
        d,a,b,same,t,v,c=[(i>>j)&1 for j in range(4,11)]
        assert address(op,d,a,b,same,t,v,c)==i
        target=(d,0,12,0,0) if op==15 else facts[op]
        legal=bool(a and v and t and c and not same and (d,b)==target[:2])
        w=e.lookup(i)
        assert bool(w)==legal
        if legal:
            events+=1
            assert (w&15,(w>>4)&15,w>>8)==target[2:]
    for i in range(2048,2560):
        kind=i&7
        n=(i>>3)&3
        valid,create,focus,rank=[(i>>j)&1 for j in range(5,9)]
        assert selection(kind,n,valid,create,focus,rank)==i
        named=(2*create,1,0,0)[n]
        actions=(named,int(n==1),3*int(n==2),4*int(n==2),5*int(rank and n>0),
                 6*int(focus and n>0),7*int(not create and n>0),0)
        w=e.lookup(i)
        assert w==valid*actions[kind]
        selectors+=bool(w)
    for n in range(3,13):
        for k in range(8):
            assert selection(k,n,1,0,1,1)==selection(k,3,1,0,1,1)
    failed=[]
    for name,x in [("truncated",bits[:-1]),("u32",bits.astype("u4")),("swap",np.roll(bits,28)),
                   ("reshape",bits.reshape(-1,28)),("flip",bits.copy())]:
        if name=="flip":x[100]^=1
        try:EntityBank(x)
        except ValueError:failed.append(name)
        else:raise AssertionError("wrong field accepted")
    return dict(rows=len(e.seen),events=events,selectors=selectors,rejections=2560-events-selectors,bad=failed)
