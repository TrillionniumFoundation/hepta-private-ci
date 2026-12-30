"""Knowledge ledger. A row is a phrase-addressed synapse to a task, not a label example."""
from pathlib import Path
import re,json,unicodedata
import numpy as np
HERE=Path(__file__).resolve().parent
TASKS=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic','RateBook',
       'SearchCreativeWork','SearchScreeningEvent')
# Multiplicity of a word at the same time step does not increase the drive.
KNOWLEDGE=(
 {
  16:'add to|put onto|save to|append to|put into|add this|add that|add a|add the|to playlist|to my playlist',
  13:'add|append|include|place on|save in|insert|put in',
  7:'playlist|play list|playlists|put|additions|save|include in',
  3:'onto|collection|list|my mix'
 },
 {
  16:'restaurant|restaurants|reservation|reservations|reserve|reserve me|table for|book me|book us|book a table|book a spot|dining|dinner|brunch|breakfast|lunch|eatery|diner',
  12:'table|cafe|pizzeria|bistro|pub|steakhouse|eat|eating|bakery|bar|tavern|meal|cafeteria|cuisine|food|party of',
  8:'served|serves|seats|sit down|seating|people|spot for|book for|book at|reservation for|serving|place to eat|get a table',
  4:'pizza|italian|mexican|vegetarian|chinese|gastropub|sushi|fast food|nightclub|coffee shop|book|two people|patio|outdoor|indoors'
 },
 {
  16:'weather|forecast|temperature|conditions|temperatures|climate|rain|raining|rainy|rainfall|snow|snowy|snowing|sunny|storm|stormy|windy|wind|sunshine|blizzard|thunderstorm|snowfall|sleet|snowstorm|weather report|humidity|precipitation',
  12:'hail|freezing|hot|cold|warm|warmer|cool|highs|lows|humid|frost|overcast|mist|cloudy|clouds|cloud|fog|foggy|drizzle|wet|dry|thunder|lightning|sun|hurricane|tornado|monsoon|hailing|umbrella|degrees|showers|winds|chilly|icy|freeze|sunrise|sunset|snowstorms',
  6:'outside|clear|nice out|high temperature|heat|colder|mild|jacket|visibility|shower|low|high|expect|will it be|going to be|is it|will it|how is it',
  2:'tomorrow|today|weekend|tonight|sunday|monday|tuesday|wednesday|thursday|friday|saturday'
 },
 {
  16:'play|listen to|let me hear|put on|stream|start playing|shuffle|turn on|listening to',
  12:'listen|hear|spotify|pandora|itunes|iheartradio|google play|soundcloud|deezer|groove shark|radio|last fm|tidal',
  5:'song|songs|album|albums|track|tracks|music|band|artist|artists|tune|tunes|soundtrack|genre|record|singer|musician|symphony|rock|jazz|rap|hip hop|playlist|beats|top hits|hits|sing|dj|ep|ballad',
  2:'latest|by|from the|most recent|on repeat'
 },
 {
  16:'rate|rating|rated|ratings|give it|give this|give the book|give my|out of|give a rating|star rating|review this|zero stars|one star|two stars|three stars|four stars|five stars|six stars|seven stars|eight stars|nine stars|ten stars',
  12:'stars|points|give|mark|score|star|rank|review|ranked|mark this',
  6:'novel|textbook|book|essay|chronicle|paperback|audiobook|hardcover|series|story',
  3:'award|evaluate|assign|favorite|favourite|my current|current'
 },
 {
  15:'creative work|artwork|painting|photograph|photography|picture|sculpture|drawing|works of art|video game|tv series|television show|television series|comic book|soundtrack of|called|entitled|titled',
  10:'find|search|look up|look for|looking for|searching for|show me|locate|pull up|bring up|tell me about|information on|find me|i need|i want|see the|want to see|where can i|can i get',
  8:'song|album|music video|video|film|movie|game|book|novel|show|series|work|art|podcast|poster|picture of|tv|television|artist|short story|comic|trailer|photo|author|pictures',
  3:'get|see|discover|view|where is|what is|watch|named|list'
 },
 {
  16:'showtimes|showtime|show times|show time|screening|screenings|cinema|cinemas|theater|theaters|theatre|theatres|multiplex|movie house|movie houses|cinéplex|cinemax|cineplex|movie times|film times|movie schedule|movies playing|movie listings|showing|showings|tickets|amc|imax|cinemark|regal|movie place',
  13:'playing|on screen|screening times|nearest movie|what time|film festival|movies nearby|films nearby|when is|where is playing|when can|when does|movies out|movies near|films near|movie schedules|local movie',
  9:'movies|films|times for|playing in|playing at|near me|close by|starts|times|schedule|what movies|what films|on now',
  4:'film|movie|near|around|nearby|closest|nearest|close|watch|screen|in town|this evening|tonight'
 })


def tokenize(s):
    return re.findall(r"[a-z]+|[0-9]+",unicodedata.normalize('NFKD',s.casefold()).encode('ascii','ignore').decode())


def compile_weights():
    syn={}
    for j,table in enumerate(KNOWLEDGE):
        for weight,group in table.items():
            for phrase in group.split('|'):
                key=' '.join(tokenize(phrase))
                if not 1<=len(key.split())<=4 or not 0<weight<=16:
                    raise ValueError(phrase)
                row=syn.setdefault(key,[0]*len(TASKS))
                row[j]=max(row[j],weight)
    return dict(tasks=TASKS,lexicon=syn,scale=0.05,dt=1.,
                readout=[.62,.19,.19],peak=.72,total=.28,early=.08)


def compiled():
    return json.dumps(compile_weights(),sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n'


def load():
    text=(HERE/'WEIGHTS.json').read_text()
    if text!=compiled():
        raise ValueError('unexpected task weights')
    return json.loads(text)


def drive(text,model):
    if type(text) is not str or len(text)>16384:
        raise ValueError('expected one text command')
    words=tokenize(text)
    if not 1<=len(words)<=512:
        raise ValueError('unsupported length')
    x=np.zeros((len(words),len(TASKS)))
    lexicon=model['lexicon']
    for i in range(1,len(words)+1):
        for j in range(max(i-4,0),i):
            name=' '.join(words[j:i])
            if name in lexicon:
                x[i-1]=np.maximum(x[i-1],lexicon[name])
    return x

if __name__=='__main__':
    print(compiled(),end='')
