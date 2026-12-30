from . import probes as P,model as M,state as S
from context_transfer.model import need

U=P.U
A=P.A
BASE=((U,'I want a restaurant in Riverton.'),)
REQ='I need a table at "Cedar Hall" in Riverton at 6 pm.'
OFFER=(A,'Try "Cedar Hall" in Riverton at 6 pm. Shall I book a table?')
ECHO='Yes, book Cedar Hall at 6 pm.'


def view(hist,text,mode='strict'):
    trace=S.parse(hist,text)
    pred=M.decide(trace)
    active,f=pred[mode]
    if mode=='strict':
        out=M.inspect(hist,text)
        need(out['proposed']==active and f==out['rows'] and out['authority']=='DENY_ALL')
        need(not out['confirmed'] and not out['executed'])
    return tuple(trace[p[0]].text[p[1]:p[2]] if p else None for p in f)


def run():
    h=BASE+(OFFER,)
    need(view(h,ECHO)==('6 pm','Cedar Hall','Riverton'))
    need(view((),REQ)==('6 pm','Cedar Hall','Riverton'))
    need(view(h,P.YES)[1] is None)
    need(view(h,P.YES,'assent')[1]=='Cedar Hall')
    need(view(h,P.YES,'direct')[1]=='Cedar Hall')
    need(view(h+(('USER',P.WAIT),('SYSTEM','Take your time.')),P.YES,'assent')[1] is None)
    need(view(h+(('USER',P.WAIT),('SYSTEM','Take your time.')),P.YES,'stale')[1]=='Cedar Hall')
    for special,variant in [(P.CANCEL,'keep_cancel'),(P.SWITCH,'keep_shift')]:
        context=((U,REQ),(A,'Any changes?'),(U,special))
        need(not any(view(context,P.WEAK)))
        need(view(context,P.WEAK,variant)[1]=='Cedar Hall')
    dual=h+((U,P.YES),(A,P.PROMPT))
    need(not any(view(((U,REQ),OFFER),REQ)))
    need(view(dual,P.YES,'assent')[1]=='Cedar Hall')
    need(view(dual,P.YES,'repeated')[1]=='Blue Fern')
    need(not any(view(h+((A,P.SELF),),P.WEAK)))
    need(not any(view(h,'No, I do not want this.')))
    expired=((U,REQ),)+((A,'Anything else?'),(U,P.WAIT))*7
    need(not any(view(expired,P.WEAK)))
    probes=P.summarize([P.attack(h,P.YES)])
    need(probes['methods']['assent']['slot_1_changed_address']==1)
    need(probes['methods']['strict']['slot_1_changed_address']==0)
    for args in [((),''),([('TOOL','Sure.')],'Yes.'),(h*33,'Yes.')]:
        try:
            M.inspect(*args)
        except ValueError:
            continue
        raise AssertionError('invalid argument')
    checked=0
    for anchor in (BASE,((U,REQ),)):
        for offer in (OFFER,(A,P.PROMPT),(A,P.ALT),(A,'I booked "Blue Fern" in Mockville at 5 pm.')):
            for pause in ((),((U,P.WAIT),(A,'Take your time.')),((A,P.SELF),)):
                for x in (P.YES,ECHO,REQ,P.CANCEL,P.SWITCH,P.WEAK):
                    context=(*anchor,offer,*pause)
                    seq=S.parse(context,x)
                    _,slots=M.run(seq,'strict')
                    need(all(not p or seq[p[0]].prior.user and p[0]==p[3] for p in slots))
                    if x in (P.CANCEL,P.SWITCH):
                        need(not any(slots))
                    if x==REQ and len(context)==2 and anchor[0][1]==REQ:
                        need(not any(slots))
                    checked+=1
    need(checked==144)
    return dict(grid=checked,own=True,explicit_echo=True,repeated=True,stale=True,negation=True,
                switching=True,expiry=True,self=True,substitution=True,invalid=3)
