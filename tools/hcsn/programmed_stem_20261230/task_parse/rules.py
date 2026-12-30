"""Typed candidates on untouched character coordinates. All patterns are authored."""
from datetime import date
from calendar import monthrange
from functools import lru_cache
import re

NUMBER = (r"(?:\d{1,2}|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
          r"(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?|"
          r"nineteen|eighteen|seventeen|sixteen|fifteen|fourteen|thirteen|twelve|eleven|"
          r"ten|nine|eight|seven|six|five|four|three|two|one|zero|a dozen)")
ORD = (r"(?:\d{1,2}(?:st|nd|rd|th)?|(?:twenty|thirty)[ -](?:first|second|third|fourth|"
       r"fifth|sixth|seventh|eighth|ninth)|first|second|third|fourth|fifth|sixth|"
       r"seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|"
       r"sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth)")
MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november|"
         r"december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\.?")
DAY = r"(?:mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
PART = r"(?:morning|afternoon|evening|night|midday|noon|midnight|dawn|dusk)"
YEAR = r"(?:(?:,\s*|\s+)\d{4})?"
DATE = (rf"(?:the day after tomorrow|day after tomorrow|tomorrow|today|yesterday|tonight|"
        rf"right now|now|(?:this|next|last|coming|upcoming|following)(?: coming)? "
        rf"(?:{DAY}|weekend|week|month|year|{PART})|{DAY}|"
        rf"in (?:{NUMBER}|an?|a few) (?:minutes?|hours?|days?|weeks?|months?)|"
        rf"{MONTH}\s+(?:the )?{ORD}{YEAR}|(?:the )?{ORD}(?: of)?\s+{MONTH}{YEAR}|"
        rf"(?:the )?\d{{1,2}}(?:st|nd|rd|th)|\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|"
        rf"(?:early |late )?{PART})")
HOUR = r"(?:[01]?\d|2[0-3]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
MERIDIAN = r"(?:[ap]\.m\.?|[ap]m)"
CLOCK = (rf"(?:{HOUR}:[0-5]\d(?:\s*{MERIDIAN})?|{HOUR}\s*{MERIDIAN}|"
         rf"{HOUR}\s+o['’]?clock(?:\s*{MERIDIAN})?|(?:half|quarter) (?:past|to) {HOUR})")
QUOTES = re.compile(r'''"([^"\n]+)"|“([^”\n]+)”|(?<!\w)'([^'\n]*(?:'(?=\w)[^'\n]+)*)'(?!\w)|‘([^’\n]+)’''')
BOUNDARY = r"(?<!\w)"
END = r"(?!\w)"
CITY = (
    "new york city|new york|san francisco|los angeles|san jose|san diego|new orleans|washington dc|"
    "salt lake city|las vegas|kansas city|saint louis|st louis|san antonio|boston|chicago|seattle|"
    "portland|denver|atlanta|dallas|houston|philadelphia|miami|austin|pittsburgh|cleveland|"
    "detroit|phoenix|charlotte|baltimore|nashville|london|paris|tokyo|berlin|madrid|dublin|rome|"
    "sydney|toronto|vancouver|montreal|seoul|shanghai|beijing|hong kong|new delhi|mumbai|"
    "san juan|mexico city|sao paulo|são paulo|cape town|amsterdam|osaka|lisbon|barcelona|"
    "vienna|bangkok|taipei|buenos aires|rio de janeiro|melbourne|brisbane|auckland"
)
REGION = frozenset((
    "usa|us|u.s.|united states|united kingdom|uk|england|france|germany|italy|spain|china|india|"
    "canada|australia|brazil|mexico|japan|ireland|scotland|austria|russia|sweden|portugal|"
    "alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|"
    "idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|"
    "minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|"
    "north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|"
    "south dakota|tennessee|texas|utah|vermont|virginia|washington state|west virginia|wisconsin|wyoming"
).split('|'))
SERVICE = (
    "google play music|amazon music|apple music|youtube music|groove shark|last fm|last.fm|"
    "iheart radio|iheartradio|google play|spotify|pandora|deezer|soundcloud|itunes|tidal|"
    "bandcamp|tunein|rhapsody|sirius xm|grooveshark|youtube|amazon prime music|zune"
)
GENRE = (
    "hip hop|hip-hop|r&b|country music|country|jazz|rock and roll|rock|pop|classical|"
    "heavy metal|blues|soul|electronic|reggae|folk|alternative|edm|rap|indie|punk|disco|techno"
)
CONDITION = (
    "partly cloudy|sunny|raining|rainy|rain|snowing|snowy|snow|hot|cold|warm|warmer|"
    "colder|chilly|freezing|cloudy|clear|humid|windy|frost|foggy|fog|dry|wet|hail|"
    "overcast|stormy|storm|thunderstorms|thunderstorm|drizzle|blizzard|sunshine|sleet"
)
CUISINE = ("italian|mexican|chinese|thai|indian|french|japanese|korean|american|greek|mediterranean|"
           "vegetarian|vegan|spanish|vietnamese|turkish|brazilian|caribbean|lebanese|moroccan")
WORK = ("video game|short story|comic book|tv series|tv show|television series|music video|"
        "painting|sculpture|drawing|song|album|book|novel|movie|film|podcast|game|artwork|"
        "photograph|picture|soundtrack|trailer|poster|series|show|comic")
STOP = frozenset(('please around near nearby by close nearest tomorrow tonight today for at in on from '
                  'with that which where who serving open served of this next after before during and '
                  'or between now right when is will would do does can could should to if like me '
                  'weather forecast temperature temperatures condition conditions restaurant restaurants '
                  'cinema cinemas theater theaters theatre theatres movie movies showing showtimes '
                  'playing book reserve get find looking a an the my our your us it be going '
                  'rain raining rainy snow snowing snowy sunny warm hot cold windy cloudy clear '
                  'people seats guests party table morning afternoon evening night time').split())


@lru_cache(maxsize=128)
def phrase(words):
    terms = sorted(words.split('|'),key=len,reverse=True)
    return re.compile(BOUNDARY+'(?:'+'|'.join(map(re.escape,terms))+')'+END,re.I)


def redact(text,spans):
    out = list(text)
    for a,b in spans:
        out[a:b] = '#'*(b-a)
    return ''.join(out)


def quoted(task,text,emit,review):
    spans = []
    for m in QUOTES.finditer(text):
        spans.append(m.span())
        a,b = m.span(m.lastindex)
        left = text[max(0,m.start()-60):m.start()].lower().rstrip()
        right = text[m.end():m.end()+30].lower().lstrip()
        rule = 'quoted_title'
        if task=='BookRestaurant':
            rule = 'quoted_city' if re.search(r'\b(?:in|city of)$',left) else 'quoted_restaurant'
        elif task=='GetWeather':
            rule = 'quoted_city'
        elif task=='SearchScreeningEvent':
            if re.search(r'\b(?:at|cinema|theater|theatre)(?: the)?$',left):
                rule = 'quoted_cinema'
            elif re.search(r'\b(?:in|city of)$',left):
                rule = 'quoted_city'
        elif task in ('PlayMusic','AddToPlaylist','SearchCreativeWork'):
            if re.search(r'\b(?:by|artist|author|creator)$',left):
                rule = 'quoted_creator' if task=='SearchCreativeWork' else 'quoted_artist'
            elif task!='SearchCreativeWork':
                if (re.search(r'\bplaylist(?: called| named)?$',left) or
                        re.match(r'playlist\b',right) or
                        (task=='AddToPlaylist' and re.search(r'\bto(?: my| the)?$',left))):
                    rule = 'quoted_playlist'
                elif re.search(r'\balbum(?: called| named)?$',left):
                    rule = 'quoted_album'
        emit(rule,a,b)
    masked = redact(text,spans)
    if re.search(r'["“”‘]|(?<!\w)\'(?=\w)',masked):
        review.update({'BookRestaurant':['restaurant','city'],'GetWeather':['city']}.get(task,['title']))
    return masked


def times(text,emit,review):
    occupied = []
    for pattern,rule in ((CLOCK,'clock_expr'),(DATE,'date_expr')):
        for m in re.finditer(BOUNDARY+pattern+END,redact(text,occupied),re.I):
            a,b = m.span()
            value = text[a:b]
            if value.lower()=='sun' and not re.search(r'\b(?:on|next|this)\s+$',text[:a],re.I):
                continue
            ordinal = re.search(r'(\d{1,2})(st|nd|rd|th)\b',value,re.I)
            if ordinal:
                n = int(ordinal[1])
                suffix = 'th' if 11<=n<=13 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th')
                if not 1<=n<=31 or ordinal[2].lower()!=suffix:
                    review.add('time')
            calendar = re.search(rf"({MONTH})\s+(?:the )?(\d{{1,2}})",value,re.I)
            if calendar:
                month = 'jan feb mar apr may jun jul aug sep oct nov dec'.split().index(calendar[1][:3].lower())+1
                year = re.search(r'\d{4}$',value)
                if not 1<=int(calendar[2])<=monthrange(int(year[0]) if year else 2000,month)[1]:
                    review.add('time')
            if re.fullmatch(r'\d{4}-\d{1,2}-\d{1,2}',value):
                try:
                    date(*map(int,value.split('-')))
                except ValueError:
                    review.add('time')
            if re.fullmatch(r'\d{1,2}/\d{1,2}(?:/\d{2,4})?',value):
                numbers = list(map(int,value.split('/')))
                if (min(numbers[:2])<=12 and numbers[0]!=numbers[1]) or min(numbers[:2])<1 or max(numbers[:2])>31 or min(numbers[:2])>12:
                    review.add('time')
            if re.search(r'^\d+(?::\d\d)?\s*[ap]',value,re.I) and not 1<=int(re.match(r'\d+',value)[0])<=12:
                review.add('time')
            occupied.append((a,b))
            emit(rule,a,b)
    plain = redact(text,occupied)
    for m in re.finditer(rf"\b(?:at|by|around|before|after|until|from)\s+({HOUR})(?![\w:]|[.-]\d)",plain,re.I):
        a,b = m.span(1)
        if re.match(r'\s+(?:people|guests|seats|persons|diners|of us|star|stars)\b',plain[b:],re.I):
            continue
        occupied.append((a,b))
        emit('hour_cued',a,b)
    for m in re.finditer(r'\b(?:at|around)\s+(2[4-9]|[3-9]\d)\b',redact(text,occupied),re.I):
        emit('clock_unclear',*m.span(1))
    if re.search(r'\b(?:or|between)\b',text,re.I) and re.search(
            rf"\b(?:at|around|between)\s+{HOUR}(?:\s*{MERIDIAN})?\s+(?:or|and)\s+{HOUR}\b",text,re.I):
        review.add('time')
    if re.search(r'(?<!\d)\d{1,2}:\d{1,2}(?!\d)',redact(text,occupied)):
        review.add('time')
    return redact(text,occupied)


def counts(text,emit,review):
    for m in re.finditer(BOUNDARY+NUMBER+END,text,re.I):
        a,b = m.span()
        left,right = text[:a].lower(),text[b:].lower()
        explicit = (re.search(r'\b(?:party|group|table|reservation|seating|booking|room|spot|seats?) (?:of|for)\s*$',left)
                    or re.search(r'\b(?:seats?|serves?|accommodate|we are)\s*$',left)
                    or re.match(r'\s+(?:people|persons?|guests?|seats?|diners?|adults?|of us|friends?)\b',right))
        if re.match(r'\s*(?:[/:.-]\d|hours?\b|minutes?\b|stars?\b|days?\b)',right):
            continue
        if explicit or re.search(r'\bfor\s*$',left):
            if m[0].lower() in ('0','zero') or re.match(rf"\s*(?:or|to|and|-)\s*{NUMBER}\b",right):
                review.add('party_size')
            else:
                unclear = re.match(r'\s*#+',right) and not explicit
                emit('party_cued' if explicit else 'party_unclear' if unclear else 'party_for',a,b)


def places(task,text,emit,review):
    for m in phrase('current location|near me|my location|nearby|here|where i am').finditer(text):
        emit('nearby',*m.span())
    found = []
    for m in phrase(CITY).finditer(text):
        a,b = m.span()
        if task!='GetWeather' and not re.search(
                r'\b(?:in|for|near|around|outside|at|of|to)\s+$',text[:a],re.I):
            continue
        if text[a:b].casefold()=='new york' and re.match(r'\s+state\b',text[b:],re.I):
            continue
        found.append((a,b))
        emit('known_city',a,b)
    basic = r'\b(?:in|near|around|outside of|city of|close to|located in)'
    if task=='GetWeather':
        basic = r'\b(?:in|for|at|near|around|outside of|city of|close to|located in)'
    for m in re.finditer(basic+r'\s+(?:the city of\s+)?',text,re.I):
        a = m.end()
        if any(i==a for i,j in found):
            if any(i==a and re.match(r'\s+or\s+\w+',text[j:],re.I) for i,j in found):
                review.add('city')
            continue
        words = []
        for w in re.finditer(r"[^\W\d_]+(?:['’.-][^\W\d_]+)*",text[a:]):
            if len(words)>=5 or text[a+(words[-1].end() if words else 0):a+w.start()].strip():
                break
            if w[0].lower() in STOP or (words and w[0].isupper() and len(w[0])==2):
                break
            words.append(w)
        if not words:
            continue
        b = a+words[-1].end()
        value = text[a:b].lower()
        if re.match(r'\s+or\s+',text[b:],re.I):
            review.add('city')
        if value in REGION or value.endswith((' state',' county',' park',' island',' airport',' lake')):
            emit('location_name',a,b)
        elif value not in {'current location','downtown','current','there','myself','town','area','local'}:
            clear = all(w[0][0].isupper() or w[0].lower() in ('de','del','la') for w in words)
            if not clear and re.search(r'\bcity of\s*$',text[:a],re.I):
                clear = True
            emit('city_cued' if clear else 'city_unclear',a,b)


def names(task,text,emit,review):
    # Named spans are bounded by explicit grammatical delimiters, not fuzzy lookup.
    ending = (r"(?=\s+(?:by|on|in|at|from|to|for|near|with|please|right now|now|"
              r"from the album|off the album|as|a rating of)\b|[#?!.;,]|$)")
    def named(prefix,rule,stop=ending):
        rx = r"\b(?:"+prefix+r")\s+([^#?!.;,\n]{1,96}?)"+stop
        for m in re.finditer(rx,text,re.I):
            a,b = m.span(1)
            v = m[1].strip().lower()
            if not v or v in {'me','the','this','a','my','music','song','songs','a song','anything',
                              'cinema','theater','theatre','something','a movie','a table','it','us'}:
                continue
            if rule in ('title_by','unqualified_title') and (re.search(
                    r'\b(?:me|my|some|a|the|song|songs|track|music|album|playlist|band|artist|tune|radio|anything)\b',v)
                    or phrase(GENRE).fullmatch(v) or phrase(SERVICE).fullmatch(v)):
                continue
            if re.search(r'\bor\b',v):
                review.add(rule.split('_')[0] if rule.split('_')[0] in ('album','artist','playlist') else 'title')
            else:
                emit(rule,a,b)
    if task in ('PlayMusic','AddToPlaylist','SearchCreativeWork'):
        named(r"(?:by|from (?:the )?artist)(?: (?:the )?(?:artist|author|band))?",
              'creator_by' if task=='SearchCreativeWork' else 'artist_by')
    if task in ('PlayMusic','AddToPlaylist'):
        named(r"(?:the )?playlist (?:named|called|titled)",'playlist_named')
        named(r"(?:the )?album (?:named|called|titled)",'album_named')
        named(r"(?:song|track|tune) (?:named|called|titled)",'named_title')
        named(r"(?:play|add|put) (?:the |a )?(?:song|track|tune)(?: (?:named|called|titled))?",'named_title')
        named(r"(?:play|add)",'title_by',r'(?=\s+by\b)')
        if task=='PlayMusic':
            named(r"play",'unqualified_title')
        if task=='AddToPlaylist':
            named(r"to(?: my| the)?",'playlist_named',r'(?=\s+playlist\b)')
            named(r"to (?:my |the )?playlist(?: named| called| titled)?",'playlist_named')
    if task=='BookRestaurant':
        named(r"(?:restaurant|place|table) (?:called|named)",'restaurant_named')
    if task=='SearchScreeningEvent':
        named(r"(?:movie|film) (?:named|called|titled)|show ?times? for(?: the (?:movie|film))?",'named_title')
        named(r"(?:cinema|theatre|theater) (?:named|called)",'venue_named')
        for m in re.finditer(r"\bat (?:the )?([A-Za-z][\w'’ -]{0,42}?\s(?:cinemas?|theatres?|theaters?|multiplex|cineplex))\b",text,re.I):
            if m[1].lower().split()[0] not in ('nearest','closest','local','nearby','any','a','this'):
                emit('venue_named',*m.span(1))
    if task in ('SearchCreativeWork','RateBook'):
        named(r"(?:called|named|titled)",'named_title')
    if task=='RateBook':
        for m in re.finditer(rf"\b({NUMBER})(?:\s*(?:out of|/)\s*({NUMBER}))?\s*(?:stars?|points?)\b",text,re.I):
            emit('rating_count',*m.span(1))
            if m[2]:
                emit('scale_count',*m.span(2))
        for m in re.finditer(rf"\b({NUMBER})\s*(?:out of|/)\s*({NUMBER})\b",text,re.I):
            emit('rating_count',*m.span(1))
            emit('scale_count',*m.span(2))


def candidates(task,text,emit,review):
    plain = quoted(task,text,emit,review)
    if task in ('BookRestaurant','GetWeather','SearchScreeningEvent'):
        plain = times(plain,emit,review)
        places(task,plain,emit,review)
    if task=='BookRestaurant':
        counts(plain,emit,review)
    for words,rule in {
        'GetWeather':[(CONDITION,'weather_term')],
        'BookRestaurant':[(CUISINE,'cuisine_name')],
        'PlayMusic':[(SERVICE,'service_name'),(GENRE,'genre_name')],
        'SearchCreativeWork':[(WORK,'work_type_name')]
    }.get(task,[]):
        for m in phrase(words).finditer(plain):
            emit(rule,*m.span())
    names(task,plain,emit,review)
