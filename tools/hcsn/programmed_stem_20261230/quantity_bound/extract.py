"""Three nested, question-only inventories. Deliberately no attachment or dimensional inference."""
from fractions import Fraction as F
from collections import Counter
from pathlib import Path
import hashlib,json,re
D=Path(__file__).resolve().parent
N=1319
X_SHA='a2e62799a90b7fc7d0f5a1113e21add925ea45208be8d4e67383f0e37e883a9f'
SOURCE_SHA='3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14'
MODES=('X','W','U')
NUM=re.compile(r'[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?|\.[0-9]+')
ONES='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS='twenty thirty forty fifty sixty seventy eighty ninety'.split()
UNIT={word:i for i,word in enumerate(ONES)}
DECADE={word:10*(2+i) for i,word in enumerate(TENS)}
SCALE={'thousand':1000,'million':1000000,'billion':1000000000}
PART={'half':2,'halves':2,'quarter':4,'quarters':4}
for i,name in enumerate('third fourth fifth sixth seventh eighth ninth tenth'.split(),3):
    PART[name]=PART[name+'s']=i
TIMES={'once':1,'twice':2,'double':2,'doubled':2,'thrice':3,'triple':3,'tripled':3,'quadruple':4}
CONVERSIONS=(
    (1,'unit',r'per|every|each|apiece|daily|hourly|weekly|monthly|annually|yearly'),
    (2,'pair',r'pairs?|couples?'),
    (12,'dozen',r'dozens?'),
    (100,'percent',r'percent(?:age)?|per cent'),
    (100,'money',r'cents?|penn(?:y|ies)|dollars?|usd'),
    (5,'coin5',r'nickels?'), (10,'coin10',r'dimes?'), (25,'coin25',r'quarters?'),
    (60,'minutes',r'seconds?|minutes?|hours?|mins?|hrs?'),
    (24,'day',r'days?|hours?|hrs?'),
    (7,'week',r'weeks?|weekly'),
    (12,'year',r'months?|years?|monthly|yearly|annually'),
    (52,'weeks_year',r'years?|yearly|annually'),
    (365,'days_year',r'years?|yearly|annually'),
    (12,'feet',r'feet|foot|inches|inch'),
    (3,'yard',r'yards?'),
    (5280,'mile',r'miles?'),
    (16,'pound',r'pounds?|lbs?|ounces?|oz'),
    (100,'metric_cm',r'centimet(?:er|re)s?|cm'),
    (1000,'metric_k',r'kilomet(?:er|re)s?|km|kilograms?|kg|millilit(?:er|re)s?|ml|millimet(?:er|re)s?|mm'),
    (4,'gallon',r'gallons?|quarts?'), (2,'pint',r'pints?|quarts?'),
    (8,'cup',r'cups?'), (15,'tablespoon',r'tablespoons?'),
)
RULES=tuple((F(v),key,re.compile(r'\b(?:'+pat+r')\b')) for v,key,pat in CONVERSIONS)

def segment(words):
    """Cardinals and fraction words in a single whitespace/hyphen-separated English phrase."""
    i=0
    while i<len(words):
        start=i
        whole=chunk=0
        last=''
        while i<len(words):
            w=words[i]
            if w in UNIT and (last in ('','scale','hundred') or last=='tens' and 0<UNIT[w]<10):
                chunk+=UNIT[w];last='atom'
            elif w in DECADE and last in ('','scale','hundred'):
                chunk+=DECADE[w];last='tens'
            elif w=='hundred' and last in ('','scale','atom'):
                chunk=max(1,chunk)*100;last='hundred'
            elif w in SCALE and last!='scale':
                whole+=max(1,chunk)*SCALE[w];chunk=0;last='scale'
            elif w=='and' and last in ('scale','hundred') and i+1<len(words) and words[i+1] in UNIT.keys()|DECADE.keys():
                pass
            else:break
            i+=1
        if i<len(words) and words[i] in PART:
            yield F(whole+chunk if i>start else 1,PART[words[i]])
            i+=1
        elif i>start:
            yield F(whole+chunk)
        else:
            if words[i] in TIMES:yield F(TIMES[words[i]])
            i+=1

def English(s):
    for piece in re.finditer(r'[a-z]+(?:[\s-]+[a-z]+)*',s):
        yield from segment(re.findall('[a-z]+',piece[0]))

def extract(s):
    s=s.lower()
    digits=tuple(F(m[0].replace(',','')) for m in NUM.finditer(s))
    words=digits+tuple(English(s))
    hints={key:v for v,key,rx in RULES if rx.search(s)}
    if '%' in s:hints['percent']=F(100)
    if '$' in s:hints['money']=F(100)
    all_=words+tuple(sorted(set(hints.values())))
    return dict(X=digits,W=words,U=all_),sorted(hints)

def sha(x):
    return hashlib.sha256(x).hexdigest()

def inputs(path):
    raw=path.read_bytes()
    assert sha(raw)==X_SHA
    texts=json.loads(raw)
    assert len(texts)==N and all(type(q) is str and q for q in texts)
    inventory=[extract(s) for s in texts]
    sizes={}
    for mode in MODES:
        counts=[len(bag[mode]) for bag,_ in inventory]
        sizes[mode]=dict(terms=sum(counts),empty=counts.count(0),distribution=dict(sorted(Counter(counts).items())),
            distinct_terms=sum(len(set(bag[mode])) for bag,_ in inventory),maximum=max(counts))
    words=Counter(k for _,keys in inventory for k in keys)
    serial=[{m:[str(x) for x in bag[m]] for m in MODES} for bag,_ in inventory]
    profile=dict(source=X_SHA,rows=N,inventory=sha(json.dumps(serial,sort_keys=True).encode()),
                 lengths=sizes,triggers=dict(sorted(words.items())))
    return texts,[bag for bag,_ in inventory],profile
