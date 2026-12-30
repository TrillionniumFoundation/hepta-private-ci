"""Synthetic split collisions and inference equivalence before any held-out inference."""
from . import transfer as T,split as S
from context_transfer.model import need


def run():
    texts={
        ('train','first'):'Opening was scored earlier.',
        ('test','consumed'):'A follow-up was scored earlier.',
        ('dev','other'):'a FOLLOW-up was scored earlier!',
        ('train','consumed'):'Different, but repeated ID.',
        ('train','new'):'A fresh request.',
        ('test','new'):'A new text under the same fresh ID.',
        ('train','twice'):'A fresh request.',
        ('train','exposed'):'Exposed greeting.',
        ('dev','first'):'A different greeting.'}
    bank={}
    for i,(pair,x) in enumerate(texts.items()):
        d={'turns':[{'speaker':'USER','utterance':x,'frames':[
           {'service':'Calendar_1','state':{'active_intent':'AddEvent',
            'slot_values':{'event_date':['Friday'],'event_location':['Cedar Hall'],
             'event_name':['Reading'],'event_time':['6 pm']}}}]}]}
        bank[pair]=(pair[0],i,S.slim(d))
    old={'opening':{('train','first'),('train','exposed')},'follow':{('test','consumed')}}
    n,g,b=S.candidates(bank,old)
    need(n['strict']==1 and b['strict']==[('train','new')])
    need(n['opening_only']==2 and n['opening_collision']==1 and n['follow_collision']==2)
    groups,skip=S.cases(bank,b['strict'],S.SPEC['calendar'],True)
    need(len(groups['entry'])==len(groups['complete'])==1)
    x='Add an event called "Planning" to my calendar on Monday at 2 pm at 14 Oak Street.'
    v=T.predict((),x,'calendar',True)
    need(v['precise'][0] and all(v['precise'][1]) and v['precise']==v['equivalent'])
    lost=T.trial((),'Add an event called "Planning" to my calendar at 2 pm.','calendar')
    need(lost['precise']['linked']==0)
    x='Book a table at Cedar Hall in Riverton at 6 pm.'
    v=T.predict((),x,'restaurant',True)
    need(v['alias'][0] and all(v['alias'][1][1:]) and not v['unmodified'][0])
    need(not T.predict((),'Cancel my reservation.','restaurant')['alias'][0])
    return dict(strict_synthetic=1,calendar=1,restaurant=1,negative=1)
