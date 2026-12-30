"""Exploratory typed slots for the frozen seven-label draft reader.

Open names must occur before an explicit type marker, or as one token after
a location preposition. Unknown trailing clauses have no grammar production.
"""
from numbers import Integral
import re
import controlled_reader as c

NAMES=c.NAMES
lit,either,opt,prefix=c.lit,c.either,c.opt,c.prefix
# Unregistered spans are bounded. This is a lexical filter, not a semantic proof.
STOP=re.compile(r"\b(?:no|not|nothing|neither|don t|do not|never|dont|cannot|can t|cant|won t|wont|"
                "without|instead|wait|cancel|wrong|sorry|actually|yes|maybe|else|another time|ignore|"
                "forget|changed?|mind|hold|retract|pretend|say|joke|kidding|unless|if|after|before|"
                "whenever|once|confirm|pending|approval|approve|example|tutorial|practice|test|"
                "demo|simulate|rehearsal|fictional|explain|hypothetical|assume|theory|illustrative|"
                "later|except|stop|undo|withdraw|revoke|disregard|refuse|decline|just|first|"
                r"and|or|but|then|also|subsequently|plus|either|maybe|perhaps|translate|quote)\b")
EXTRA=re.compile(r'\b(?:add|append|insert|put|include|book|reserve|rate|give|make|play|listen|shuffle|'
                 'start|show me|find|search|lookup|look up|tell me|locate|call|send|order|buy|'
                 r'post|pay|delete|remove|open|close|run|execute|please|can you|will you)\b')
DINING=lit('restaurant|table|restaurants|cafe|diner|pizzeria|steakhouse|bistro|pub|brasserie|'
           'bakery|gastropub|cafeteria|tavern|dinner|breakfast|brunch|lunch')
LITERARY=lit('book|novel|textbook|essay|audiobook|comic book|chronicle|short story')
MUSIC=lit('track|tracks|song|songs|album|albums|music|playlist|tunes|tune|soundtrack|sound track|radio')
ART=either(LITERARY,lit('film|movie|painting|sculpture|photo|television show|video game|game|'
                          'picture|poem|poster|discography|artwork|tv show|drawing|photograph|saga|'
                          'album|song|etching|comic|books|poems|movies|films|video'))
CINEMA=lit('movie times|movie schedules|movie schedule|showings|showtimes|show times|movie theatre|'
           'movie theater|movie house|cinema|cinemas|theatres|theaters|screenings|screening times')
AREA=lit('here|nearby|near me|close by|around me|close to me|in my area|at my current location|'
         'at my current place|at my location|for my current place|in the current position')
WORD=r'[a-z][a-z-]{0,23}'
SLOT=r'[a-z0-9][a-z0-9-]{0,23}(?: [a-z0-9][a-z0-9-]{0,23}){0,7}'
DATE=prefix('on')+lit('jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|january|february|march|'
                      'april|june|july|august|september|october|november|december')+(
                      r' (?:[1-9]|[12][0-9]|3[01])(?:st|nd|rd|th)?(?: (?:19|20)\d{2})?')
TIME=either(c.TIME,DATE)
LOC=either(AREA,lit('in|at|near|for')+' '+prefix('the city of')+WORD,
           lit('in|near|at')+' '+SLOT+' '+TIME,TIME+opt(AREA),c.CONTEXT)
W=either(c.W_CMD,c.W_Q,c.WEATHER,lit('what will the weather be like|what will the weather be|'
       'what is the weather like|how is the weather|what s the weather like|what s the weather'))
PLAY=lit('play|shuffle')+' '+prefix(SLOT)+MUSIC+opt(either(
    prefix(lit('by|from'))+SLOT+' '+c.SOURCE,c.SOURCE,lit('from|in')+r' (?:19|20)\d{2}'))
VENUE=lit('book|reserve|make')+' '+prefix(SLOT)+DINING+opt(either(
    c.PARTY,c.PARTY+' '+TIME,LOC,SLOT+' '+c.PARTY,SLOT+' '+TIME))
PLAYLIST=lit('add|append|put|insert|include')+' '+SLOT+' '+lit('to|into|on|in')+' '+prefix(SLOT)+'playlist'
WORK=c.GET+' '+prefix(SLOT)+ART+opt('for me')
SHOW=either(prefix(lit('please|i d like to|i would like to'))+c.GET,
            lit('what are|what is|when is|where is|which|what|when|where|can i get|can you tell me'))
MOVIE=SHOW+' '+prefix(SLOT)+either(CINEMA,'schedule for '+prefix(SLOT)+lit('movies|films'),lit('movies are playing|films are playing|film is playing|'
                                          'movie is playing|movies are showing'))+opt(AREA)
ITEM=prefix(lit('the|this|that|my|a'))+prefix('current')+LITERARY
VALUE=c.SCORE
MARK=lit('stars|star|points|point')
SCALE='out of '+lit('five|5|six|6')
GRADE=prefix(lit('a|with|a rating of'))+VALUE+opt(either(MARK+opt(SCALE),SCALE+opt(MARK)))
VOTE=either(lit('give|rate')+' '+ITEM+' '+GRADE,'give '+GRADE+' to '+ITEM,
            ITEM+' gets '+GRADE)
RULES=[(label,re.compile(rule)) for label,rule in
       [(0,PLAYLIST),(1,VENUE),(2,W+' '+LOC),(3,PLAY),(4,VOTE),(5,WORK),(6,MOVIE)]]
DOMAINS=[re.compile(r'\b(?:'+expr+r')\b') for expr in
         (DINING,lit('weather|forecast|temperature|rain|rainy|sunny|snow'),MUSIC,ART,CINEMA)]


def parse(text):
    if type(text) is not str or not 1<=len(text)<=200 or not text.isprintable():
        return None
    s=' '.join(text.replace('’',"'").lower().split())
    if not s.isascii() or len(s.split())>32:
        return None
    question=s.endswith('?')
    if s.endswith(('.','?','!')):
        s=s[:-1].rstrip()
    t=re.sub(r'^please,? | please$','',s)
    food,sky,music,work,cinema=(bool(rx.search(t)) for rx in DOMAINS)
    original=c.parse(text)
    if original is not None:
        # Require a genre or explicit musical object, a venue or a work type for ambiguous names.
        if original==1 and not food or original==3 and not (music or re.search(r'\b'+c.GENRE+r'\b',t)):
            return None
        if original==5 and not work:
            return None
        return original
    if STOP.search(t) or not re.fullmatch(r"[a-z0-9' .:-]+",t):
        return None
    labels=set()
    for label,rule in RULES:
        if (question and label not in (2,6)) or not rule.fullmatch(t):
            continue
        if label!=4 and EXTRA.search(t.partition(' ')[2]):
            continue
        if label==0 and len(re.findall(r'\b(?:to|in|into|on)\b',t))!=1:
            continue
        if label==1 and len(re.findall(r'\bfor (?:a party of |a group of )?'+c.NUMBER+r'\b',t))>1:
            continue
        if label==2 and len(re.findall(r'\b(?:in|near|for|at)\b',t))>1:
            continue
        if label==5 and re.search(r'\b(?:schedules?|tickets?|playing|showing|times)\b',t):
            continue
        if label in (0,3,5) and (food or sky or cinema):
            continue
        if label==1 and (sky or music or cinema):
            continue
        if label==2 and (food or music or work or cinema):
            continue
        if label==6 and (food or sky or music):
            continue
        labels.add(label)
    return next(iter(labels)) if len(labels)==1 else None


def support(text: str, proposal: int) -> bool:
    if isinstance(proposal,bool) or not isinstance(proposal,Integral) or not 0<=proposal<7:
        return False
    return parse(text)==int(proposal)
