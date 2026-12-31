"""Boundary tests on copies. No input field or upstream row is altered."""
from pathlib import Path
import ctypes as ct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from entry_runtime import save
from entry_common import (inputs,matrix,M,N,Q,STATE,ROW,MODES,DRIFTS,enter,check,
                          exact_step,Bridge)
from entry_native import build


def exercise(fn,direct,fields):
    failed = {}
    tested = 0
    for name in MODES:
        for i in range(len(DRIFTS)):
            field,p,r = matrix(fields,name,i)
            bridge = Bridge(fn,field,M,1)
            # A valid dynamic row may put all its mass in R1 or in the tail.
            for j in [0,12,51,52,53,58,-1]:
                x = [Q*int(z==j) for z in range(M)]
                if j==-1:
                    x[7]=x[53]=Q//8
                    x[52]=Q//4
                    x[58]=Q//2
                hit = x[N]+x[N+1]
                state = enter(direct,field,ROW.pack(*x,hit))
                nxt = bridge.activate(state[:M],state[-2],state[-1])
                require = exact_step(x,p,r,hit*Q)[0]
                check(nxt==require)
                if j==52:
                    check(nxt[53]==Q and nxt[-5:]==(0,0,0,Q,0))
                tested += 1
            def reject(label,row,weights=field,size=STATE.size):
                buf = ct.create_string_buffer(bytes([165])*STATE.size,STATE.size)
                rc = direct(weights,len(weights),row,len(row),buf,size)
                check(rc==1 and buf.raw==bytes([165])*STATE.size,label)
                failed[label] = failed.get(label,0)+1
            reference = ROW.pack(*p[0],r[0])
            reject("short_row",reference[:-8])
            reject("long_row",reference+b"\0"*8)
            reject("short_state",reference,size=STATE.size-8)
            reject("truncated_matrix",reference,field[:-8])
            reject("broken_transition",reference,b"\xff"*8+field[8:])
            reject("bad_reward",ROW.pack(*p[0],r[0]+1))
            reject("empty",bytes(ROW.size))
            reject("whole_plus_one",ROW.pack(Q+1,*([0]*59)))
            reject("max_word",ROW.pack(2**64-1,*([0]*59)))
            for j in range(54,58):
                reject("skip_"+str(j),ROW.pack(*[Q*int(z==j) for z in range(M)],0))
    check(all(v==20 for v in failed.values()))
    return dict(confirmed=tested,rejected=failed)


if __name__=="__main__":
    fields,_,_ = inputs()
    with build() as (fn,direct,receipt):
        data = exercise(fn,direct,fields)
    print(data,flush=True)
    save("INTERFACE.json",dict(build=receipt,tests=data))
