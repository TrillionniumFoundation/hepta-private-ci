"""Pinned status and digit weights. The choice is independent of the number string."""
from edits import variant
from last import Alternative
from projection import require


class Voice:
    def __init__(self,page,mode='clean'):
        require(mode in ('clean','tight','slow','no_air'))
        self.speech=Alternative(page,0)
        self.status=variant(page,5)
        self.bank=self.speech.bank
        for h in (self.speech,self.status):
            if mode=='tight':
                h.pace*=1.18
                h.gap*=.6
            elif mode=='slow':
                h.pace*=.84
                h.gap*=1.3
            elif mode=='no_air':
                h.fric=0.

    def render(self,ids):
        require(type(ids) is list and 1<=len(ids)<=5 and all(type(k) is int for k in ids))
        require((len(ids)==1 and ids[0] in range(14) and ids[0]!=11) or
                (ids[0]==10 and all(0<=k<10 for k in ids[1:])))
        return (self.status if ids[0] in (12,13) else self.speech).render(ids)

    def __call__(self,line):
        return self.render([self.bank.words.index(w) for w in line.split()])


def voice(page,mode='clean'):
    return Voice(page,mode)
