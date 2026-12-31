"""Resolve both readouts from verified projected pages. The tail may contain an independent sibling."""
from pathlib import Path
from types import SimpleNamespace
import sys,json,struct
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from capsule import START,END,NAMES,BLOCK,OFFSET,LENGTH,pack,unwrap,sha,require
from projection import Bank
import resonance


class Header:
    indices=Bank.indices
    text=Bank.text

    def __init__(self,page34):
        raw=pack(page34)[OFFSET//8:(OFFSET+LENGTH)//8]
        require(sha(raw)==BLOCK and raw[:4]==b'JR01')
        p=struct.unpack_from('<38h',raw,4)
        require(p[0]==16000)
        self.tick,self.edge,self.transition,self.seed=p[1:5]
        self.pitch=p[5:8]
        self.width=p[14:18]
        self.level=p[29]
        self.floor,self.clip,self.dither=struct.unpack_from('<BBH',raw,len(raw)-4)
        self.words=[]
        off=81+raw[80]*16
        for _ in range(14):
            w=raw[off]
            self.words.append(raw[off+1:off+1+w].decode('ascii'))
            off+=w+1
            off+=1+2*raw[off]
        self.route=tuple(raw[off:off+8:2])


class Channel:
    # Reuse the shared numerical kernel only. No profile initialization.
    render=resonance.Synth.render

    def __init__(self,bank,spec,words):
        self.bank=bank
        self.ph=np.array(spec['poles'],dtype='<f8')
        require(self.ph.shape==(27,8) and np.isfinite(self.ph).all())
        for k,v in zip(NAMES,spec['weights'],strict=True):
            require(type(v) in (int,float) and np.isfinite(v))
            setattr(self,k,v)
        self.rows={int(k):v for k,v in spec['phones'].items()}
        require(set(self.rows)==set(words))
        for row in self.rows.values():
            require(1<=len(row)<=10)
            for k,n in row:
                require(type(k) is int and 0<=k<len(self.ph) and 0<n<1000)

    def steps(self,ids):
        seq=[(0,self.bank.edge+20)]
        for i,k in enumerate(ids):
            if i:seq.append((0,self.gap*(1.5 if i==1 else 1)))
            seq.extend(self.rows[k])
        return seq+[(0,self.bank.edge+20)]


class Reader:
    def __init__(self,page34,page37,pin,sav):
        # pin is the independently trusted identity of the entire composed release.
        require(sha(page34)==pin['clock'] and sha(page37)==pin['page'])
        packed=pack(page37)
        packet=packed[START:sav['stop']]
        require(sav['start']==START and sav['stop']<=END and sha(packet)==sav['sha256'])
        cfg=unwrap(packed)
        self.bank=Header(page34)
        self.speech=Channel(self.bank,cfg['candidate'],range(11))
        self.status=Channel(self.bank,cfg['status'],(12,13))

    def render(self,ids):
        require(type(ids) is list and 1<=len(ids)<=5 and all(type(k) is int for k in ids))
        require((len(ids)==1 and ids[0] in range(14) and ids[0]!=11) or
                (ids[0]==10 and all(0<=k<10 for k in ids[1:])))
        return (self.status if ids[0] in (12,13) else self.speech).render(ids)

    def __call__(self,line):
        return self.render([self.bank.words.index(w) for w in line.split()])


def epc_view(page37,pin,prior):
    require(sha(page37)==pin['page'])
    limit=8*(4864+prior['program'])
    masked=page37[:limit]+bytes(len(page37)-limit)
    require(sha(masked)==prior['page'])
    return masked
