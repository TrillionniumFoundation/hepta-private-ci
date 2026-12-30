"""Shadow proposals use past utterances. They never condition the recorded user's words."""
from . import read as A
from .policy import Board,R,F,L
from dialogue_cell import state as S,guard as G
from context_transfer.model import need

MODES=('direct','full','guard','current','replace')
NIL=(-1,(),False)
EMPTY=(-1,-1,-1)


class Shadow:
    def __init__(self,mode):
        self.mode=mode
        self.active=None
        self.state=G.State()
        self.sent=0
        self.mask=0
        self.forecast=EMPTY
        self.blocked=0

    def predict(self):
        b=self.active
        self.forecast=EMPTY
        if b and self.sent<L['max_questions']:
            i=b.choose(self.mode=='direct')
            if i is not None:
                self.forecast=(b.task,i,b.choose(True))
                self.sent+=1
                b.tries[i]+=1
        # Only these shadow counters change. The logged input never receives a ticket.
        return self.forecast

    def system(self,x):
        self.predict()
        if self.mode=='direct':
            self.mask=0
            if self.active:
                task=self.active.task
                z=S.system(S.Memory(task,9,2,0,1,task),x)
                if z.focus!=task:
                    self.active=None
                else:
                    self.mask=z.asked
        else:
            self.state=G.prompt(self.state,x,'full' if self.mode=='full' else 'guard')
            if self.state.conflict or (self.active and self.state.task.focus!=self.active.task):
                self.active=None

    def user(self,j,x,signal,rule,cache):
        direct=self.mode=='direct'
        if direct:
            t=rule
            if t<0 and self.active and self.mask and not A.collision(x) and not A.stop(x):
                t=self.active.task
            mask=self.mask
            self.mask=0
            begin=rule>=0
        else:
            self.state,d=G.update(self.state,x,'full' if self.mode=='full' else 'guard',signal)
            t,mask=d.index,d.asked
            begin=d.phase!='fill'
        previous=self.active.task if self.active else -1
        if t not in R:
            self.active=None
            return NIL
        if previous!=t or begin or self.mode=='current':
            self.active=Board(t)
        key=(t,mask,direct)
        if key not in cache:
            cache[key]=A.witnesses(t,x,mask,direct=direct)
        candidates=cache[key]
        if self.mode=='replace':
            candidates={k:v for k,v in candidates.items() if v[0]!='prior'}
        collisions=self.active.write(j,candidates,replace=self.mode=='replace')
        self.blocked+=len(collisions)
        return (t,self.active.snapshot(),self.active.complete())


def run(history,text):
    # There is no frame, label, task hint, service name or future user response in this API.
    z={mode:Shadow(mode) for mode in MODES}
    if len(history)>=L['max_turns']:
        return None
    for j,(speaker,x) in enumerate((*history,('USER',text))):
        if speaker=='SYSTEM':
            for h in z.values():
                h.system(x)
            continue
        need(speaker=='USER')
        if j==0 or history[j-1][0]!='SYSTEM':
            for h in z.values():
                h.forecast=EMPTY
        signal=S.observe(x)
        t=A.rule(x)
        cache={}
        values={k:h.user(j,x,signal,t,cache) for k,h in z.items()}
    return {k:(values[k],h.forecast,h.sent,h.blocked) for k,h in z.items()}
