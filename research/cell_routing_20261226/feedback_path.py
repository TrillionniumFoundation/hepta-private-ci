"""One admissible HMCELL3 migration increment relative to a supplied live endpoint."""
from struct import pack,unpack_from
from feedback_readout import Q,S,artifact,reference,wire
from native_entry import WordMachine

MODE=b"HMPA1001"
OUT=336
WORK=256


def inputs(live,goal):
    if len(live)!=240 or len(goal)!=240:
        raise ValueError("HMCELL3 lengths")
    return MODE+live+goal


def unpack_result(payload):
    words=unpack_from("<12Q",payload)
    return words[:4],words[4:8],words[8:],payload[96:]


def weights(model):
    return unpack_from("<36h",model,168)


def gap(live,goal):
    u,v=weights(live),weights(goal)
    return tuple(sum(abs(a-b) for a,b in zip(u[j::4],v[j::4],strict=True))
                 for j in range(4))


class Transition(WordMachine):
    image="71feaef580b40dc1c737494a6be3f4202fe66fb8080c74bc495725118d07186d"

    def propose(self,live,goal):
        code,data=self.invoke(inputs(live,goal),OUT,WORK)
        if code:
            raise ValueError(f"HMCELL3 transition refusal {code}")
        return unpack_result(data)


def path_reference(data,out,work):
    if len(data)!=488 or out<OUT or work<WORK:
        return 1,None
    live,goal=data[8:248],data[248:]
    if data[:8]!=MODE or live[:24]!=artifact(8,4,[0]*108)[:24] or goal[:168]!=live[:168]:
        return 2,None
    for model in live,goal:
        if reference(wire(model,[0]*8),208,256)[0]:
            return 3,None
    # Via the closest common signed prefix, in two monotone segments.
    w=list(weights(live))
    target=weights(goal)
    mid=[0 if a*b<=0 else min((a,b),key=abs) for a,b in zip(w,target,strict=True)]
    for j in range(4):
        left=3
        for stop in (mid,target):
            for i in range(j,36,4):
                use=min(left,abs(stop[i]-w[i]))
                w[i]+=use if stop[i]>w[i] else -use
                left-=use
    new=live[:168]+pack("<36h",*w)
    return 0,pack("<12Q",*gap(live,goal),*gap(new,goal),*gap(live,new))+new
