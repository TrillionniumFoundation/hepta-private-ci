"""Compositional temporal, geographical, weather and reservation cues."""
import re
from .field import CUT, MASK, phrase, trim
from .lexicon import WEATHER, DINING, CODES, STATES, COUNTRIES

NUMBER = (r"(?:\d{1,4}|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
          r"(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?|"
          r"nineteen|eighteen|seventeen|sixteen|fifteen|fourteen|thirteen|twelve|eleven|"
          r"ten|nine|eight|seven|six|five|four|three|two|one|zero)")
ORD = (r"(?:\d{1,2}(?:st|nd|rd|th)?|(?:twenty|thirty)[ -](?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)|"
       r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|"
       r"fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth)")
MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
         r"jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\.?")
DAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
UNITS = r"(?:second|minute|hour|day|week|month|year)s?"
PART = r"(?:midnight|midday|noon|sunrise|sunset|morning|afternoon|evening|night|dawn|dusk|breakfast|brunch|lunch|dinner|supper|meal|elevenses)"
DELTA = rf"(?:{NUMBER}|a|an|half a|a few)(?: and a half)? {UNITS}"
MERIDIAN = r"[ap]\.?m"
HOLIDAY = (r"(?:(?:st\.? patrick's|st\.? valentine's|memorial|labor|independence|christmas|new year's|"
           r"presidents'?|martin luther king jr\.?|ascension|veterans|law|mother's|father's|easter|flag|"
           r"thanksgiving|columbus|april fools'?) (?:day|eve)|christmas|thanksgiving|easter|halloween|"
           r"good friday|state holiday|new year's eve|new year's day)")
WHEN = re.compile(
    rf"(?<!\w)(?:in {DELTA}|{DELTA} (?:from now|later)|the day after tomorrow|today|tomorrow|yesterday|tonight|now|"
    rf"{MONTH}\s+(?:the )?{ORD}(?:,? \d{{4}})?|(?:the )?{ORD}(?: of)? {MONTH}(?:,? \d{{4}})?|"
    rf"\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|\d{{4}}-\d{{2}}-\d{{2}}|"
    rf"\d{{1,2}}:\d{{2}}(?::\d{{2}})?(?:\s*{MERIDIAN})?|{NUMBER}\s*(?:{MERIDIAN}|o['’]?clock)|"
    rf"{HOLIDAY}|(?:next|this|last|coming) (?:{DAY}|{UNITS}|weekend|winter|spring|summer|fall|autumn|{PART})|"
    rf"{DAY}|{PART})(?!\w)",re.I)


def temporal(x):
    for m in WHEN.finditer(x.mask):
        if x.task=='SearchScreeningEvent' and m[0][0].isupper():
            continue
        a,b = m.span()
        if re.fullmatch(r"this "+PART,m[0],re.I):
            a+=5
        x.propose('timeRange',a,b,chars=' \t\r\n')
    x.regex('timeRange',rf"\b(?:at|by|around|until|before|after)\s+({NUMBER})(?!\w)",'position',1)
    x.regex('timeRange',rf"\b(?:on|in|for|starting)\s+({MONTH})(?!\w)",'position',1,chars=' \t\r\n')


def geography(x):
    # Detect proper-noun runs after prepositions, preserving internal connectors.
    # Region suffixes are classified after the whole phrase is found.
    end = (r"(?:[.?!;]|$|\x00|\s+(?:in|at|for|on|by|from|when|if|which|where|that|what|"
           r"and(?=\s*\x00)|to see|to me|will|be|is|please|with|starting|beginning|during|around)\b)")
    cue = (r"(?:\b(?:in|for|at|near|from|around|go to|of|will|outside)\s+|"
           r"\x00\s+(?:(?:of|in|from|at|by|for|the)\s+)?)")
    for m in re.finditer(cue+r"(?:the )?(?:state of )?([^\x00?!;]{1,108}?)(?="+end+r")",x.mask,re.I):
        a,b = trim(x.text,*m.span(1))
        if a>=b or MASK in x.mask[a:b]:
            continue
        raw = x.text[a:b]
        low = raw.casefold()
        starter = x.text[m.start():a].strip().lower()
        if low in ('the','a','an','and','or','here','it','it be','the state','the city','the country','that','now',
                   'weather','temps','be','for','in','my','our','your','some','me','this','on','during','a party',
                   'a table','people','of','to','you','is','itself','any','from','at','please','time','there','our current'):
            continue
        if x.task=='BookRestaurant' and not re.search(r'\b(?:in|of|from)(?: the)?$',starter):
            continue
        if low in ('see','eat','starting','beginning','state of','the state of','eat a'):
            continue
        if re.search(r'\b(?:forecast|weather|do|you|me|tell|know|will|we|book|table|reservation|spot|need|check|'
                     r'want|kind|how|tell|there|be|and nearby|our|your|people|places|current)\b',low):
            continue
        if x.task=='GetWeather' and re.search(r'\b(?:park|falls|forest|mountain|monument|refuge|reserve|'
                                              r'sanctuary|nationalpark|desert|river|glacier|canal|islands?|'
                                              r'fortress|wilderness|canyon|national|memorial|lighthouse)\b',low) and low not in COUNTRIES.split('|'):
            x.propose('geographic_poi',a,b)
            continue
        if not raw[0].isupper() and not re.match(r'^(?:in|for|at|of|near|around|from|to)\b',starter):
            continue
        region(x,a,b)


def region(x,a,b):
    text = x.text[a:b]
    suffixes = []
    for slot,table in [('country',COUNTRIES),('state',STATES)]:
        suffixes.extend((m.start(),slot) for m in phrase(table).finditer(text) if m.end()==len(text))
    for m in re.finditer(r'\b[A-Z]{2}$',text):
        if m[0] in CODES:
            suffixes.append((m.start(),'state'))
    if suffixes:
        start,kind = min(suffixes)
        x.propose(kind,a+start,b,'lexicon')
        b = a+start
    if b>a:
        x.propose('city',a,b,'position')


def weather(x):
    temporal(x)
    x.lex(WEATHER)
    geography(x)
    for a,b in x.remains():
        a,b = trim(x.text,a,b)
        if a>=b:
            continue
        m = re.search(r'\b(?:where is|forecast for|weather in|will) (.+?) (?:located|be|today)$',x.text[a:b],re.I)
        if m and m[1][0].isupper():
            region(x,a+m.start(1),a+m.end(1))


def dinner(x):
    temporal(x)
    x.regex('party_size_description',
            r"(?:\bfor\s+|\bbook\s+|^)((?:me|my \w+|[\w'’-]+(?:,\s+[\w'’-]+)?)(?:,? (?:and|&) (?:my )?[\w'’-]+(?: in law)?|, \w+ and \w+))(?=\s+(?:for|at|in|a |on|near|need|close|that)|[.?!]|\s*$)",group=1)
    x.regex('party_size_description',r"^([\w'’,-]+(?: [\w'’,-]+){0,3} and [\w'’-]+)\s+need\b",group=1)
    description = (r"(?:me and (?:my |our )?[\w'’-]+(?: (?:in law|[\w'’-]+))?|"
                   r"(?:my |our )?[\w'’-]+(?: in law)?(?:, [\w'’-]+)? and (?:I|me))")
    x.regex('party_size_description',rf"\b(?:for |book |^)({description})(?=\s+(?:for|at|in|a |on|near|need|close|that)|[.?!]|\s*$)",group=1)
    x.regex('party_size_description',r"(?<!\w)(?:my [\w'’-]+(?: in law)? and I|me and (?:my )?[\w'’-]+|me and [\w'’-]+)(?!\w)")
    x.regex('party_size_number',rf"\b(?:for|of|book|seat|seats)\s+(?:a )?({NUMBER})\b",group=1)
    x.regex('party_size_number',rf"\b({NUMBER})\s+(?:people|guests|diners|of us|persons?)\b",group=1)
    # Protect names introduced by unambiguous restaurant markers before generic categories.
    for m in re.finditer(r"\b(?:book(?: (?:me )?a (?:reservation|table) (?:for|at))?|at(?: a)?|reservation for)\s+"
                         r"([A-ZÀ-ÖØ-Þ][^\x00?!;]*?)(?=\s+(?:in|for|at|on(?! the )|with|near|by|that|close)\b|\x00|[.!?;]|$)",x.mask):
        a,b = trim(x.text,*m.span(1))
        candidate = x.text[a:b]
        if not candidate or candidate.lower() in ('table','sunday','monday','party','i','we','us'):
            continue
        if len(candidate.split())==1 and m[0].startswith('at') and not re.match(r'\s+in\b',x.text[b:]):
            x.propose('city',a,b,'residual')
        elif re.search(r'\b(?:school|hostel|college|residence|campus)\b',candidate,re.I):
            x.propose('poi',a,b,'case')
        else:
            x.propose('restaurant_name',a,b,'case')
    x.lex(DINING,lower=True)
    # A second generic noun in '... pub restaurant' has no additional type.
    typed = sorted(r for r in x.rows if r[2]=='restaurant_type')
    if len(typed)>1:
        x.rows = [r for r in x.rows if r==typed[0] or r[2]!='restaurant_type']
    x.regex('poi',r"\b(?:at|near|of|by|to|the)\s+((?:[\w'’-]+['’]s|their|our|my)\s+(?:\w+\s+){0,3}(?:college|hostel|school|residence|campus))\b",group=1)
    # Lexical restaurant classes protect the remaining name cues.
    x.regex('served_dish',r"\bserves?\s+([a-z'-]+(?: [a-z'-]+)?)(?=\s*(?:[.?!]|\x00|\bin\b|\bfor\b|$))",group=1,flags=0)
    x.regex('cuisine',r"\b([a-z-]+(?: [a-z-]+)?)\s+(?:cuisine|food)\b",group=1,flags=0)
    geography(x)
    for start,stop,kind,_,_ in tuple(x.rows):
        if kind!='spatial_relation':
            continue
        rest = x.mask[stop:]
        m = re.match(r"\s+(?:(?:to|of|in|from|the)\s+)?([A-ZÀ-ÖØ-Þ][\w'-]*(?:\s+[A-ZÀ-ÖØ-Þ][\w'-]*)*)",rest)
        if not m:
            continue
        a,b = stop+m.start(1),stop+m.end(1)
        if re.match(r'\s+to\s+',rest) or (x.text[start:stop].lower()=='nearby' and
                any(r[2]=='party_size_description' for r in x.rows)):
            x.propose('poi',a,b,'position')
        else:
            region(x,a,b)
    for a,b in x.remains():
        a,b = trim(x.text,a,b)
        if a>=b:
            continue
        text = x.text[a:b]
        # A name after 'at' or the verb 'book' can include lowercase connectors.
        m = re.search(r"(?:\bbook|\bat|\bfor)\s+(?:(?:me|a|an|the)\s+)?([^\x00]+?)"
                      r"(?=(?:\s+(?:in|for|at|on|with|to|from|by|near|of|that)\b)|$)",text,re.I)
        if m:
            n = m[1]
            if n[0].isupper() and n.lower() not in ('i','me','a','the'):
                x.propose('restaurant_name',a+m.start(1),a+m.end(1),'case')
                continue
        if re.search(r"(?:'s|their |my |our )",text,re.I) and not re.search(r'\b(?:book|table|reservation)\b',text,re.I):
            m = re.search(r"(?:\b(?:at|near|to|the|in|of) )?((?:[\w'-]+'s|their|my|our) .+?)(?: (?:for|in|on|at))?$",text,re.I)
            if m:
                x.propose('poi',a+m.start(1),a+m.end(1),'residual')
