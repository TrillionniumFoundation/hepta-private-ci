"""Two-text confirmation readout for offline drafts only. No files, network or accounts.
The caller supplies the preceding SYSTEM text, current USER text and a Q38 engine.
"""
import re
import argument_field as af
import hia_q38 as h

KEYS=('restaurant_name','location','time','number_of_seats','date','track','artist','device','album')
PROFILES=(('Restaurants_2','ReserveRestaurant'),('Music_3','PlayMedia'))
ZERO=(0,)*20


def _layer(pairs):
    return tuple((a,b,h.S//2,h.S//2,0) for a,b in pairs)+((0,)*5,)*(20-len(pairs))


# 0..8 are SYSTEM pointers, 9..17 USER pointers. All other leaves are binary.
# Half-sums of the staggered amplitudes select one of four source states.
PASS=[(i,i) for i in range(9)]
WEIGHTS=(
 _layer([(i,i+9) for i in range(9)]+[(24,25),(26,18),(27,19),(21,22),(20,23)]),
 _layer(PASS+[(9,10),(11,11),(12,12),(13,13)]),
 _layer(PASS+[(9,12),(10,12),(11,11)]))


def _read(engine,route,fields,edit,yes,checked,clean):
    if route not in (0,1):
        return None
    valid=set(KEYS[:5] if route==0 else KEYS[5:])
    if not (fields.keys()|edit.keys())<=valid or len(edit)>1:
        return None
    x=[h.Q//2*int(k in fields) for k in KEYS]+[h.Q*int(k in edit) for k in KEYS]
    x.extend(h.Q*int(v) for v in (route==0,route==1,checked,yes,bool(edit),clean,
                                  'restaurant_name' in fields,'location' in fields,
                                  'time' in fields,'track' in fields))
    x=tuple(x)+(0,)*4
    for layer in WEIGHTS:
        y,c=engine.step(x,layer,ZERO)
        if any(c):
            raise ArithmeticError('unexpected confirmation carry')
        x=y+(0,)*12
    # Exactly one USER signal (plain affirmation XOR one explicit edit).
    if y[11]!=h.Q//2 or sum(v==h.Q for v in y[9:11])!=1:
        return None
    service,method=PROFILES[y[9:11].index(h.Q)]
    result={}
    for k,v in zip(KEYS,y[:9]):
        src,tail=divmod(v,h.Q//4)
        if tail or src not in range(4):
            raise ArithmeticError('non-integral pointer')
        if src:
            result[k]=(edit if src>=2 else fields)[k]
    return dict(service=service,method=method,parameters=result)


class _Reject(Exception):
    pass


def _r(pattern):
    return re.compile(pattern,re.I)


VETO=_r(r"\b(?:no|not|never|none|neither|without|cannot|cancel(?:led|ed)?|undo|withdraw|skip|stop|wait|"
        r"hold|forget|ignore|reject|unless|if|maybe|perhaps|unsure|uncertain|might|another|"
        r"anything else|something else|already|booked|reserved|confirmed|done|completed|instead of|"
        r"now playing|playing now|was|were|did|or|except|also|after|before|later|around|between)\b|n['’]t\b")
FORBID=_r(r'\b(?:alarm|weather|ticket|tickets|flight|taxi|hotel|ride|train|movie|film|video|playlist|'
          r'message|email|payment|charge|pay|buy|purchase|call|order|address|phone|password)\b')
BAD_NAME=_r(r"\b(?:the same|that|those|these|my|this|his|hers|your|our|me|you|they|them|here|there|it|one|some|"
            r"any|anywhere|unknown|something|whatever|please|want|yes|unsure|forgot|tomorrow|today|tonight|"
            r"morning|afternoon|evening|next|time|date|guests?|people|persons?|table|reservation|"
            r"called|named|titled|in|on|at|by|with|for|from|to|and|but|change|instead|actually|can|would|"
            r"should|will|go ahead|song|music|track|artist|album|play|book|reserve)\b")
INTRO=_r(r"^(?:(?:shall|should|may|can|could) i |would you (?:like|want) (?:me to |to )?|"
         r"do you (?:want|need) (?:me to |to )?|(?:please |can you |could you )?confirm (?:that )?"
         r"(?:you (?:want|would like) (?:me )?to |the following(?: details)?[: ,]+)?)"
         r"(?:go ahead and |proceed to )?")
ENDING=_r(r"[,;. ]+(?:is (?:that|this|everything) (?:correct|right|ok|okay|fine)|"
          r"does (?:that|this|it) (?:look|sound) (?:right|correct|good|fine|ok|okay)|"
          r"(?:should|shall|can|may) i (?:proceed|go ahead|confirm|book it|play it|make the reservation)|"
          r"(?:can you |please )?confirm(?: (?:that|this|these details))?|right|correct)$")
RECAP=_r(r"^(?:you(?:['’]d| would) like (?:me to |to )?|you want (?:me to |to )?|"
         r"i(?:['’]ll| will| can) (?:go ahead and )?|i(?:['’]m| am) going to |"
         r"(?:i have|we have) |i understand (?:that )?you want (?:me )?to |"
         r"your |the details are[: ,]+)")
TABLE=_r(r"^(?:(?:(?:book|reserve|make|get|arrange|confirm) (?:you )?)?(?:(?:a|the|your) )?"
         r"(?:(?:restaurant |dinner |lunch |breakfast )?reservation|table|booking|seats?)|"
         r"(?:book|reserve) (?:a )?(?:restaurant|dinner|lunch|breakfast))\b")
PLAYER=_r(r"^(?:play|start playing|put on|listen to) (?:(?:you |me )?(?:the |a )?"
          r"(song|track|tune) (?:called |named |titled )?)?")
CLOCK=_r(r'\b(?:(?:at|for) )?((?:1[0-2]|0?[1-9])(?::[0-5][0-9])? ?(?:am|pm)|'
         r'(?:[01]?[0-9]|2[0-3]):[0-5][0-9])\b')
MONTH=r'(?:'+'|'.join(af.MONTHS)+r')'
DAY=r'(?:'+'|'.join(af.DAYS)+r')'
NUM=r'(?:3[01]|[12][0-9]|0?[1-9])(?:st|nd|rd|th)?'
DATE=_r(r'\b(?:(?:on|for) )?((?:the )?day after tomorrow|today|tomorrow|tonight|'
        r'(?:(?:this|next|coming) )?'+DAY+r'|'+MONTH+r' (?:the )?'+NUM+r'(?:,? 20[0-9]{2})?|'
        r'(?:the )?'+NUM+r' of '+MONTH+r'(?:,? 20[0-9]{2})?|20[0-9]{2}-[01][0-9]-[0-3][0-9])\b')
PARTY=_r(r'\b(?:for (?:a )?(?:party of |group of )?|(?:a )?(?:party|group) of )([1-6])(?: guests| people| persons| diners| seats)?\b')
DEVICE=_r(r'\b(?:on|in|using|through) (?:the |your |my )?(living room|kitchen|patio)(?: speaker)?$')
YES=_r(r"(?:(?:yes|yeah|yep|sure|absolutely|certainly|ok|okay)(?:[, ]+(?:please|please do|do (?:it|that)|"
       r"(?:that|this|it)(?:['’]s| is) (?:right|correct|fine|good|perfect)|(?:please )?go ahead|"
       r"(?:please )?(?:play|book|reserve) it|i (?:agree|confirm)|sounds (?:great|good)))?|"
       r"correct|right|(?:that|this|it)(?:['’]s| is) (?:correct|right|good|fine|perfect)|"
       r"please do|(?:please )?(?:go ahead|proceed|confirm|book it|reserve it|play it)|"
       r"i confirm|sounds (?:good|great)|that (?:sounds|looks) (?:good|great|correct)|that works)")
CORRECT=_r(r"^(?:yes[, ]+(?:but )?|actually[, ]+)?(?:please )?"
           r"(?:(?:change|switch|set|move) (?:the |my )?([a-z ]{1,22}?) to |make (?:that|it) )(.+?)(?: instead)?$")
EDIT_NAMES={'restaurant':'restaurant_name','restaurant name':'restaurant_name','location':'location','city':'location',
            'party size':'number_of_seats','number of seats':'number_of_seats','number of guests':'number_of_seats',
            'date':'date','time':'time','song':'track','track':'track','artist':'artist','device':'device','album':'album'}


def _strip(s):
    return s.strip().rstrip('.?!').strip()


def _literal(s,place=False):
    v=s.strip()
    if len(v)>2 and (v[0],v[-1]) in (('"','"'),('“','”'),("'","'"),('‘','’')):
        v=v[1:-1]
    if (not 1<=len(v)<=88 or len(v.split())>9 or not any(c.isalpha() for c in v)
            or v!=v.strip() or '_' in v or not re.fullmatch(r"[\w &.'’+\-]+",v)
            or BAD_NAME.search(v)):
        raise _Reject
    if place and (any(c.isdigit() for c in v) or any(not word[0].isupper() and word not in
                 ('de','du','los','del','las','la','da','el') for word in v.split())):
        raise _Reject
    return v


def _value(k,v):
    if k=='time':
        m=CLOCK.fullmatch(v)
        if m and af.clock(m[1]):
            return m[1]
    elif k=='date':
        m=DATE.fullmatch(v)
        if m and af.day(m[1],af.ANCHOR):
            return m[1]
    elif k=='device':
        m=_r(r'(?:(?:on|in|using|through) )?(?:the |your )?(kitchen|living room|patio)(?: speaker)?').fullmatch(v)
        if m:
            return m[1]
    elif k=='number_of_seats':
        m=_r(r'(?:for )?(?:a party of )?([1-6])(?: people| guests| persons| seats| diners)?').fullmatch(v)
        if m:
            return m[1]
    else:
        return _literal(v,k=='location')
    raise _Reject


def _take(expr,s,fields,key):
    matches=list(expr.finditer(s))
    if len(matches)>1:
        raise _Reject
    if not matches:
        return s
    m=matches[0]
    fields[key]=_value(key,m[1])
    return (s[:m.start()].rstrip(' ,')+' '+s[m.end():].lstrip(' ,')).strip(' ,')


def _restaurant(body):
    m=TABLE.match(body)
    if not m:
        raise _Reject
    fields={}
    rest=body[m.end():].strip(' ,')
    for rex,key in ((CLOCK,'time'),(DATE,'date'),(PARTY,'number_of_seats')):
        rest=_take(rex,rest,fields,key)
    m=_r(r'(?:at|for|with) (?:the restaurant |restaurant )?(.+?) (?:located )?in (.+)').fullmatch(rest)
    if not m:
        raise _Reject
    fields.update(restaurant_name=_literal(m[1]),location=_literal(m[2],True))
    return fields


def _song(body):
    m=PLAYER.match(body)
    if not m:
        raise _Reject
    fields={}
    rest=_take(DEVICE,body[m.end():].strip(),fields,'device')
    chunks=re.split(r'\s+(by|from (?:the )?album|on (?:the )?album)\s+',rest,flags=re.I)
    title=chunks[0].strip(' ,')
    for marker,value in zip(chunks[1::2],chunks[2::2]):
        key='artist' if marker.lower()=='by' else 'album'
        if key in fields:
            raise _Reject
        fields[key]=_literal(value.strip(' ,'))
    if not m[1] and not fields and not title.startswith(('"','“',"'","‘")):
        raise _Reject
    fields['track']=_literal(title)
    return fields


def _system(raw):
    s=_strip(raw)
    s=_r(r"^(?:ok|okay|alright|certainly|sure|great|all right)[,. ]+").sub('',s,count=1)
    a,b=INTRO.match(s),ENDING.search(s)
    if not a and not b:
        raise _Reject
    if a:
        s=s[a.end():b.start() if b else len(s)]
    else:
        s=RECAP.sub('',s[:b.start()],count=1)
    if not s or re.search(r'[!?;]|\.\s+',s) or _r(r'\band\b').search(s):
        raise _Reject
    if TABLE.match(s):
        return 0,_restaurant(s)
    if PLAYER.match(s):
        return 1,_song(s)
    raise _Reject


def _user(raw,route):
    s=_strip(raw)
    s=_r(r'^(?:yes[, ]+)?(?:please )?go ahead and (play|book|reserve) it$').sub(r'yes, \1 it',s)
    if '?' in raw or re.search(r'[;!]|\.\s+|\band\b',s,re.I):
        raise _Reject
    s=_r(r'[, ]+(?:please|thank you|thanks)$').sub('',s)
    if YES.fullmatch(s):
        if (route==1 and _r(r'\b(?:book|reserve) it\b').search(s)
                or route==0 and _r(r'\bplay it\b').search(s)):
            raise _Reject
        return True,{}
    m=CORRECT.fullmatch(s)
    if not m:
        raise _Reject
    if m[1]:
        key=EDIT_NAMES.get(m[1].casefold())
        if not key:
            raise _Reject
        return False,{key:_value(key,m[2])}
    possible=('time','number_of_seats','date') if route==0 else ('device',)
    fitted={}
    for k in possible:
        try:
            fitted[k]=_value(k,m[2])
        except _Reject:
            continue
    if len(fitted)!=1:
        raise _Reject
    return False,fitted


def propose(previous_system,text,engine):
    """Return one old-schema literal proposal, or None. No inference of permission."""
    if not all(type(s) is str and s.isprintable() and s.strip() and len(s)<=bound
               for s,bound in ((previous_system,420),(text,140))):
        return None
    if any(VETO.search(s) or FORBID.search(s) or re.search(r'\s{2,}',s) for s in (previous_system,text)):
        return None
    try:
        route,base=_system(previous_system)
        yes,delta=_user(text,route)
    except _Reject:
        return None
    if any(v not in previous_system for v in base.values()) or any(v not in text for v in delta.values()):
        return None
    return _read(engine,route,base,delta,yes,True,True)
