"""Numeric paths with no live service, ownership, deletion, or scheduling authority."""
from hashlib import sha256
import json
from pathlib import Path
import random
from struct import pack
import sys
from feedback_path import OUT,WORK,Transition,gap,inputs,path_reference,unpack_result
from feedback_readout import Q,S,Readout,artifact
from feedback_train_checks import audit,check


def run(path,train,read,record):
    machine=Transition(path)
    reader=Readout(read)
    seen=sha256()
    status=[0]*4
    trials=[]
    rng=random.Random(795280)
    endpoint=[]
    rerun=audit(train,read,endpoint.append)
    check(json.loads(json.dumps(rerun))==json.loads(Path(record).read_bytes()),"training replay")
    check(len(endpoint)==1 and sha256(endpoint[0]).hexdigest()==
          "df59b1988ad3dc32f62be15f32686325ed19617110e81464962052e14385b7ba","endpoint")
    eye=[S*int(i%9==0 and i<64) for i in range(72)]
    zero=artifact(8,4,eye+[0]*36)
    final=endpoint[0]
    def compare(frame,code=0,size=OUT,scratch=WORK):
        got=machine.invoke(frame,size,scratch,expected=OUT)
        want=path_reference(frame,size,scratch)
        check(got==want and got[0]==code,("path",sum(status),got[0],want[0],code))
        status[code]+=1
        if not code:
            seen.update(got[1])
            return unpack_result(got[1])
    def evaluate(start,end,tag=None):
        d=gap(start,end)
        limit=(max(d)+2)//3
        x=start
        trace=sha256()
        for i in range(limit):
            before,after,spent,candidate=compare(inputs(x,end))
            check(before==gap(x,end) and after==tuple(max(0,t-3) for t in before),"distance")
            check(spent==tuple(min(3,t) for t in before) and spent==gap(x,candidate),"budget")
            state=[rng.randrange(Q+1) for _ in range(8)]
            a=reader.evaluate(x,state)
            b=reader.evaluate(candidate,state)
            check(max(abs(u-v) for u,v in zip(a["drive"],b["drive"],strict=True))<=3*S,"drive")
            check(candidate[:168]==start[:168] and candidate!=x and
                  ((candidate==end)==(i+1==limit)),"monotone")
            x=candidate
            trace.update(x)
        check(x==end and compare(inputs(x,end))==((0,)*4,)*3+(x,),"stable")
        if tag:
            trials.append(dict(tag=tag,initial=d,steps=limit,trace=trace.hexdigest()))
        return limit

    packet=inputs(zero,final)
    for n in range(len(packet)):
        compare(packet[:n],1)
    compare(packet+b"1",1)
    for n in (0,1,95,96,239,240,335):
        compare(packet,1,size=n)
    for n in (0,1,71,128,224,255):
        compare(packet,1,scratch=n)
    for k in list(range(32))+list(range(248,416)):
        m=bytearray(packet)
        m[k]^=128
        compare(bytes(m),2)
    compare(packet,size=OUT+9,scratch=WORK+7)
    for first in (eye,[0]*72):
        cap=S if first==eye else 2*S
        old=artifact(8,4,first+[0]*36)
        bad=artifact(8,4,first+[cap+1]+[0]*35)
        compare(inputs(old,bad),3)
        compare(inputs(bad,old),3)
        compare(inputs(bad,bad),3)
    check(evaluate(zero,final,"from initial")==35 and evaluate(final,zero,"to initial")==35,
          "sample endpoint")
    # Growing the low index first would violate BOTH bounds.
    old=artifact(8,4,eye+[0]*28+[S]*4+[0]*4)
    target=artifact(8,4,eye+[S]*4+[0]*32)
    evaluate(old,target,"saturated exchange")
    # Full-range signed bias plus the largest possible non-bias L1 when R=0.
    old=artifact(8,4,[0]*72+[-2*S]*4+[0]*28+[-32768]*4)
    target=artifact(8,4,[0]*72+[2*S]*4+[0]*28+[32767]*4)
    check(evaluate(old,target,"maximal signed reversal")==27307,"maximal path")
    steps=0
    for case in range(96):
        first=[rng.randrange(-4096,4097) for _ in range(72)]
        a=[rng.randrange(-11,12) for _ in range(36)]
        b=[rng.randrange(-11,12) for _ in range(36)]
        if case%8==0:
            b[::4]=a[::4]
        steps+=evaluate(artifact(8,4,first+a),artifact(8,4,first+b))
    check(status[0]==sum(t["steps"] for t in trials)+steps+101,"accounting")
    return dict(train_endpoint=rerun["final_model"],path_image=machine.image,
                calls=status,paths=trials,random_paths=96,random_steps=steps,
                checked_transitions=sum(a["steps"] for a in trials)+steps,
                payload_sha256=seen.hexdigest())


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),indent=2,sort_keys=True))
