"""Offline tests with invented offer/reply pairs. No corpus reader."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import confirm_read as c
import hia_q38 as h

DINNER='Shall I reserve a table for 4 at Laurel Kitchen in Boston on Friday at 6:30 pm?'
DRY='Please confirm the following details: a table at Pine Cafe in Seattle at 19:00.'
RECAP="You'd like to make a reservation for 2 at Blue Pine in Austin on March 3 at 7 pm. Is that correct?"
SONG='Would you like me to play the song Red Moon from the album Purple Clouds by The Carrots on your Patio?'
SHORT='Should I play the song Midnight Plane?'
TITLE='You want me to play "Silent Fog" by Atlas Park in the Kitchen. Is that right?'
D=dict(restaurant_name='Laurel Kitchen',location='Boston',number_of_seats='4',date='Friday',time='6:30 pm')
R=dict(restaurant_name='Pine Cafe',location='Seattle',time='19:00')
M=dict(track='Red Moon',artist='The Carrots',device='Patio',album='Purple Clouds')
OK=[
 (0,DINNER,'Yes, please.',D),
 (0,DRY,'Go ahead and book it.',R),
 (0,RECAP,"That's right.",dict(restaurant_name='Blue Pine',location='Austin',number_of_seats='2',time='7 pm',date='March 3')),
 (1,SONG,'Sure, go ahead.',M),
 (1,SHORT,'Absolutely.',dict(track='Midnight Plane')),
 (1,TITLE,'Please do.',dict(track='Silent Fog',artist='Atlas Park',device='Kitchen'))]
CHANGE=[
 (0,DINNER,'Yes, but change the time to 8:30 pm.',dict(D,time='8:30 pm')),
 (0,DINNER,'Actually, change the date to tomorrow.',dict(D,date='tomorrow')),
 (0,DRY,'Make it for 4 guests instead.',dict(R,number_of_seats='4')),
 (0,DRY,'Please set the date to next Thursday.',dict(R,date='next Thursday')),
 (0,DRY,'Change the city to Tacoma.',dict(R,location='Tacoma')),
 (1,SONG,'Change the artist to Leo West.',dict(M,artist='Leo West')),
 (1,SHORT,'Change the device to Kitchen.',dict(track='Midnight Plane',device='Kitchen')),
 (1,SHORT,'Change the song to Blue Willow.',dict(track='Blue Willow'))]
NO=[
 (DINNER,'No.'),(DINNER,'No, make it 6 pm.'),(DINNER,'Yes, but wait.'),(DINNER,'Cancel that.'),
 (DINNER,'Yes, actually never mind.'),(DINNER,'Yes, but do not book it.'),(DINNER,'Yes, unless it rains.'),
 (DINNER,'Yes?'),(DINNER,'Maybe tomorrow.'),(DINNER,'Please play it.'),(DINNER,'Yesplease.'),
 (DINNER,'Make it for 7 people.'),(DINNER,'Change the time to 25:65.'),
 (DINNER,'Please change the date to February 31.'),(DINNER,'Change the time to 6:30 pm or 8 pm.'),
 (DINNER,'Change the time to 6:30 pm and the city to Seattle.'),
 (DINNER,'Change the song to Red Moon.'),(SONG,'No, stop.'),(SONG,'Yes, but skip that song.'),
 (SONG,'Yes, book it.'),(SONG,'Yes. I changed my mind.'),(SONG,'Go ahead and order it.'),
 (SONG,'Change the date to Friday.'),(SONG,'Change the device to my phone.'),
 (SHORT,'I am not sure.'),(SHORT,'Yes, if possible.'),(SHORT,'Yes, go ahead and book it.'),
 (SHORT,'Yes, but do not play it yet.'),(SHORT,'Yes\nno'),(SHORT,None),
 ('There is a table for 4 at Laurel Kitchen in Boston on Friday at 6:30 pm.','Yes.'),
 ('I have booked a table at Pine Cafe in Seattle at 7 pm. Is that right?','Yes.'),
 ('Would you like me to reserve a table at Pine Cafe in Seattle by 7 pm?','Yes.'),
 ('Shall I reserve a table at Pine Cafe in Seattle?','Yes.'),
 ('Shall I reserve a table at Pine Cafe in Seattle?','Make it at 7 pm.'),
 ('Should I reserve a table in Seattle at 6 pm?','Yes.'),
 ('May I book a table at Pine Cafe at 6 pm?','Yes.'),
 ('Do you want to book a table at Pine Cafe in Seattle at 6 pm or 7 pm?','Yes.'),
 ('Should I play the same song?','Yes.'),
 ('Should I play some music?','Yes.'),
 ('Would you like me to play the song Red Moon on the Kitchen or Patio?','Yes.'),
 ('Should I play the song Red Moon and send a message?','Yes.'),
 ('The song Red Moon is now playing. Does that sound good?','Yes.'),
 ('Please play the song Midnight Plane.','Yes.'),('Is that correct?','Yes.'),('', 'Yes.'),(None,'Yes.')]
# Explicit diagnostic cases outside the controlled syntax. Measured separately.
LIMITS=[
 ('place_type','Shall I reserve a table at Pine Cafe in Canada at 7 pm?','Yes.',False),
 ('number_word','Shall I reserve a table for two at Pine Cafe in Seattle at 7 pm?','Yes.',True),
 ('conjunction_in_title','Would you like me to play the song Rain and Snow?','Yes.',True)]


def need(value,label):
    if not value:
        raise ValueError(label)


def prompt(engine):
    for i,(r,a,b,d) in enumerate(OK+CHANGE):
        who,what=c.PROFILES[r]
        obj=c.propose(a,b,engine)
        need(obj==dict(service=who,method=what,parameters=d),'literal '+str(i))
        need(all(v in a or v in b for v in d.values()),'source')
    for i,(a,b) in enumerate(NO):
        need(c.propose(a,b,engine) is None,'rejection '+str(i))
    return {key:dict(desired=want,actual=c.propose(a,b,engine) is not None) for key,a,b,want in LIMITS}


def table(engine):
    n=0
    for route in range(2):
        required=('restaurant_name','location','time') if route==0 else ('track',)
        fields=c.KEYS[:5] if route==0 else c.KEYS[5:]
        for mask in product((0,1),repeat=len(required)):
            base={k:'old' for k,f in zip(required,mask) if f}
            for yes,corrected,question,clean in product((0,1),repeat=4):
                patch={required[0]:'new'} if corrected else {}
                result=c._read(engine,route,base,patch,yes,question,clean)
                expected=bool(all(mask) and yes!=corrected and question and clean)
                need((result is not None)==expected,'logic conjunction')
                if expected:
                    need(result['parameters']==dict(base,**patch),'source select')
                n+=1
        for name in fields:
            for base_keys in (required,fields):
                base={k:'old' for k in base_keys}
                delta={name:'new'}
                item=c._read(engine,route,base,delta,False,True,True)
                need(item['parameters']==dict(base,**delta),'optional pointer')
                n+=1
    return n


def execute(engine):
    limits=prompt(engine)
    before=engine.calls
    rows=table(engine)
    return dict(literal_affirmations=len(OK),single_changes=len(CHANGE),declines=len(NO),diagnostic=limits,
                circuit_probes=rows,lexical_calls=before,circuit_calls=engine.calls-before)


if __name__=='__main__':
    native=execute(h.CarryNative())
    alternative=execute(h.CarryAssembly())
    need(native==alternative,'HIA discrepancy')
    refs=[__file__,c.__file__,c.af.__file__]
    pins={Path(p).name:sha256(Path(p).read_bytes()).hexdigest() for p in refs}
    pins['weights']=sha256(json.dumps(c.WEIGHTS,separators=(',',':')).encode()).hexdigest()
    print(json.dumps(dict(synthetic_only=True,pins=pins,native_and_source=native),indent=2,sort_keys=True))
