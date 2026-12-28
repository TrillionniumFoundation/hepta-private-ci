"""Exhaustive per-column replay and boundary tests for the fixed HMCELL3-8-4 editor."""
from hashlib import sha256
import json
import random
from struct import pack,unpack_from
import sys

from feedback_readout import Q,S,Readout,artifact
from feedback_train import OUT,WORK,NO_CHANGE,Train,brute,decode,request


def check(ok,msg):
    if not ok:
        raise ArithmeticError(msg)


def audit(trainer,reader,capture=None):
    train,read=Train(trainer),Readout(reader)
    rng=random.Random(285285)
    totals=[0]*4
    updates=[0]*10
    by_step=[0]*7
    results=sha256()
    aggregate=0
    witness=[]

    def run(data,rc=None,out=OUT,work=WORK,tag=None):
        nonlocal aggregate
        actual=train.invoke(data,out,work,expected=OUT)
        ref=brute(data,out,work)
        code,payload=actual
        check(actual==ref and (rc is None or code==rc),("call",sum(totals),code,ref[0],rc,tag))
        totals[code]+=1
        if code:
            return
        results.update(payload)
        model=data[72:312]
        state=unpack_from("<8Q",data,8)
        goals=unpack_from("<4q",data,312)
        before,moves,after=decode(payload)
        check(before==read.evaluate(model,state),"old scores")
        revised=read.evaluate(after,state)
        check(model[:168]==after[:168] and revised["eligible"]==1,"frozen encoder or gain")
        old=unpack_from("<36h",model,168)
        new=unpack_from("<36h",after,168)
        for j,(row,delta,decrease) in enumerate(moves):
            diff=[v-w for w,v in zip(old[j::4],new[j::4],strict=True)]
            check(sum(map(abs,diff))<=3 and sum(bool(t) for t in diff)<=1,"radius")
            check((row==NO_CHANGE and delta==decrease==0 and not any(diff)) or
                  (row<9 and delta and delta==diff[row] and decrease>0),"move")
            check(decrease==(goals[j]-before["logits"][j])**2-
                  (goals[j]-revised["logits"][j])**2,"loss")
            updates[row]+=1
            by_step[delta+3]+=1
            aggregate+=decrease
        # Check other inputs against the uniform upper bound as an additional diagnostic.
        for extra in ([0]*8,[Q]*8,[rng.randrange(Q+1) for _ in range(8)]):
            x=read.evaluate(model,extra)
            y=read.evaluate(after,extra)
            check(max(abs(a-b) for a,b in zip(x["drive"],y["drive"],strict=True))<=3*S,
                  "drive displacement")
        if tag:
            witness.append(dict(tag=tag,moves=moves,old=before["logits"],new=revised["logits"]))
        return after,moves

    half=[Q//2]*8
    blank=[0]*108
    eye=[S*(i%9==0 and i<64) for i in range(72)]+[0]*36
    def msg(w=eye,x=half,g=(0,)*4):
        return request(artifact(8,4,w),x,g)
    packet=msg()
    for n in range(len(packet)):
        run(packet[:n],1)
    run(packet+b"\x00",1)
    for n in (0,1,207,208,303,304,543):
        run(packet,1,out=n)
    for n in (0,1,64,127,128,191,192,255):
        run(packet,1,work=n)
    for offset in (0,7,72,79,80,82,84,86,88,91,92,95):
        bad=bytearray(packet)
        bad[offset]^=128
        run(bytes(bad),1 if offset>=92 else 2)
    for i in range(8):
        for z in (Q+1,2**64-1):
            x=half.copy()
            x[i]=z
            run(msg(x=x),2)
    for j in range(4):
        for z in (Q+1,-Q-1,-2**63,2**63-1):
            g=[0]*4
            g[j]=z
            run(msg(g=g),2)
    same,moves=run(packet,0,out=OUT+16,work=WORK+13,tag="no-op")
    check(same==packet[72:312] and moves==((9,0,0),)*4,"zero")
    _,moves=run(msg(eye,[Q]*8,(S,-S,3*S,-3*S)),0,tag="equal hidden and bias")
    check([z[:2] for z in moves]==[(0,1),(0,-1),(0,3),(0,-3)],"tie by row")
    _,moves=run(msg(blank,half,(S//2,-S//2,S*3//2,-S*3//2)),0,tag="half steps")
    check([z[:2] for z in moves]==[(9,0),(9,0),(8,1),(8,-1)],"tie by magnitude")
    for col,cap in ((S,S),(2*S,S//2),(0,2*S)):
        w=blank.copy()
        w[0],w[64],w[72]=col,S//2,cap
        tag={S:"both",2*S:"gain",0:"noise"}[col]
        # Use a small positive activation, so bias is strictly worse than the forbidden +1.
        if col==0:
            run(msg(w,half,[cap*(S//2)+S//2,0,0,0]),2)
        w[64]=S//4
        g=[cap*(S//4)+S//4,0,0,0]
        _,moves=run(msg(w,half,g),0,tag=tag+" equality")
        check(moves[0]==(9,0,0),"inadmissible improvement")
        w[72]+=1
        run(msg(w),3)
    for sign in (-1,1):
        w=blank.copy()
        w[104:]=[-32768 if sign<0 else 32767]*4
        run(msg(w,[Q]*8,[-sign*Q]*4),0,tag="signed endpoint "+str(sign))
        w=[-32768 if sign<0 else 32767]*72+[0]*36
        run(msg(w,[Q if sign>0 else 0]*8,[Q,-Q,Q,-Q]),0,tag="extreme first layer "+str(sign))
    for i in range(224):
        bound=(24,256,1024,4096,8192,32768)[i%6]
        w=[rng.randrange(-bound,bound) for _ in range(72)]
        bound2=(2,16,64,256,32768)[i%5]
        w.extend(rng.randrange(-bound2,bound2) for _ in range(32))
        w.extend(rng.randrange(-32768,32768) for _ in range(4))
        x=[rng.randrange(Q+1) for _ in range(8)]
        g=[rng.randrange(-Q,Q+1) for _ in range(4)]
        run(msg(w,x,g))
    # Causal replay. Targets near existing scores exercise small deltas and every row.
    model=artifact(8,4,eye)
    start=model
    for i in range(256):
        x=[rng.randrange(Q+1) for _ in range(8)]
        z=read.evaluate(model,x)["logits"]
        g=[max(-Q,min(Q,s+rng.randrange(-3*S,3*S+1))) for s in z]
        model,moves=run(request(model,x,g),0)
    a,b=[unpack_from("<36h",m,168) for m in (start,model)]
    jump=[sum(abs(x-y) for x,y in zip(a[j::4],b[j::4],strict=True)) for j in range(4)]
    check(all(updates) and all(by_step) and max(jump)>3,"coverage or displacement")
    if capture is not None:
        capture(model)
    return dict(editor_calls=totals,candidates=totals[0]*216,rows_or_stay=updates,
                deltas_minus3_to_3=by_step,loss_decrease=aggregate,examples=witness,
                trajectory_steps=256,final_to_initial_l1=jump,extra_state_checks=3*totals[0],
                readout_calls=8*totals[0]+256,final_model=sha256(model).hexdigest(),
                payload_sha256=results.hexdigest(),train_image=train.image,readout_image=read.image)


if __name__=="__main__":
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=2))
