"""Constrained online readout edit. State, label access and scheduling remain caller-owned."""
from struct import pack,unpack,unpack_from
from native_entry import WordMachine
from feedback_readout import Q,S,STRICT,artifact,readback,reference,wire

MODE=b"HMFT1001"
OUT=544
WORK=256
NO_CHANGE=9


def request(model,state,goals):
    return wire(model,state,MODE)+pack("<4q",*goals)


def decode(answer):
    before=readback(answer[:208],4)
    changes=tuple(unpack_from("<3q",answer,208+24*j) for j in range(4))
    return before,changes,answer[304:]


class Train(WordMachine):
    image="c40b2aca278755ff806bc0f32dabe6e29f45f3953526e755ffdb3f1d6525cb0c"

    def advance(self,model,state,goals):
        code,data=self.invoke(request(model,state,goals),OUT,WORK)
        if code:
            raise ValueError(f"HMCELL3 training refusal {code}")
        return decode(data)


def brute(data,out=OUT,work=WORK):
    """Recompute every candidate from scratch with unbounded Python integers."""
    if len(data)!=344:
        return 1,None
    if data[:8]!=MODE or unpack_from("<HH",data,84)!=(8,4):
        return 2,None
    original=data[72:312]
    state=unpack_from("<8Q",data,8)
    goals=unpack_from("<4q",data,312)
    code,base=reference(wire(original,state,STRICT),208 if out>=OUT else 0,work)
    if code in (1,2):
        return code,None
    if max(map(abs,goals))>Q:
        return 2,None
    if code:
        return code,None
    weights=unpack_from("<108h",original,24)
    logits=readback(base,4)["logits"]
    changed=list(weights)
    events=[]
    for j,target in enumerate(goals):
        row,delta,best=NO_CHANGE,0,0
        for i in range(9):
            pos=72+4*i+j
            for move in (-1,1,-2,2,-3,3):
                w=list(weights)
                w[pos]+=move
                if w[pos]<-32768 or w[pos]>32767:
                    continue
                rc,answer=reference(wire(artifact(8,4,w),state),208,256)
                if rc==3:
                    continue
                if rc!=0:
                    raise ArithmeticError("reference frame")
                score=readback(answer,4)["logits"][j]
                gain=(target-logits[j])**2-(target-score)**2
                if gain>best:
                    row,delta,best=i,move,gain
        if row!=NO_CHANGE:
            changed[72+4*row+j]+=delta
        events.append(pack("<3q",row,delta,best))
    return 0,base+b"".join(events)+artifact(8,4,changed)
