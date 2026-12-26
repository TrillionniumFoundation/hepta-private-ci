"""Host callbacks for approved, already projected activity. Caller owns permission and outcome."""
from dataclasses import dataclass,field

import numpy as np

from pipe_model import NO_CHOICE, Op
from prefix import ACTIONS, require


def tool(d,method,name):
    # Only the method and a pre-approved tool alias may be selected by the caller.
    require(method=="tools/call" and type(name) is str and name in ACTIONS[d][1:],"unknown tool")
    return ACTIONS[d].index(name)


def outcome(success,granted,censored):
    require(type(granted) is bool and type(censored) is bool and
            (success is None or type(success) is bool),"typed outcome")
    if censored:
        require(success is None,"ambiguous terminal")
        return Op.CENSORED
    if success is None:
        return Op.UNRESOLVED
    if not success:
        return Op.FAILED
    return Op.LEARN if granted else Op.NOT_GRANTED


@dataclass
class Trial:
    generation: int
    digest: bytes
    labels: bytearray = field(default_factory=bytearray)
    awaiting: bool = False
    sealed: bool = False


class Host:
    def __init__(self,domain,channel):
        require(domain in ACTIONS,"domain")
        self.domain,self.transport = domain,channel
        self.pending = {}
        self.label_bytes = 0

    def start(self,key,*,may_predict):
        require(may_predict is True and type(key) is int and key not in self.pending, "predict permission")
        g,choice,h = self.transport.send(Op.OPEN,key)
        require(choice==NO_CHOICE,"open")
        self.pending[key] = Trial(g,h)
        return g,h

    def before(self,key,features):
        trial = self.pending[key]
        require(not trial.awaiting and not trial.sealed, "pending label")
        require(isinstance(features,np.ndarray) and features.shape==(64,) and
                features.dtype==np.uint8 and features.max()<=1,"projection")
        raw = np.packbits(features,bitorder="little").tobytes()
        g,choice,h = self.transport.send(Op.PREFIX,key,len(trial.labels),raw)
        require((g,h)==(trial.generation,trial.digest) and choice<len(ACTIONS[self.domain]),
                "stale response")
        trial.awaiting = True
        return choice

    def observed(self,key,*,method=None,name=None):
        trial = self.pending[key]
        require(trial.awaiting and not trial.sealed,"unpaired demonstration")
        code = 0 if (method,name)==(None,None) else tool(self.domain,method,name)
        trial.labels.append(code)
        trial.awaiting = False

    def finish(self,key,*,success,granted,censored=False):
        trial = self.pending[key]
        require(not trial.awaiting,"incomplete")
        op = outcome(success,granted,censored)
        require(op!=Op.UNRESOLVED or not trial.sealed,"pending")
        data = bytes(trial.labels) if op==Op.LEARN else b""
        g,choice,h = self.transport.send(op,key,len(trial.labels),data)
        require(choice==NO_CHOICE,"terminal")
        self.label_bytes += len(data)
        if op==Op.UNRESOLVED:
            trial.sealed = True
        else:
            trial.labels.clear()
            del self.pending[key]
        return g,h

    def cancel(self,key):
        trial = self.pending[key]
        ack = self.transport.send(Op.CANCEL,key,len(trial.labels)+int(trial.awaiting))
        trial.labels.clear()
        del self.pending[key]
        return ack

    def forget(self,key):
        ack = self.transport.send(Op.WITHDRAW,key)
        for trial in self.pending.values():
            trial.labels.clear()
        self.pending.clear()
        return ack
