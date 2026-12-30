"""State isolation, stale corrections, cancellation, timeout, budget and exact sparse weights."""
from .draft import SimulatorSession as Local,Version,Ticket
from .policy import Board,Q,C,W
from context_transfer.model import need
from itertools import product


def run():
    def session():
        s=Local(allow_simulation=True)
        need(s.start('Add an event to my calendar.')['task']==4)
        return s
    def fail(s,fn):
        before=s.status(),s.ticket,s.turn,s.wait
        try:
            fn()
        except (ValueError,PermissionError):
            need((s.status(),s.ticket,s.turn,s.wait)==before)
            return 1
        raise ValueError('expected refusal')
    s=session()
    refused=0
    for data in ({},{'allow_simulation':1},{'allow_simulation':True,'budget':6},
                 {'allow_simulation':True,'budget':True}):
        refused+=fail(s,lambda:Local(**data))
    v=s.current
    ticket=s.ask(v)
    need(ticket.field=='time' and s.ask(v) is ticket and s.count==1)
    t=session()
    foreign=t.ask(t.current)
    for q in (None,foreign,Ticket(v,1,'time',ticket.question),ticket.serial):
        refused+=fail(s,lambda:s.reply(q,'8 pm'))
    for msg in ('',42,{'clock':12},'a '*513):
        refused+=fail(s,lambda:s.reply(ticket,msg))
    for key in (None,t.current,Version(v.generation,v.revision)):
        refused+=fail(s,lambda:s.withdraw(key))
    a=s.reply(ticket,'8 pm')
    need(a['fields']==(('time',1,0,4),) and s.board.rows[1][0]==Q*C['bound'])
    refused+=fail(s,lambda:s.reply(ticket,'7 pm'))
    refused+=fail(s,lambda:s.ask(v))
    refused+=fail(s,lambda:s.start('Set an alarm.'))
    old=s.ask(s.current)
    need(s.revise(s.current,'time','At 6 pm or 7 pm')['event']=='revision_refused')
    need(s.ticket is old)
    v=s.current
    out=s.revise(v,'time','10 pm')
    need(out['fields']==(('time',2,0,5),))
    refused+=fail(s,lambda:s.revise(v,'time','11 pm'))
    refused+=fail(s,lambda:s.reply(old,'tomorrow'))
    q=s.ask(s.current)
    v=s.current
    s.start('Set an alarm.',replace=v)
    need(s.current.generation>v.generation and not s.status()['fields'])
    refused+=fail(s,lambda:s.reply(q,'tomorrow'))
    refused+=fail(s,lambda:s.withdraw(v))
    q=s.ask(s.current)
    need(s.reply(q,'Never mind.')['event']=='withdrawn')
    refused+=fail(s,lambda:s.reply(q,'11 pm'))
    s.start('Set an alarm.')
    q=s.ask(s.current)
    need(s.reply(q,'Book a flight instead')['event']=='value_refused')
    need(s.count==5 and not s.ask(s.current))
    version=s.current
    s.withdraw(version)
    refused+=fail(s,lambda:s.withdraw(version))
    q2=t.ticket
    need(t.elapse(t.current)['event']=='waiting')
    need(t.elapse(t.current)['event']=='forgotten')
    refused+=fail(t,lambda:t.reply(q2,'11 am'))
    count=0
    for tries in product(range(3),repeat=4):
        for levels in product((0,5,13),repeat=4):
            b=Board(4)
            b.tries=list(tries)
            b.rows=[(l*Q,0,0,1) for l in levels]
            choices=[i for i,l in enumerate(levels) if l<10 and tries[i]<2]
            expected=max(choices,key=lambda i:((14,16,12,10)[i]-7*tries[i]+3*(levels[i]==5),-i)) if choices else None
            need(b.choose()==expected)
            count+=1
    return dict(refusals=refused,states=count,authority='DENY_ALL',executed=False)
