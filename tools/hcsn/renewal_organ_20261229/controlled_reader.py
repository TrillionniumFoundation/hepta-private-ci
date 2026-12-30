"""Seven English draft categories. A closed grammar, not a live action permission.

All lexical choices are fixed below. No generic text slot or trailing exception.
A small reference vocabulary deliberately includes supplied development examples.
"""
from numbers import Integral
import re

NAMES=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic','RateBook',
       'SearchCreativeWork','SearchScreeningEvent')


def lit(text):
    """Alternation of literal words or phrases. No caller text becomes a regex."""
    parts=text.split('|')
    if any(not part or part.strip()!=part for part in parts):
        raise ValueError('empty or untrimmed terminal')
    return '(?:'+'|'.join(map(re.escape,parts))+')'


def either(*parts):
    return '(?:'+'|'.join(parts)+')'


def opt(part):
    return '(?: '+part+')?'


def with_tail(prefix,*parts):
    return prefix+''.join(map(opt,parts))


def prefix(part):
    return '(?:'+part+' )?'


# Only named references, locally supplied examples and literal calendar/location slots.
DAYS=lit('today|tonight|tomorrow|tomorrow morning|tomorrow night|this afternoon|this evening|'
         'this weekend|next weekend|next week|monday|tuesday|wednesday|thursday|friday|saturday|sunday')
HOURS=either(lit('noon|midnight|lunchtime|dinner time|sunrise|sunset'),
             r'(?:[1-9]|1[0-2])(?::(?:00|15|30|45))? ?(?:am|pm)',
             lit('one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve')+' '+lit('am|pm'))
DAY=either(DAYS,'on '+lit('monday|tuesday|wednesday|thursday|friday|saturday|sunday'))
TIME=either('at '+HOURS+opt(DAY),DAY+opt('at '+HOURS),lit('now|right now'))
PLACE=lit('bath|london|leeds|oxford|cambridge|paris|berlin|rome|madrid|lisbon|amsterdam|dublin|'
          'edinburgh|munich|vienna|stockholm|beijing|seoul|tokyo|hong kong|singapore|sydney|melbourne|'
          'cairo|mumbai|delhi|toronto|montreal|vancouver|mexico city|san francisco|seattle|boston|'
          'chicago|austin|portland|denver|seattle wa|miami|baltimore|washington|washington dc|'
          'new york|new york city|las vegas|san diego|san jose|atlanta|los angeles|dallas|houston|'
          'california|texas|alaska|alabama|florida|georgia|hawaii|arizona|oregon|france|canada|'
          'the united states|the uk|italy|spain|japan|germany|australia|china|england|india')
WHERE=either(lit('in|near|around')+' '+PLACE,lit('near me|here|nearby|in my area|at my location|outside'))
CONTEXT=either(WHERE+opt(TIME),TIME+opt(WHERE))
NUMBER=lit('one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|1|2|3|4|5|6|7|8|9|10|11|12')
DET=lit('a|an|the|this|that|my')
REQUEST=lit("please|i want you to|i would like you to|i'd like you to")
GET=lit('find|find me|show|show me|search|search for|look up|look for|locate|get me|list')
TITLES=lit('blue lantern|the blue lantern|the great gatsby|alice in wonderland|the hobbit|little women|'
           'pride and prejudice|war and peace|starry night|the starry night|mona lisa|the mona lisa|'
           'a tale of two cities|the odyssey|the lord of the rings|hamlet|1984|dune|casablanca|'
           'inception|titanic|star wars|the matrix|the godfather|the lion king|frozen|jaws|avatar')
ARTIST=lit('mozart|bach|beethoven|ella fitzgerald|the beatles|miles davis|adele|madonna|prince|'
           'queen|david bowie|bob dylan|beyonce|taylor swift|ed sheeran|drake|rihanna|elvis presley')
AUTHOR=either(ARTIST,lit('rembrandt|monet|picasso|van gogh|vincent van gogh|da vinci|jane austen|'
                         'dickens|charles dickens|shakespeare|william shakespeare|stephen king'))
GENRE=lit('jazz|blues|rhythm and blues|r and b|hip hop|hip-hop|soul|rock|classic rock|hard rock|'
          'country|pop|dance|rap|reggae|folk|edm|metal|heavy metal|indie|punk|classical|electronic|'
          'alternative|techno|opera|disco|funk|gospel|latin|instrumental|acoustic|ambient')
TRACK=lit('song|track|album|tune|songs|tracks|albums|music|artist|band|record|soundtrack')
SONG=either(prefix(DET)+prefix(GENRE)+TRACK+opt(either('by '+ARTIST,
              lit('named|called')+' '+TITLES)),ARTIST,TITLES)
MIX=prefix(lit('my|the|this|a'))+prefix(either(GENRE,lit(
    'favourites|favorites|running|workout|evening|party|sleep|morning|weekend|summer|road trip|chill|dance')))+lit('playlist|play list|mix')
ADD=lit('add|append|put|insert|include')+' '+SONG+' '+lit('to|into|in|on')+' '+MIX

VENUE=prefix(lit('italian|chinese|thai|japanese|french|mexican|indian|american|vegetarian|vegan|sushi'))+lit(
    'restaurant|bistro|cafe|steakhouse|pizzeria|diner|pub|brasserie')
SEATING=either(lit('a table|a seat|a spot|a reservation|reservations|a dinner reservation|dinner reservations'),
               prefix(lit('a|an|the'))+VENUE)
PARTY='for '+prefix(lit('a party of|a group of'))+NUMBER+opt(lit('people|persons|guests'))
AT='at '+prefix(lit('a|an|the'))+VENUE
DINING=either(lit('reserve|book')+' '+prefix('me')+SEATING,
              'make '+prefix('me')+lit('a reservation|reservations|a dinner reservation|dinner reservations|'
                                       'lunch reservations|a lunch reservation'))
# Do not accept two party sizes. Render once with either the early or late position.
BOOK=DINING+opt(either(PARTY+opt(AT)+opt(CONTEXT),AT+opt(PARTY)+opt(CONTEXT),CONTEXT+opt(PARTY)))

WEATHER=prefix('the')+lit('weather|weather forecast|forecast|temperature|humidity|chance of rain|'
                          'current weather|current temperature|weather report|chance of snow')
OUTLOOK=lit('rain|snow|hail|be raining|be snowing|be sunny|be windy|be cloudy|be cold|be hot|be warm|'
            'be dry|be humid|be foggy|be stormy|be clear|be freezing|be wet')
W_CMD=with_tail(lit('tell me|show me|check|get|give me|find|look up')+' '+WEATHER,CONTEXT)
W_Q=with_tail(either(lit("what is|what's|how is|how's")+' '+WEATHER+opt('like'),
                       'what will '+WEATHER+' be'+opt('like'),
                       'what will the sky look like',lit('will it|is it going to')+' '+OUTLOOK,
                       'is it '+lit('raining|snowing|cloudy|sunny|windy|cold|hot|humid|warm|foggy'),
                       'how '+lit('hot|cold|warm')+' is it'),CONTEXT)
SOURCE=lit('on|using|from')+' '+lit('spotify|pandora|itunes|apple music|youtube music|my music library')
AUDIO=either(prefix(lit('some|my|the|this|that|a|an'))+either(
    GENRE+opt('music'),prefix(GENRE)+TRACK+opt('by '+ARTIST)),
    MIX,ARTIST,'something by '+ARTIST,lit('the song|the track|the album')+' '+TITLES)
PLAY=with_tail(lit('play|shuffle|put on|start playing')+' '+AUDIO,SOURCE)
BOOKOBJ=prefix(lit('the|my|this|that|a|an'))+lit('book|novel|textbook|audiobook|comic book')+opt(TITLES)
SCORE=either(lit('zero|one|two|three|four|five|0|1|2|3|4|5|0.5|1.5|2.5|3.5|4.5'),
             lit('one|two|three|four')+' and a half')
RATING=SCORE+' '+either(lit('star|stars')+opt('out of '+lit('five|5')),
                         'out of '+lit('five|5')+opt('stars'))
RATE=lit('give|rate')+' '+BOOKOBJ+' '+prefix(lit('a|with|a rating of'))+RATING
KIND=either(lit('book|novel|poem|painting|drawing|sculpture|artwork|etching|photograph|movie|film|video|'
                'comic|tv series|television show|poster|picture|books|novels|poems|paintings|movies|films'),TRACK)
WORK=prefix(DET)+KIND+opt(either('by '+AUTHOR,prefix(lit('called|named|titled'))+TITLES))
CREATIVE=GET+' '+either(WORK,TITLES)
C_Q=either(lit("what is|what's")+' the title of '+prefix('the')+KIND,
           'who '+lit('wrote|painted|directed')+' '+TITLES)
CINEMA=lit('movie times|film times|showtimes|show times|screenings|screening times|'
           'cinema showtimes|movie showtimes|movie screenings|movies playing|films showing')
EVENT=with_tail(GET+' '+prefix('the')+CINEMA+opt('for '+TITLES),CONTEXT)
E_Q=with_tail(either(lit('which|what')+' '+lit('movies|films')+' are '+lit('showing|playing'),
                      lit("what's|what is")+' '+lit('playing|showing')+' at the '+lit('cinema|movie theater'),
                      'when is '+prefix('the')+prefix('next')+lit('showing|screening')+' of '+TITLES,
                      lit('what time|when|where')+' is '+TITLES+' '+lit('playing|showing'),
                      'what are the '+CINEMA+opt('for '+TITLES)),CONTEXT)


def _compile():
    for label,body in enumerate((ADD,BOOK,W_CMD,PLAY,RATE,CREATIVE,EVENT)):
        yield label,False,re.compile(prefix(REQUEST)+body+opt('please'))
    for label,body in ((2,W_Q),(5,C_Q),(6,E_Q)):
        yield label,True,re.compile(body)


RULES=tuple(_compile())


def parse(text):
    """Return a unique classification or None. Only whole, bounded English turns."""
    if type(text) is not str or not 1<=len(text)<=200 or not text.isprintable():
        return None
    s=text.strip().replace('’',"'")
    if not s.isascii():
        return None
    s=' '.join(s.lower().split())
    question=s.endswith('?')
    if s.endswith(('.','?','!')):
        s=s[:-1].rstrip()
    if s.startswith('please, '):
        s='please '+s[8:]
    if not s or len(s.split())>32:
        return None
    hits={label for label,inquiry,pattern in RULES if (inquiry or not question) and pattern.fullmatch(s)}
    return next(iter(hits)) if len(hits)==1 else None


def support(text: str, proposal: int) -> bool:
    if isinstance(proposal,bool) or not isinstance(proposal,Integral) or not 0<=proposal<7:
        return False
    return parse(text)==int(proposal)
