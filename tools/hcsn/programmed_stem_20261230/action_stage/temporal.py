"""Post-freeze exact finite-state reduction of the two Q24 clocks, not a new predictor."""
import json
from neuron import Motor, Q, P
from suite import verify
from split import check


def audit():
    frozen=verify()
    check(P["rates"]==[Q//2,Q//8] and Q==2**24,"assumptions")
    core=Motor()
    def chain(x,history):
        for pulse in history:
            x=core.update(x,pulse,True)
        return x
    # Both updates are monotone. Endpoint states suffice for every possible
    # history preceding these three events (and overapproximate reachable states).
    report=[]
    for key in range(8):
        pulses=[(key >> j)&1 for j in (0,1,2)]
        lo=chain((0,0),pulses)
        hi=chain((Q-1,Q-1),pulses)
        for f,s in [lo,hi]:
            check((f>=Q//8 and s>=Q//16)==bool(key),"readback")
            check((f>=Q//2)==bool(key&4),"pending")
        check(lo[0]==key*(Q//8) and hi[0]==(key+1)*(Q//8)-1,"fast range")
        report.append(dict(pulses=pulses,lo=lo,hi=hi,active=bool(key),pending=bool(key&4)))
    return dict(frozen=frozen,updates=core.transitions,bounds=report)

if __name__=="__main__":print(json.dumps(audit(),sort_keys=True,indent=2))
