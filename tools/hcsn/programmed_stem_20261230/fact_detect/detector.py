"""After identification, public changes require evidence. Old weights withdrawn in-place."""
from shared import TOKENS,ensure,reset,interact,LIMIT,alphabet


def inspect(m,mode):
    ensure(m.k==1 and mode in LIMIT)
    probes=[]
    for j in (1,2,3):
        signature=m.read((TOKENS[0],TOKENS[j]))
        if signature==(0,0):continue
        if mode=='position':
            probes.append((('position',0,j,None),signature))
        else:
            probes.append((('hit',0,j,signature),1))
    ensure(len(probes)==2)
    return probes


class Watch:
    def __init__(self,m,mode):
        self.m=m
        self.mode=mode
        self.probes=inspect(m,mode)
        self.last=None
        self.next=0
        self.step=0
        self.state='active'

    def read(self,words):
        return self.m.read(words) if self.state=='active' else None

    def action(self):
        ensure(self.state!='withdrawn')
        return self.probes[self.next][0]

    def reply(self,y):
        q=self.action()
        ensure(y in alphabet(q))
        self.step+=1
        if self.last is not None and self.step-self.last>=5:
            self.last=None
        if y!=self.probes[self.next][1]:
            if self.last is not None:
                reset(self.m)
                self.state='withdrawn'
                return self.state
            self.last=self.step
            # Repeat the same action immediately following a mismatch.
        else:
            self.next=1-self.next
        self.state='active' if self.last is None else 'hold'
        return self.state

    def rebuild(self,act,selector,errors=None):
        ensure(self.state=='withdrawn' and self.m.k==24)
        rows,first=interact(self.m,act,self.mode,selector,errors)
        ensure(first is not None and self.m.k==1)
        self.probes=inspect(self.m,self.mode)
        self.next=0
        self.last=None
        self.state='active'
        return rows
