"""Text-only temporal draft state, one independent instance per dialogue.
No reference frames, model fitting, API calls, or disk access.
"""
from dataclasses import dataclass
from numbers import Integral
import re

import argument_head as head
import hia_q38 as h

SIGNATURES=(
 ('restaurant_name','location','time','date','number_of_seats'),
 ('city','date'),
 ('track','artist','device','album'),
 ('artist','album','genre','year'),
 ('genre','starring'),
 ('cast','genre','directed_by'),
 ('movie_name','location','show_date','theater_name','show_type'))
INDEX={service+'.'+method:i for i,(service,method,_,_) in enumerate(head.ROUTES)}
TRANSACTION={0,2}
MEMORY=tuple((i,i+6,h.S//2,h.S//2,0) for i in range(6))+((0,)*5,)*14
FLOOR=h.Q//64
ZEROS=(0,)*20
YES=re.compile(r"(?:yes|yes please|yes, please|yes that['’]s (?:right|correct)|yes,? go ahead|sure|"
               r"correct|confirm|go ahead|please do|that['’]s (?:right|correct|fine)|that is (?:right|correct)|"
               r"sounds good|okay|ok|please proceed)",re.I)
REJECT=head._rx(r"cancel|stop|don['’]t|do not|do n['’]t|no|nope|nah|never|not|wait|skip|"
                r"decline|reject|abort|forget|hold|undo|nevermind|wrong|neither|nothing")
SWITCH=head._rx(r"taxi|rideshare|cab|event|concert|delivery|shipment|mail|invoice|tour|museum|hotel|shows|pickup|dropoff|airport|destination|depart|train|bus|flight|ride|alarm|calendar|message|timer|rent|hotel|"
                r"transfer|money|charge|payment|ticket|tickets|order|shopping|call|number to call|address|directions")
ENDED=head._rx(r"booked|reserved|confirmed|cancelled|canceled|completed|already playing|now playing|"
               r"anything else|something else|anything more|another request")
ACK=head._rx(r"shall i|should i|can i|do you want (?:me )?to|would you like (?:me )?to|"
             r"(?:is|does) (?:that|this|it|everything) (?:sound |look )?(?:ok|okay|right|correct|fine|good)|"
             r"can you confirm|please confirm|do you confirm|may i (?:book|reserve|play)")
FIX=re.compile(r"^(?:actually[, ]+|change (?:the )?|make (?:that|it) |replace (?:the )?|correct (?:the )?)",re.I)
ASK=head._rx(r"what|which|where|when|how many|tell me|please (?:provide|specify|enter)|can you (?:provide|specify)")
KEYS={
 'restaurant_name':r"restaurant name|name of (?:the )?restaurant|(?:what|which) restaurant",
 'city':r"city|town|location|where|place",
 'location':r"city|town|location|where|place",
 'time':r"time|hour",'date':r"date|day|when",'show_date':r"date|day|when",
 'number_of_seats':r"how many|party size|number of (?:guests|people|seats)|guests",
 'track':r"(?:which|what) (?:track|song)|song name|track name|title of (?:the )?song",
 'artist':r"artist|singer|band|musician",
 'device':r"device|speaker|room|where",
 'album':r"album",'genre':r"genre|kind|type of (?:movie|film|music|song)",
 'year':r"year",'starring':r"actor|actress|starring|star",
 'cast':r"actor|actress|cast|starring|star",'directed_by':r"director|directed by",
 'movie_name':r"movie name|movie title|film title|(?:what|which) (?:movie|film)",
 'theater_name':r"theater|theatre|cinema",'show_type':r"format|screen type|show type"}
PROMPTS={field:head._rx(pattern) for field,pattern in KEYS.items()}
FIX_NAMES={'name':'restaurant_name','restaurant':'restaurant_name','city':'city','location':'location',
           'date':'date','time':'time','party size':'number_of_seats','artist':'artist','album':'album',
           'track':'track','song':'track','device':'device','year':'year','genre':'genre','movie':'movie_name',
           'director':'directed_by','show date':'show_date','theater':'theater_name','theatre':'theater_name'}
HOLD=re.compile(r'(?:one moment|just a moment|let me think|let me check|just a second|a moment please)',re.I)
NO_MORE=re.compile(r"(?:thanks|thank you|bye|goodbye|all done|that['’]s all)",re.I)


@dataclass(frozen=True)
class Literal:
    value:str
    source:str
    turn:int
    start:int
    end:int


def _plain(text):
    return text.strip().rstrip(' .?!')


def _ground(fields,text,source,turn):
    literals={}
    for key,value in fields.items():
        if not value or value!=value.strip():
            raise head._Defer
        pos=text.find(value)
        if pos<0:
            raise head._Defer
        literals[key]=Literal(value,source,turn,pos,pos+len(value))
    return literals


def _domain(s):
    domains=[bool(head.RESERVE.search(s) and head.TABLE.search(s)),bool(head.WEATHER.search(s)),
             bool(head.MUSIC.search(s) or head.PLAY.search(s)),bool(head.MOVIE.search(s))]
    if sum(domains)>1:
        raise head._Defer
    if domains[0]:
        return 0
    if domains[1]:
        return 1
    if domains[2]:
        if head.PLAY.search(s):
            return 2
        if head.FIND.search(s):
            return 3
    if domains[3]:
        if head.TIMES.search(s):
            return 6
        if head.FIND.search(s):
            if head.ONLINE.search(s):
                return 4
            if head._rx('directed by|by director|starring|with|featuring').search(s):
                return 5
    return None


def _partial(route,text):
    """Parse a method cue even when some required terms are not yet present."""
    s=_plain(text)
    s=re.sub(r',? (?:please|thanks|thank you)$','',s,flags=re.I).strip()
    if head.STOP.search(s) or re.search(r'[;?!]|\.\s+|\s{2,}',s):
        raise head._Defer
    if route==0:
        return head._reserve(s)
    if route==1:
        return head._weather(s)
    if route in (2,3):
        return head._music(s,route==2)
    if route in (4,5):
        i,bag=head._movie(s)
        if i!=route:
            raise head._Defer
        return bag
    return head._show(s)


def _conflicting_prompt(route,system):
    return (route!=0 and head.TABLE.search(system) or
            route!=1 and head.WEATHER.search(system) or
            route not in (2,3) and head.MUSIC.search(system) or
            route not in (4,5,6) and head.MOVIE.search(system))


def _prompt(route,system):
    if not system or not ASK.search(system) or ACK.search(system) or SWITCH.search(system):
        return None
    keys=[field for field in SIGNATURES[route] if PROMPTS[field].search(system)]
    return keys[0] if len(keys)==1 else None


def _answer(field,text):
    value=re.sub(r"^(?:it['’]s |it is |i want |i prefer |(?:in|at|on|for) (?:the )?|the (?:city|time|date) is )",
                 '',text,flags=re.I)
    value=re.sub(r',? (?:please|thanks)$','',value,flags=re.I).strip()
    if not value or head.STOP.search(value) or ACK.search(value) or REJECT.search(value):
        raise head._Defer
    strict={'time':head.CLOCK,'date':head.DATE,'show_date':head.DATE,
            'number_of_seats':re.compile(r'([1-6])(?: guests| people| persons)?',re.I),
            'device':re.compile(r'(living room|kitchen|patio)(?: speaker)?',re.I),
            'show_type':re.compile(r'(imax|3d|regular)',re.I),
            'year':re.compile(r'(201[0-9])'),'genre':head.GENRE}
    if field in strict:
        m=strict[field].fullmatch(value)
        if not m:
            raise head._Defer
        return m[1]
    if field in ('city','location') and (head.DATE.search(value) or head.WEATHER.search(value)):
        raise head._Defer
    if len(value)>70 or len(value.split())>6 or not (value[0].isupper() or value[0] in '"“'):
        raise head._Defer
    return head._name(value,field in ('city','location'))


def _correction(route,s,asked):
    text=FIX.sub('',s,count=1)
    text=re.sub(r'^(?:make (?:that|it)|change (?:the )?|replace (?:the )?) *','',text,flags=re.I)
    text=re.sub(r' instead$','',text,flags=re.I)
    match=re.fullmatch(r'(?:the )?([a-z ]{1,18}) (?:to|is) (.+)',text,re.I)
    if match:
        key=FIX_NAMES.get(match[1].lower())
        if key=='city' and 'location' in SIGNATURES[route]:
            key='location'
        if key=='date' and 'show_date' in SIGNATURES[route]:
            key='show_date'
        if key not in SIGNATURES[route]:
            raise head._Defer
        return {key:_answer(key,match[2])}
    if asked:
        return {asked:_answer(asked,text)}
    typed=[f for f in ('time','date','show_date','year','genre','number_of_seats','device','show_type')
           if f in SIGNATURES[route]]
    out={}
    for f in typed:
        try:
            out[f]=_answer(f,text)
        except head._Defer:
            pass
    if len(out)!=1:
        raise head._Defer
    return out


def _offer(route,system,known):
    """Only the immediately preceding question can be acknowledged."""
    if not ACK.search(system) or REJECT.search(system) or SWITCH.search(system) or ENDED.search(system):
        raise head._Defer
    s=_plain(system)
    if head.STOP.search(s) or re.search(r'[;?!]|\.\s+',s):
        raise head._Defer
    kind=_domain(s)
    if kind!=route:
        raise head._Defer
    packet=_partial(route,system)
    if not packet or not all(key in packet for key in head.ROUTES[route][3]):
        raise head._Defer
    for k,v in known.items():
        if k not in packet or v.value!=packet[k]:
            raise head._Defer
    return packet


class DraftState:
    """One per dialogue. Keep no raw turn history. All proposals are offline."""
    def __init__(self,engine):
        self.engine=engine
        self.turn=0
        self._clear('start')

    def _clear(self,status):
        self.route=None
        self.fields={}
        self.strength=(0,)*6
        self.last=None
        self.status=status

    def reset(self):
        self._clear('reset')
        self.turn=0

    def trace(self):
        if self.route is None:
            return {}
        return {k:dict(role=v.source,turn=v.turn,start=v.start,end=v.end,
                       strength=self.strength[SIGNATURES[self.route].index(k)])
                for k,v in self.fields.items()}

    def _tick(self,new,refresh):
        names=SIGNATURES[self.route]
        if not new.keys()<=set(names):
            raise head._Defer
        flags=[n in new for n in names]+[False]*(5-len(names))+[refresh]
        old=tuple(0 if fresh else self.strength[i] for i,fresh in enumerate(flags))
        signal=tuple(h.Q if fresh else 0 for fresh in flags)
        state,r=self.engine.step(old+signal+(0,)*20,MEMORY,ZEROS)
        if any(r):
            raise ArithmeticError('memory carry')
        self.strength=state[:6]
        if state[5]<FLOOR:
            self._clear('expired')
            return False
        self.fields.update(new)
        # A forgotten preference is not silently dropped from a valid call.
        if any(state[names.index(k)]<FLOOR for k in self.fields):
            self._clear('expired')
            return False
        return True

    def _draft(self,allow_transaction=False):
        route=self.route
        values={k:v.value for k,v in self.fields.items()}
        result=head._choose(head.ROUTES[route][2],{route:values},self.engine)
        if result is None:
            self.status='pending_fields'
            return None
        if route in TRANSACTION and not allow_transaction:
            self.status='pending_confirm'
            return None
        key=(route,tuple(result['parameters'].items()))
        if key==self.last:
            self.status='repeat'
            return None
        self.last=key
        self.status='draft'
        return result

    def step(self,text,seven_class_zero_based,previous_system='',method_hint=None):
        self.turn+=1
        if previous_system is None:
            previous_system=''
        if (type(text) is not str or type(previous_system) is not str or not text.isprintable()
            or not previous_system.isprintable() or not 1<=len(text)<=240 or len(previous_system)>600
            or isinstance(seven_class_zero_based,bool) or not isinstance(seven_class_zero_based,Integral)
            or not 0<=seven_class_zero_based<=6
            or method_hint is not None and (type(method_hint) is not str or method_hint not in INDEX)):
            return self._clear('invalid')
        try:
            return self._step(text,int(seven_class_zero_based),previous_system,method_hint)
        except head._Defer:
            return self._clear('ambiguous')

    def _step(self,text,label,system,hint):
        s=_plain(text)
        if REJECT.search(s) or NO_MORE.fullmatch(s):
            return self._clear('rejected')
        if not s or re.search(r'[;?!]|\.\s+',s) or SWITCH.search(s):
            return self._clear('unrelated')
        if self.route is not None and (ENDED.search(system) or SWITCH.search(system) or
                                       _conflicting_prompt(self.route,system)):
            self._clear('ended')
        if hint is not None and self.route is not None and self.route!=INDEX[hint]:
            self._clear('changed_method')
        if YES.fullmatch(s):
            if (self.route not in TRANSACTION or not system or self.turn<2 or
                self.status=='draft' or '?' in text):
                return self._clear('unbound_yes')
            packet=_offer(self.route,system,self.fields)
            fresh={k:v for k,v in packet.items() if k not in self.fields}
            items=_ground(fresh,system,'SYSTEM',self.turn-1)
            if self._tick(items,True):
                return self._draft(True)
            return None
        fixing=FIX.match(s)
        if fixing:
            if self.route is None or '?' in text:
                return self._clear('unbound_change')
            bag=_correction(self.route,s,_prompt(self.route,system))
            fresh=_ground(bag,text,'USER',self.turn)
            if self._tick(fresh,True):
                return self._draft()
            return None
        if head.STOP.search(s):
            return self._clear('ambiguous')
        domain=_domain(s)
        if domain is not None:
            if label!=head.ROUTES[domain][2] or hint is not None and INDEX[hint]!=domain:
                return self._clear('wrong_role')
            values=_partial(domain,text)
            # Starting a fresh instruction never inherits old filters.
            old_key=self.last if domain==self.route else None
            self._clear('new')
            self.route=domain
            self.last=old_key
            fresh=_ground(values,text,'USER',self.turn)
            if self._tick(fresh,True):
                return self._draft()
            return None
        if self.route is None:
            return self._clear('no_role')
        asked=_prompt(self.route,system)
        if asked is not None:
            if '?' in text:
                return self._clear('ambiguous')
            value=_answer(asked,s)
            if asked in self.fields and self.fields[asked].value!=value:
                return self._clear('unmarked_change')
            fresh=_ground({asked:value},text,'USER',self.turn)
            if self._tick(fresh,True):
                return self._draft()
            return None
        if not system or ACK.search(system) or not HOLD.fullmatch(s):
            return self._clear('unbound_reply')
        if self._tick({},False):
            self.status='waiting'
        return None
