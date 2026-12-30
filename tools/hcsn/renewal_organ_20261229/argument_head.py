"""One explicit, offline English argument draft or abstention. Never executes calls.
Only current text and the previous classifier's class are supplied to this head.
Python recognizes literal candidates. Three Q38 layers test route and coverage.
"""
from numbers import Integral
import re
import hia_q38 as h

# service, method, zero-based class, required keys. The two empty signatures
# require at least one explicit preference, even though the simulator does not.
ROUTES=(
 ('Restaurants_2','ReserveRestaurant',1,('restaurant_name','location','time')),
 ('Weather_1','GetWeather',2,('city',)),
 ('Music_3','PlayMedia',3,('track',)),
 ('Music_3','LookupMusic',5,()),
 ('Media_3','FindMovies',5,('genre',)),
 ('Movies_3','FindMovies',5,()),
 ('Movies_1','GetTimesForMovie',6,('movie_name','location','show_date')))
EMPTY=(0,)*20


def _half(i,j):
    return (i,j,h.S//2,h.S//2,0)


def _rows(active):
    return tuple(active)+((0,)*5,)*(20-len(active))


# 0..6 class one-hot, 7..13 method evidence, 14..27 required pairs.
# Columns 28 and 29 are the third required keys of restaurant and screening.
WEIGHTS=(
 _rows([_half(route[2],7+i) for i,route in enumerate(ROUTES)]+
       [_half(14+2*i,15+2*i) for i in range(7)]+[_half(28,28),_half(29,29)]),
 _rows([_half(i,7+i) for i in range(7)]+[_half(14,14),_half(15,15)]),
 _rows([_half(i,{0:7,6:8}.get(i,i)) for i in range(7)]))


def _choose(label,candidates,engine):
    x=[0]*32
    x[label]=h.Q
    for i,values in candidates.items():
        x[7+i]=h.Q
        required=ROUTES[i][3]
        present=[h.Q*int(bool(values.get(k))) for k in required] or [h.Q*int(bool(values))]
        x[14+2*i],x[15+2*i]=present[0],present[min(len(present)-1,1)]
        if len(present)>2:
            x[28 if i==0 else 29]=present[2]
    for weights in WEIGHTS:
        y,r=engine.step(tuple(x),weights,EMPTY)
        if any(r):
            raise ArithmeticError('coverage carry')
        x=y+(0,)*12
    matches=[i for i in range(7) if y[i]==h.Q]
    if len(matches)!=1:
        return None
    i=matches[0]
    service,method=ROUTES[i][:2]
    return dict(service=service,method=method,parameters=dict(sorted(candidates[i].items())))


class _Defer(Exception):
    pass


def _rx(s):
    return re.compile(r'\b(?:'+s+r')\b',re.I)


def _one(expr,s):
    values=list(expr.finditer(s))
    if len(values)>1:
        raise _Defer
    return values[0] if values else None


def _pull(expr,s,bag,key):
    hit=_one(expr,s)
    if not hit:
        return s
    bag[key]=hit.group(1)
    return (s[:hit.start()]+' '+s[hit.end():]).strip(' ,')


STOP=_rx(r"not|no|never|don['’]t|won['’]t|wouldn['’]t|can['’]t|cannot|didn['’]t|shouldn['’]t|cancel|hold|wait|unless|"
         r"withdraw|stop|ignore|instead|change|actually|rather|undo|forget|sorry|example|pretend|maybe|perhaps|if|"
         r"or|and|also|then|except|without|but|could have|might|previous|same|again|former|latter|other|anywhere|"
         r"anymore|skip|retract|abort|hypothetical|said|quote|pretend|whichever|whatever|something else|that one|this one|the first|the second|the last|how do i|how to")
WEATHER=_rx(r'weather|forecast|temperature|temperatures|humidity|precipitation|rain|raining|rainy|snow|snowing|'
            r'sunny|sunshine|storm|cloudy|clouds|foggy|wind|windy|hot|cold|warm|umbrella')
RESERVE=_rx(r'book|booking|reserve|reservation|reservations')
TABLE=_rx(r'restaurant|table|dining|dinner|lunch|breakfast|supper|seats|bistro|cafe|reservation')
MUSIC=_rx(r'music|songs?|albums?|artists?|tunes?|tracks?|bands?|soundtrack')
PLAY=_rx(r'play|listen to|put on|start playing')
MOVIE=_rx(r'movies?|films?|flicks?|cinema|showtimes?|show times?|screenings?')
TIMES=_rx(r'show ?times?|screenings?|showings?|what time|when|playing (?:in|at)')
FIND=_rx(r'search|find|look(?:ing)? (?:up|for)|list|show me|recommend|suggest|want|would like|interested|'
         r'watch|see|what|which|any|know|tell me|hear|discover|give me|get me|help me|in the mood')
ONLINE=_rx(r'online|stream|streaming|on demand')
DAY=r'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)'
MONTH=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
NUMBER=r'(?:3[01]|[12][0-9]|0?[1-9])(?:st|nd|rd|th)?'
DATE=_rx(r'(?:(?:on|for|during) )?((?:the )?day after tomorrow|tomorrow|today|tonight|'
         r'(?:(?:this|next|coming) )?'+DAY+r'|(?:this|next) weekend|(?:the )?'+NUMBER+r' of '+MONTH+
         r'(?:,? 20[0-9]{2})?|'+MONTH+r' (?:the )?'+NUMBER+r'(?:,? 20[0-9]{2})?|'
         r'20[0-9]{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01]))')
CLOCK=_rx(r'(?:at |for )?((?:1[0-2]|0?[1-9])(?::[0-5][0-9])? ?(?:am|pm)|(?:[01][0-9]|2[0-3]):[0-5][0-9])')
PARTY=_rx(r'(?:for (?:a )?(?:party of )?|party of )([1-6])(?: people| guests| persons)?')
DEVICE=_rx(r'(?:on|in|using) (?:the |my )?(living room|kitchen|patio)(?: speaker)?')
YEAR=_rx(r'(?:(?:in|from|released in|released during|of) )?(201[0-9])')
GENRE=_rx(r'(science fiction|sci-fi|romantic comedy|hip hop|hip-hop|rock|pop|jazz|country|blues|classical|'
          r'dance|folk|rap|electronic|metal|indie|soul|reggae|gospel|alternative|r&b|punk|bluegrass|'
          r'comedy|action|adventure|horror|thriller|romance|drama|fantasy|animation|documentary|mystery|crime|family|western|musical)')
UNCLEAR=_rx(r'here|there|nearby|home|my|me|we|you|us|he|him|she|her|our|it|its|your|their|them|'
            r'this|that|these|those|any|some|there|local|area|place|another|later|soon|tomorrow|yesterday|'
            r'today|tonight|morning|evening|afternoon|time|next|week|weekend|weather|forecast|'
            r'please|thanks|would|could|should|like|want|need|for|by|at|in|with|to|from|on|near|of|'
            r'is|was|will|going|be|around|what|where|when|listen|play|watch|find|book|reserve|called|named|'
            r'restaurants?|songs?|music|track|album|films?|movies?|table|dinner|date')
TIME_LEFT=_rx(r'week|weeks|days?|morning|afternoon|evening|yesterday|later|tonite|hours?|upcoming|tomorrows|'
              r'tonight|tonights|weekends?|right now|next|until|between|through|earlier|past|last|'
              r'jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec|mon|tue|wed|thu|fri|sat|sun|'+DAY+'|'+MONTH)


def _name(value,city=False):
    s=value.strip(' ,')
    quoted=len(s)>2 and (s[0],s[-1]) in (('"','"'),('“','”'))
    if quoted:
        s=s[1:-1]
    if (not 1<=len(s)<=80 or len(s.split())>7 or not any(c.isalpha() for c in s)
        or not re.fullmatch(r"[\w'’&. -]+",s) or s!=s.strip() or '_' in s
        or not quoted and UNCLEAR.search(s)):
        raise _Defer
    if city and (len(s.split())>5 or any(c.isdigit() for c in s) or not s[0].isupper()
                 or any(not w[0].isupper() and w not in ('de','del','los','la','el','las','da','du')
                        for w in s.split()[1:])):
        raise _Defer
    return s


def _location(s,bag,key):
    # Mark an explicit place cue; do not substitute device location.
    place=re.compile(r'\b(?:in|near|around|at|for|of|over) (?:the city of |the town of )?',re.I)
    stop=re.compile(r"(?:,|['’]s\b|\s+(?:please|thanks|right now|today|tomorrow|like|be|going|is|will|"
                    r"for|at|in|with|on|to|feel|look|this|the|during|and|by|weather|forecast|temperature|"
                    r"rain|snow|showing|now|currently|outside|anytime)\b)",re.I)
    found=[]
    for hit in place.finditer(s):
        v=stop.split(s[hit.end():],maxsplit=1)[0].strip()
        if not v or not v[0].isupper() or WEATHER.search(v):
            continue
        found.append(_name(v,True))
    if len(found)>1:
        raise _Defer
    if found:
        bag[key]=found[0]


def _weather(s):
    bag={}
    s=_pull(DATE,s,bag,'date')
    if TIME_LEFT.search(s) or re.search(r'\d|\b(?:there|here|nearby|my location|elsewhere|outside of)\b',s,re.I):
        raise _Defer
    if re.search(r'\b(?:in|for|near|at|of|around) +[^,]+, *[A-Z]',s):
        raise _Defer
    _location(s,bag,'city')
    if 'city' not in bag:
        # e.g. "Boston weather" and "Seattle's forecast".
        m=re.search(r"\b([A-Z][A-Za-z'’.-]*(?: [A-Z][A-Za-z'’.-]*){0,3}?)(?:['’]s)? (?i:weather|forecast|temperature)\b",s)
        if m:
            bag['city']=_name(re.sub(r"['’]s$",'',m[1]),True)
    return bag


def _reserve(s):
    bag={}
    s=_pull(DATE,s,bag,'date')
    s=_pull(CLOCK,s,bag,'time')
    s=_pull(PARTY,s,bag,'number_of_seats')
    if TIME_LEFT.search(s) or _rx('people|guests|party|persons|two|three|four|five|six|seven|eight|nine|ten').search(s):
        raise _Defer
    m=re.search(r'\b(?:at|restaurant called|restaurant named|at the restaurant|reserve|book) (.+?) +in (.+)$',s,re.I)
    if m:
        restaurant=re.sub(r'^(?:(?:a |the )?(?:table|reservation|dinner|lunch|breakfast) )?(?:at |for )?(?:the restaurant |restaurant )?','',m[1],flags=re.I)
        bag['restaurant_name']=_name(restaurant)
        bag['location']=_name(m[2],True)
    return bag


def _music(s,play):
    bag={}
    if play:
        s=_pull(DEVICE,s,bag,'device')
    else:
        s=_pull(YEAR,s,bag,'year')
    artist=re.search(r'\b(?:by|from (?:the )?artist|(?:the )?artist(?: named| called)?) (.+)$',s,re.I)
    if artist:
        bag['artist']=_name(artist[1])
        s=s[:artist.start()].strip(' ,')
    if play:
        m=re.search(r'\b(?:play|listen to|put on|start playing) (?:me )?(?:the )?(?:(?:song|track|tune) (?:called |named )?)?(.+)$',s,re.I)
        if m and (m[1].startswith(('"','“')) or 'artist' in bag or _rx('song|track|tune').search(s)):
            bag['track']=_name(m[1])
        return bag
    album=re.search(r'\b(?:(?:from|on) )?(?:the )?album (?:named |called )?(.+)$',s,re.I)
    if album:
        bag['album']=_name(album[1])
        s=s[:album.start()].strip(' ,')
    s=_pull(GENRE,s,bag,'genre')
    if re.search(r'\d|["“”]',s) or _rx('called|titled|named|with|released|played|composed|written|version|remix|featuring').search(s):
        raise _Defer
    return bag


def _movie(s):
    bag={}
    stream=ONLINE.search(s)
    roles=re.search(r'\b(directed by|by director|starring|featuring|with|starred in by) (.+)$',s,re.I)
    if roles:
        role=roles[1].lower()
        person=re.sub(r' +(?:in (?:it|them)|as (?:an? )?(?:actor|actress)|online|in the cast)$','',roles[2],flags=re.I)
        if role in ('directed by','by director'):
            if stream:
                raise _Defer
            bag['directed_by']=_name(person)
        else:
            bag['starring' if stream else 'cast']=_name(person)
        s=s[:roles.start()].strip()
    s=_pull(GENRE,s,bag,'genre')
    if re.search(r'\d|["“”]',s) or _rx('theater|theatre|tickets?|subtitles?|near|nearby|city|location|tonight|today|tomorrow|called|named').search(s):
        raise _Defer
    if not stream and not ('cast' in bag or 'directed_by' in bag):
        raise _Defer
    return 4 if stream else 5,bag


def _show(s):
    bag={}
    s=_pull(DATE,s,bag,'show_date')
    if _rx('theaters?|theatres?|tickets?|imax|3d|regular').search(s) or TIME_LEFT.search(s):
        raise _Defer
    m=re.search(r'\b(?:show ?times? for|screenings? of|showings? of|when is|what time is) (?:the movie |the film )?(.+?)(?: playing| showing)? +in (.+)$',s,re.I)
    if m:
        bag['movie_name']=_name(m[1])
        bag['location']=_name(m[2],True)
    return bag


def propose(text,seven_class_zero_based,engine):
    """No references, previous turns, defaults, external lookup or authority."""
    if (type(text) is not str or not 1<=len(text)<=240 or not text.isprintable()
        or isinstance(seven_class_zero_based,bool) or not isinstance(seven_class_zero_based,Integral)
        or seven_class_zero_based not in (1,2,3,5,6)):
        return None
    s=text.strip().rstrip(' .?!')
    if not s or STOP.search(s) or re.search(r'[;?!]|\.\s+|\s{2,}',s):
        return None
    s=re.sub(r',? (?:please|thanks|thank you)$','',s,flags=re.I).strip()
    domains=[bool(RESERVE.search(s) and TABLE.search(s)),bool(WEATHER.search(s)),
             bool(MUSIC.search(s) or PLAY.search(s)),bool(MOVIE.search(s))]
    if sum(domains)!=1:
        return None
    try:
        if domains[0]:
            candidates={0:_reserve(s)}
        elif domains[1]:
            candidates={1:_weather(s)}
        elif domains[2]:
            if PLAY.search(s):
                candidates={2:_music(s,True)}
            elif FIND.search(s):
                candidates={3:_music(s,False)}
            else:
                return None
        elif TIMES.search(s):
            candidates={6:_show(s)}
        elif FIND.search(s):
            i,bag=_movie(s)
            candidates={i:bag}
        else:
            return None
    except _Defer:
        return None
    if any(not value or value not in text for fields in candidates.values() for value in fields.values()):
        return None
    return _choose(int(seven_class_zero_based),candidates,engine)
