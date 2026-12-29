"""Full-width 0.1B model and small controls. No random generator, trial table or outcome law."""
import numpy as np

from .birth import BASE,need,pack,unpack
from ..renewal_evidence_20261228.closed_loop import Resident
from ..renewal_evidence_20261228.program import AMPLITUDE,CONTRAST,FAST,SLOW,encode
from ..renewal_evidence_20261228.runtime import scan


class FullWidth(Resident):
    """The actual seven-head forward reads the installed CTRL and ACT tensors at every tick."""
    def initialize(self):
        need(self.identity==BASE and self.size=="0.1B","wrong parent")
        self.load()
        self.original = np.stack([self.weight("heads."+k+".weight") for k in ("CTRL","ACT")])
        self.directions = np.stack([self.weight("heads."+k+".weight") for k in ("MEM","LEARN")])
        self.base = pack(self.original,np.full(2,.25,"<f4"))

    def install(self,blob,external):
        heads,coef = unpack(blob)
        for name,w in zip(("CTRL","ACT"),self.original if external else heads,strict=True):
            self.saved["heads."+name+".weight"] = w.copy()
        self.used.clear()
        self.external = external
        self.gain = coef-.25
        self.state = None

    def score(self,obs,fee,legal):
        x = encode(obs[:,None],abs(obs[:,None]),fee[:,None],legal[:,None])
        _,roles,self.state = self.forward(x,self.state)
        act = roles["ACT"][:,0]
        ctrl = roles["CTRL"][:,0]
        if self.external:
            fast,slow = self.gain
            add = roles["LEARN"][:,0]*fast+roles["MEM"][:,0]*(fast+slow)
            act = act+add
            ctrl = ctrl+add
        return act,ctrl


class Small:
    def __init__(self,n,mode,coef):
        need(mode in ("compact","compact_bonus","compact_child","ema","beta"),"unknown policy")
        self.mode = mode
        self.coef = coef
        self.ema = np.full((n,4),.5)
        self.visits = np.zeros((n,4))
        self.successes = np.zeros((n,4))
        self.state = {}

    def score(self,obs,fee,legal):
        seen = abs(obs)
        self.visits += seen
        self.successes += obs>0
        self.ema += .2*seen*((obs>0)-self.ema)
        if self.mode=="beta":
            score = (1.+self.successes)/(2.+self.visits)
        elif self.mode=="ema":
            score = self.ema
        else:
            total = np.zeros_like(obs)
            for j,clock in enumerate((FAST,SLOW)):
                timer = np.float32(np.log((clock-.05)/(1-clock)))+4*(seen-1)
                for sign in (1,-1):
                    key = (j,sign)
                    x,state = scan((AMPLITUDE*sign*obs)[:,None],timer[:,None],self.state.get(key))
                    self.state[key] = state
                    total += sign*x[:,0]*(self.coef[j] if self.mode=="compact_child" else 1)
            score = .5+(.5 if self.mode=="compact_child" else .125)*total/CONTRAST
        net = score-fee
        if self.mode=="compact_bonus":
            net = net+.4/np.sqrt(1+self.visits)
        return net,net
