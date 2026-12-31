"""A second manual treatment of closures and phrase-level timing."""
import numpy as np
from synth import Engine,cascade,RATE,organ


def edit(h):
    p=h.cfg['phones']
    p[11]=[272,1510,2720,3450,.44,.009,1010,380]
    p[5]=[354,1270,2430,3380,.31,.19,3870,1560]
    p[14]=[460,1920,2570,3430,.96,.012,1920,870]
    p[8]=[510,1720,2470,3470,0.,.12,2370,1420]
    p[22]=[335,1790,2760,3480,.22,.22,3540,1080]
    p[24]=[370,960,2700,3380,.48,.008,1610,700]
    h.phones[1]=[(9,56),(16,96),(11,84)]
    h.phones[2]=[(6,32),(8,28),(21,144)]
    h.phones[3]=[(3,76),(10,40),(12,160)]
    h.phones[9]=[(11,56),(18,84),(13,56),(11,72)]
    h.phones[10]=[(9,52),(14,104),(13,32),(0,44),(6,12)]
    h.phones[11]=[(8,44),(25,88),(24,76),(0,36),(22,16)]
    h.phones[12]=[(5,72),(19,76),(13,56),(23,36),(22,20)]
    h.phones[13]=[(22,20),(13,52),(11,72),(18,88),(13,52),(23,28),(22,20)]
    h.cfg.update(transition_ms=18,pitch_hz=(126,13,-27))


class Flow(Engine):
    def __init__(self,h,kind):
        super().__init__(h,'compact' if kind=='short' else 'both')
        self.mode=kind
        if kind=='short':
            self.h.phones=[[(i,max(8,4*round(.82*n/4))) for i,n in row] for row in self.h.phones]
        else:
            edit(self.h)
        self.filter=kind=='release'

    def render(self,line):
        if self.mode in ('release','short'):
            return super().render(line)
        h=self.h
        c=h.cfg
        steps=[(0,16)]
        for index,word in enumerate(line.split()):
            if index:
                steps.append((0,8))
            steps+=h.phones[h.words.index(word)]
        steps.append((0,16))
        x=organ._trajectory(steps,c)
        gain=organ._envelope(x[:,4:6],c)
        tone=(cascade(x,c) if self.mode=='flow' else
              organ._voiced(np.linspace(0,1,len(x),endpoint=False),x[:,:4],c))
        y=tone*gain[:,0]+organ._turbulence(x[:,6],x[:,7],c['seed'],RATE)*gain[:,1]
        y[:120]*=np.linspace(0.,1.,120)
        y[-120:]*=np.linspace(1.,0.,120)
        y=np.diff(y,prepend=0.)*.15+y
        raw=np.pad(np.rint(y*c['pcm_peak']/max(abs(y))),(h.before*h.step,h.after*h.step))
        air=h.floor*np.clip(np.random.default_rng(h.seed).normal(size=len(raw)),-h.clip,h.clip)
        return np.rint(raw+air).clip(-32768,32767).astype('<i2')


def model(head,name):
    if name in ('short','release','flow','flow_sum'):
        return Flow(head,name)
    if name in ('page','compact','poles','art','both'):
        return Engine(head,name)
    raise ValueError('unknown acoustic variant')
