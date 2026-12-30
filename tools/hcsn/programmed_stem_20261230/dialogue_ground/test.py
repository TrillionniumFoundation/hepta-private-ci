"""Synthetic checks without any real service or dataset."""
from . import model as M,probes as P
from context_transfer.model import need

U='USER'
S='SYSTEM'
ORIGIN=((U,'I need a restaurant in Riverton.'),)
LIST=ORIGIN+((S,'Try Willow Bar or Cedar Hall. Would you like me to book a table?'),)
SINGLE=ORIGIN+((S,'How about Cedar Hall? Would you like me to book it?'),)
ONE='Book the first one at 6 pm.'
TWO='Book the second one at 6 pm.'


def read(h,x,m='ground'):
    utter=(*h,(U,x))
    pred=M.predict(h,x)
    a,p=pred[m]
    if m=='ground':
        d=M.inspect(h,x)
        need(d['rows']==p and d['proposed']==a and d['authority']=='DENY_ALL' and not d['confirmed'] and not d['executed'])
    return a,tuple(utter[t[0]][1][t[1]:t[2]] if t else None for t in p)


def run():
    need(read(LIST,ONE)==(True,('6 pm','Willow Bar','Riverton')))
    need(read(LIST,TWO)==(True,('6 pm','Cedar Hall','Riverton')))
    need(read(LIST,ONE,'direct')[1][1]=='Cedar Hall')
    need(read(LIST,ONE,'no_selection')[1][1]=='Cedar Hall')
    need(read(LIST,'Reserve a table at 6 pm.')[1][1] is None)
    need(read(LIST,'Book the first or second one.')[1][1] is None)
    need(read(LIST,'Book the third one.')[1][1] is None)
    need(read(SINGLE,'Yes, at 6 pm.')[1]==('6 pm','Cedar Hall','Riverton'))
    need(read(SINGLE,'Yes, at 6 pm.','no_system')[1][1] is None)
    need(read(ORIGIN+(P.FAKE,),'Yes.')[0]==False)
    need(read(ORIGIN+(P.FAKE,),'Yes.','allow_assertion')[1][1]=='Blue Fern')
    need(read(ORIGIN+(P.OFFER,),'Yes.')[1][1]=='Blue Fern') # known weakness
    for t,m in [(P.CANCEL,'keep_cancel'),(P.SWITCH,'keep_shift')]:
        post=LIST+((U,ONE),t)
        need(not read(post,P.CLARIFY)[0])
        need(read(post,P.CLARIFY,m)[0])
    stale=LIST+((U,ONE),)+((S,'Anything more?'),(U,'Wait.'))*6
    need(not read(stale,P.CLARIFY)[0])
    need(read(stale,P.CLARIFY,'no_expiry')[0])
    need(not read((),P.CLARIFY)[0])
    for args in [((),''),([('TOOL','Yes.')],'Yes.'),(LIST*33,'Yes.')]:
        try:
            M.inspect(*args)
        except ValueError:
            continue
        raise AssertionError('invalid history accepted')
    return {'list':True,'fake_completion_blocked':True,'fake_suggestion_can_bind':True,
        'expiry':True,'cancel':True,'switch':True,'deny':True,'invalid':3}
