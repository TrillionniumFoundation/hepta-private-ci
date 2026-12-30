"""A supplementary, causal gate for a single unambiguous direct service cue.
The inherited state is unchanged. Only the current read address may change.
"""
import woz_cell as cell
from hia_q38 import S,Q


class Explicit:
    def __init__(self,engine):
        self.inner=cell.Bus(engine,True)
        self.e=engine
        self.overrides=0

    def tick(self,signal):
        prior=self.inner.tick(signal)
        hard=(signal.count(Q)==1 and signal.count(0)==2)
        col=int(hard)
        encoded=(0 if prior is None else prior+1,signal.index(Q)+1 if hard else 0)
        y,r=self.e.step(encoded+(0,)*30,((col,col,S,0,0),)+(cell.ZERO,)*19,cell.Z)
        cell.need(not any(r) and not any(y[1:]),"gate")
        owner=y[0]-1 if y[0] else None
        if owner!=prior:
            cell.need(hard,"unexpected change")
            self.overrides+=1
        return owner


def paired(engine):
    trial=cell.Circuit(engine)
    trial.clock["coupled"]=Explicit(engine)
    return trial


def test(e):
    a,b=cell.Circuit(e),paired(e)
    for line in ["A train","What train?","A return train","Book a hotel for two people."]:
        left=a.turn(line,"")["coupled"]
        right=b.turn(line,"")["coupled"]
    cell.need(left=={"train-bookpeople":"2"} and right=={"hotel-bookpeople":"2"},"switch")
    cell.need(a.clock["coupled"].value==b.clock["coupled"].inner.value,"shared clock")
    return b.clock["coupled"].overrides
