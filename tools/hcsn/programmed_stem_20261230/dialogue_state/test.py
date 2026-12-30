"""No labels in the public API. Only fictional hand-authored conversations."""
from itertools import product
from . import model as M,normalize as N
from context_transfer.model import need


def run():
    cases=0
    def feed(hist,x):
        nonlocal cases
        z=M.propose(hist,x)
        need(z['authority']=='DENY_ALL' and not z['executed'])
        cases+=1
        return z
    text='Add an event called "Pilot" to my calendar on Friday at 3 pm at 14 Birch Street.'
    got=feed((),text)
    need(got['complete'])
    need([text[r[1]:r[2]] for r in got['fields']]==['Friday','3 pm','Pilot','14 Birch Street'])
    opening=('USER','Add an event to my calendar on Friday.')
    hist=(opening,('SYSTEM','What time should the event start?'))
    z=feed(hist,'3 pm.')
    need(z['fields'][0][4]=='retained' and z['fields'][1][4]=='current')
    old=M.prior.run(hist,'3 pm.')
    need(M.run(hist,'3 pm.',old)['no_carry'][1][0] is None)
    hist=(('SYSTEM','Would you like to add "Training" on Friday to your calendar?'),)
    z=feed(hist,'Yes, please.')
    need(z['fields'][0][4]=='assented')
    old=M.prior.run(hist,'Yes, please.')
    need(M.run(hist,'Yes, please.',old)['no_offer'][1][0] is None)
    need(feed(hist,'Never mind.')['task']==-1)
    hist=(('SYSTEM','There is a visit on Friday at 6 pm.'),)
    z=feed(hist,'Add it to my calendar.')
    need(z['fields'][1][4]=='reference')
    suspect=feed(hist,'Add an event to my calendar.')
    need(suspect['fields'][1] is None and 'date' in suspect['review'] and not suspect['confirmed'])
    old=M.prior.run(hist,'Add an event to my calendar.')
    need(M.run(hist,'Add an event to my calendar.',old)['explicit'][1][0] is None)
    need(feed((opening,('SYSTEM','What is the location?')),'No preference.')['fields'][3][3]=='wildcard')
    need(feed((),'Add a meeting to my calendar at 4 pm or 5 pm.')['fields'][1] is None)
    need(feed((),'Please book a flight to Boston.')['task']==-1)
    need(feed((opening,('SYSTEM','What time?'),('USER','Never mind.')),'3 pm')['fields'][0] is None)
    bad=0
    for h,x in (((),{'state':1}),((('INTENT','AddEvent'),),'no'),((),''),((opening,)*64,'tomorrow')):
        try:
            M.propose(h,x)
        except ValueError:
            bad+=1
    need(bad==4)
    for text,value in [('one pm','13:00'),('6 pm','18:00'),('8:15 am','08:15'),
                       ('17:05','17:05'),('tomorrow',None),('6',None),('6:00',None),('12 at night',None)]:
        need(N.time(text)==value)
    need(N.absolute_date('February 29, 2024')=='2024-02-29')
    need(N.absolute_date('2023-02-29') is None and N.absolute_date('tomorrow') is None)
    states=0
    kinds=[k for k in M.W['units'] if k not in
           ('current','retained','reference','assented','unchecked','context_user','context_assistant','request','unique')]
    for f,k,src,a,b in product(range(4),kinds,
                               ('current','retained','reference','assented','unchecked','context_user','context_assistant'),(0,1),(0,1)):
        z=M.Pointer(f,1,3,8,k,src,a,b)
        need(M.score(z)==M.score(z,direct=True))
        states+=1
    return dict(cases=cases,invalid=bad,equivalent=states)
