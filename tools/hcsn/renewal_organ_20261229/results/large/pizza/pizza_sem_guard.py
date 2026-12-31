"""Independent role witness. No shared parser, parser template, synthetic key or generator import.
The only inputs to learn() are unlabelled, unpaired source strings.
"""
import hashlib,struct
from fractions import Fraction as F
from collections import defaultdict,Counter

LABEL={1:'COUNT',2:'SIZE',4:'TOPPING',5:'STYLE',6:'AMOUNT',7:'DRINK',8:'PACK',9:'VOLUME',10:'OMIT'}
SYMBOL={v:k for k,v in LABEL.items()}
WORDS={
 0:'simply|kindly|just|really|please',
 1:'one|two|three|four|five|six|seven|eight|nine',
 2:'small|large|medium|extra large|personal',
 3:'pizza|pizzas|pie|pies',
 4:'bacon|olives|spinach|ham|pepperoni|cheese|onions|tomatoes|garlic|mushrooms|peppers',
 5:'thin|thin crust|thick crust|deep dish|stuffed crust',
 6:'extra|light|a little|lots of|double',
 7:'coke|soda|water|pepsi|sprite|lemonade|iced tea',
 8:'bottle|bottles|cans|cups|glasses',
 9:'one liter|two liter|20 ounce|12 ounce|twenty ounce',
 10:'no|without|skip|hold|omit|leave off|remove|avoid',
 11:'and|also|plus',
 12:'with|including|topped with',
 13:'of',
 14:'bring|deliver|get|send|give me',
 15:'today|thanks|for'}
ANCHOR={tuple(term.split()):k for k,v in WORDS.items()for term in v.split('|')}
def segments(text):
    words=text.lower().split()
    cursor=0
    while cursor<len(words):
        for width in (3,2,1):
            key=tuple(words[cursor:cursor+width])
            if len(key)==width and key in ANCHOR:
                yield ANCHOR[key],key
                break
        else:
            width=1
            yield 16,(words[cursor],)
        cursor+=width

def static(item):
    t=item['text'];w=item['focus']
    if t.split().count(w)!=1:return None
    return next((k for k,row in segments(t)if w in row and k in LABEL),None)
def histogram(lines):
    # One contribution per lexeme and source line, and per known role and source line.
    known=defaultdict(Counter);new=defaultdict(Counter)
    for text in sorted(set(lines)):
        if type(text)is not str:raise ValueError('text only')
        row=list(segments(text));seen=set()
        for j,(e,words)in enumerate(row):
            k=words[0]if e==16 else e
            if k in seen:continue
            seen.add(k)
            c=(new if e==16 else known)[k]
            for p,d in enumerate((-2,-1,1,2)):
                cell=row[j+d][0]if 0<=j+d<len(row)else 17
                c[18*p+cell]+=1
    return known,new
def total_variation(a,b):
    s=sum(a.values());t=sum(b.values())
    if not s or not t:raise ValueError('no observations')
    return F(sum(abs(a[j]*t-b[j]*s)for j in a.keys()|b.keys()),2*s*t)

def decision(c,ref):
    n=sum(c.values())//4
    if not n or set(ref)!=set(WORDS):return (0,0,0,n,0)
    m=min(sum(v.values())for v in ref.values())//4
    best=sorted((total_variation(c,v),k)for k,v in ref.items())
    (d,y),(q,_)=best[:2]
    # Stability certificate for b arbitrary replaced contributions *within each fixed histogram*.
    rate=F(1,n)+F(1,m)
    radius=min((F(1,3)-d)//rate,(q-d-F(1,12))//(2*rate))
    plain=y if y in LABEL and q>d else 0
    basic=plain if n>=20 and m>=20 and radius>=0 else 0
    robust=basic if radius>=1 else 0
    return (plain,basic,robust,n,int(radius))
def learn(lines):
    known,new=histogram(lines)
    return {word:decision(c,known)for word,c in sorted(new.items())}

def witness(book,item,level='robust'):
    direct=static(item)
    if direct:return direct
    if level=='fixed':return 0
    index={'nearest':0,'basic':1,'robust':2}[level]
    return book.get(item['focus'],(0,0,0,0,0))[index]

# 32 states × 16 proposed roles. 16..31 reserved for unknown or revoked provenance.
# Each row is [allow,role-bit3..0] signed F32, not a model score or an authorization.
def weights():
    buf=[]
    for i in range(512):
        old,ask=divmod(i,16)
        u=old if old==ask and old in LABEL else 0
        buf.extend([1 if u else -1]+[1 if u>>j&1 else -1 for j in (3,2,1,0)])
    return struct.pack('<2560f',*buf)
PORT=weights()
def vote(old,ask):
    if type(old)is not int or type(ask)is not int or not(0<=old<32 and 0<=ask<16):return 0
    v=struct.unpack_from('<5f',PORT,20*(16*old+ask))
    return sum(int(z>0)<<(3-i)for i,z in enumerate(v[1:]))if v[0]==1 else 0
def gate(book,item,proposal,level='robust'):
    if type(proposal)is not list or len(proposal)!=2:return None
    if not all(type(v)is str for v in proposal):return None
    name,word=proposal
    if word!=item['focus'].upper()or item['text'].split().count(item['focus'])!=1:return None
    if not vote(witness(book,item,level),SYMBOL.get(name,0)):return None
    return proposal.copy()
def guard_by_source(books,source,item,proposal):
    # The source must be bound externally by a trusted caller, never read from the command.
    if type(source)is not str or source not in books:return None
    return gate(books[source],item,proposal)
def proof():
    count=0
    for i in range(32):
        for j in range(16):
            assert vote(i,j)==(i if i in LABEL and i==j else 0)
            count+=1
    for p in [(True,1),(2,True),(-1,1),(4,16),(32,1),(3.1,3)]:
        if vote(*p):raise ValueError('range')
    return dict(rows=count,invalid=6,f32le=hashlib.sha256(PORT).hexdigest())
