"""Synthetic temporal tests only. No input files other than the code and Q38 artifact."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import argument_state as m
import argument_head as head
import hia_q38 as h


def call(i,**parameters):
    service,method=head.ROUTES[i][:2]
    return dict(service=service,method=method,parameters=parameters)


def item(text,label,system='',want=None):
    return (text,label,system,want)


weather=item('What is the weather tomorrow?',2)
book=item('Please book a restaurant reservation.',1)
full=item('Book a table at Pine Cafe in Seattle at 7 pm.',1)
offer='Shall I book a table at Pine Cafe in Seattle at 7 pm?'
playing=item('Play the song Glass Moon.',3)
music='Would you like me to play the song Glass Moon?'
seat_offer='Shall I book a table at Pine Cafe in Seattle at 7 pm for 3?'
meal=call(0,restaurant_name='Pine Cafe',location='Seattle',time='7 pm')
city=item('Denver.',6,'Which city?',call(1,city='Denver',date='tomorrow'))
song=call(2,track='Glass Moon')
focused=[
 ('weather_and_corrections',[weather,city,
  item('Actually, change the city to Miami.',6,'Which city?',call(1,city='Miami',date='tomorrow')),
  item('Make that Monday.',3,'All right.',call(1,city='Miami',date='Monday'))]),
 ('location_then_time',[book,item('Pine Cafe.',5,'What is the name of the restaurant?'),
  item('Seattle',0,'Which city is the restaurant in?'),item('7 pm',2,'What time?'),
  item('3',5,'How many guests?'),item('Yes, please.',0,seat_offer,call(0,**meal['parameters'],number_of_seats='3'))]),
 ('explicit_transaction',[full,item('Yes.',6,offer,meal),item('Yes.',1,offer)]),
 ('revised_transaction',[full,item('Make that 8 pm.',1,'Let me know if you want a change.'),
  item('Correct.',1,offer.replace('7 pm','8 pm'),call(0,restaurant_name='Pine Cafe',location='Seattle',time='8 pm'))]),
 ('repeat_transaction',[full,item('Yes.',0,offer,meal),item(full[0],1,'Please repeat.'),item('Yes.',1,offer)]),
 ('offer_new_device',[playing,item('Yes.',1,'Shall I play the song Glass Moon in the Kitchen?',
    call(2,track='Glass Moon',device='Kitchen'))]),
 ('track_via_question',[item('Please play some music.',3),item('Glass Moon.',5,'Which song?'),
  item('Please do.',6,music,song)]),
 ('optional_music_query',[item('Find songs.',5),item('Lila Park.',3,'Which artist?',call(3,artist='Lila Park'))]),
 ('movie_filter',[item('Find movies online.',5),item('horror.',5,'Which genre?',call(4,genre='horror'))]),
 ('director',[item('Recommend movies directed by Lee Green.',5,'',call(5,directed_by='Lee Green'))]),
 ('show_date',[item('Showtimes for Glass Moon in San Diego.',6),item('Friday.',0,'What date?',
     call(6,movie_name='Glass Moon',location='San Diego',show_date='Friday'))]),
 ('domain_switch',[weather,item('Find songs by Jamie West.',5,'Which city?',call(3,artist='Jamie West')),
                    item('Denver',2,'Which city?')]),
 ('same_route_switch',[weather,item('Weather in Portland.',2,'Which city?',call(1,city='Portland'))]),
 ('explicit_reject',[full,item('No thank you.',1,offer),item('Yes.',1,offer)]),
 ('unbound_confirmation',[item('Yes please.',1,offer)]),
 ('missing_method',[full,item('Yes.',2,'Should I send details for Pine Cafe in Seattle at 7 pm?')]),
 ('mismatched_offer',[full,item('Yes.',1,offer.replace('7 pm','8 pm'))]),
 ('mixed_offer',[full,item('Yes.',1,offer[:-1]+' or tomorrow?')]),
 ('wrong_domain_offer',[playing,item('Yes.',1,offer)]),
 ('completed',[playing,item('Yes.',3,'The song is now playing. Anything else?')]),
 ('not_transaction',[weather,item('Yes.',1,'Shall I check the weather in Denver?')]),
 ('missing_city',[weather,item('There.',1,'Which city?')]),
 ('two_questions',[weather,item('Dallas.',2,'What city and date?')]),
 ('mismatched_role',[item('What is the weather in Dallas?',1),city[:3]+(None,)]),
 ('canceled_then_city',[weather,item('Cancel.',2,'Which city?'),item('Denver.',2,'Which city?')]),
 ('unrelated_turn',[weather,item('Purple.',0,'I am ready.'),item('Denver.',1,'Which city?')]),
 ('outside_domain',[weather,item('Denver.',1,'Which city is your flight to?')]),
 ('other_api_question',[weather,item('Denver',0,'Which city should I reserve your restaurant in?')]),
 ('event_question',[weather,item('Denver',0,'Which city is your concert in?')]),
 ('uncertain_yes',[playing,item('Yes?',2,music)]),
 ('uncertain_city',[weather,item('Denver?',3,'Which city?')]),
 ('unmarked_change',[weather,city,item('Miami.',2,'Which city?')]),
 ('invalid',[item('Weather in Portland.',True),item('Weather in Portland.',2,'Line\nbreak')]),
 ('uncertain_correction',[weather,item('Actually, maybe Saturday or Sunday.',5,'Which day?')]),
 ('new_role_before_yes',[full,item('Find songs.',5,offer),item('Yes.',1,offer)]),
 ('corrupt_question',[playing,item('Yes.',3,'Would you like me to play the song Glass Moon and send a message?')]),
 ('explicit_denial',[playing,item("Don't play that one.",2,music),item('Yes.',3,music)]),
 ('unsupported_change',[weather,item('Please book a taxi in Seattle.',2,'Which city?'),item('Paris.',2,'Which city?')]),
]
for delay in (4,5,6):
    holds=[item('Let me think.',4,'Of course.') for _ in range(delay)]
    outcome=call(1,city='Denver',date='tomorrow') if delay<5 else None
    focused.append((f'age_{delay}',[weather]+holds+[item('Denver.',1,'Which city?',outcome)]))


def check(t,message):
    if not t:
        raise ValueError(message)


def run(engine):
    methods={'single':Counter(),'state':Counter()}
    audit=Counter()
    traces=set()
    for name,rows in focused:
        history={}
        state=m.DraftState(engine)
        for index,(text,label,prev,want) in enumerate(rows,1):
            history[('USER',index)]=text
            history[('SYSTEM',index-1)]=prev
            a=head.propose(text,label,engine)
            b=state.step(text,label,prev)
            check(b==want,f'{name} step {index}')
            for method,result in [('single',a),('state',b)]:
                stat=methods[method]
                stat['steps']+=1
                stat['expected']+=want is not None
                stat['nonempty']+=result is not None
                stat['exact']+=result is not None and result==want
                stat['unsolicited']+=result is not None and want is None
                stat['wrong_fields']+=want is not None and result is not None and want!=result
                stat['missed']+=want is not None and result is None
            audit[state.status]+=1
            if b is not None:
                trace=state.trace()
                check(set(trace)==set(b['parameters']),'source coverage')
                for field,meta in trace.items():
                    role=meta['role']
                    u=meta['turn']
                    src=history[role,u]
                    check(src[meta['start']:meta['end']]==b['parameters'][field],'source span')
                    check(u<=index if role=='USER' else u<index,'causality')
                    check(meta['strength']>=m.FLOOR,'stale')
                    traces.add(role)
                b['parameters'].clear()
                check(state.trace()==trace,'alias')
        state.reset()
        check(state.turn==0 and not state.trace() and state.route is None,'reset')
    check(traces=={'USER','SYSTEM'},'roles')
    s=m.DraftState(engine)
    s.step(*weather[:3])
    for i in range(6):
        check(s.trace()['date']['strength']==h.Q>>(1+i),'memory time')
        s.step('Let me think.',0,'Of course.')
    check(s.status=='expired' and not s.trace(),'forget')
    s.step(*weather[:3])
    check(s.step('Dallas',0,'Which city?',method_hint='Music_3.PlayMedia') is None and not s.trace(),'hint switch')
    return dict(scenarios=len(focused),counts=methods,statuses=audit,h_calls=engine.calls)


if __name__=='__main__':
    x=run(h.CarryNative())
    y=run(h.CarryAssembly())
    check(x==y,'backend parity')
    pins={Path(p).name:sha256(Path(p).read_bytes()).hexdigest() for p in
          [head.__file__,m.__file__,__file__]}
    pins['memory_sha256']=sha256(json.dumps(m.MEMORY,separators=(',',':')).encode()).hexdigest()
    print(json.dumps(dict(synthetic_only=True,pins=pins,native_and_assembly=x),indent=2,sort_keys=True))
