"""In-memory basis, active-age disambiguation, tie, carry and malformed-input tests."""
from pathlib import Path
import ctypes as ct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from age_runtime import check,save
from age_native import build
from age_fields import Q,sources,Struct
from age_oracle import Bridge,exact_step


def encode(rows,reward):
    layout = Struct("<%dQ"%len(rows))
    return b"".join(layout.pack(*a) for a in [*rows,reward])


def checks(fn):
    basis = 0
    bad = []
    specials = []
    for meta,L,split,field,p,r,_,_,_ in sources():
        m,n = len(r),8*L+4
        bridge = Bridge(fn,field,m,split)
        for i in range(m):
            x = [0]*m
            x[i] = Q
            seen = bridge.activate(x,0,0)
            check(seen[:m]==p[i] and seen[m:2*m]==p[i] and not any(seen[2*m:3*m]))
            check(seen[-5:]==(0,r[i],0,r[i],0))
            if i==n:
                check(seen[n+1]==Q and not seen[-4],"no age reward")
            basis += 1
        if meta["key"].startswith("moment"):
            # R1 is strictly positive in at least one active row.
            reject_mode = Bridge(fn,field,m,0)
            try:
                reject_mode.activate(x,0,0)
            except ValueError:
                bad.append(meta["key"]+"_old_mode")
            else:
                raise AssertionError("mode")
        if split or not meta["key"].startswith("m0"):
            continue
        x = [Q//2,Q//2]+[0]*(m-2)
        rows = list(map(list,p))
        values = list(r)
        rows[0] = [1,Q-1]+[0]*(m-2)
        rows[1] = [0,Q]+[0]*(m-2)
        values[0] = values[1] = 0
        seen = Bridge(fn,encode(rows,values),m,0).activate(x,0,0)
        expect,_,tied,_ = exact_step(x,rows,values,0)
        check(seen==expect and tied and seen[:2]==(1,Q-1))
        rows[0][0],rows[0][n],values[0] = 0,1,1
        seen = Bridge(fn,encode(rows,values),m,0).activate(x,Q,Q-1)
        expect = exact_step(x,rows,values,Q*Q+Q-1)[0]
        check(seen==expect and seen[-2:]==(Q+1,Q//2-1))
        specials.append(dict(m=m,tie_first=True,carry=True))
        good = [*x,0,0,0]
        def reject(name,w=field,s=good,short=0,dest=0):
            raw = bridge.inputs.pack(*s)
            sentinel = bytes([0x5a])*bridge.outputs.size
            output = ct.create_string_buffer(sentinel,len(sentinel))
            rc = fn(w,len(w),raw,len(raw)-short,output,len(output)-dest)
            check(rc==1 and output.raw==sentinel,name)
            bad.append(meta["key"]+"_"+name)
        reject("width",w=field[:-8])
        reject("state_width",short=8)
        reject("output_width",dest=8)
        for name,k,v in (("mode",m,2),("cum_hi",m+1,48*Q+1),("cum_lo",m+2,Q),
                         ("sum",0,1),("u64",1,2**64-1)):
            sample = good.copy()
            sample[k] = v
            reject(name,s=sample)
        for name,i,j in (("age",n,n+2),("reset",m-2,0),("sink",m-1,0),("skip",0,n+2)):
            copy = list(map(list,p))
            copy[i] = [int(z==j)*Q for z in range(m)]
            rates = list(r)
            rates[i] = 0
            reject(name,w=encode(copy,rates))
        for name,i in (("reward",0),("aged_reward",n)):
            rates = list(r)
            rates[i] += 1
            reject(name,w=encode(p,rates))
        for name,v in (("row_mass",p[0][0]+1),("entry",2**64-1)):
            copy = list(map(list,p))
            copy[0][0] = v
            reject(name,w=encode(copy,r))
    return dict(basis=basis,rejected=bad,specials=specials)


if __name__=="__main__":
    with build() as (fn,receipt):
        data = dict(build=receipt,tests=checks(fn))
        save("CONTROLS.json",data)
        print(data["tests"]["basis"],len(data["tests"]["rejected"]))
