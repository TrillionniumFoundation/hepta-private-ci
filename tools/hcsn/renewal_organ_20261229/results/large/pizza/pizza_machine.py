"""Bounded ordered semantic parser; source spelling is available only to the lexical and copy ports."""
from pathlib import Path
import hashlib,json
import numpy as np

PAD,NUM,SIZE,NOUN,TOP,STYLE,QUANT,DRINK,CAN,VOLUME,NEG,AND,OR,HALF,EMPTY,EOS=range(16)
STOP,HOLD,WRITE,OPEN,FINISH=range(5)
TAGS=('','NUMBER','SIZE','', 'TOPPING','STYLE','QUANTITY','DRINKTYPE','CONTAINERTYPE','VOLUME')
HEAD=('','PIZZAORDER','DRINKORDER')
WRAP=('','NOT','COMPLEX_TOPPING')
CLASS={NUM:'number',SIZE:'size',TOP:'topping',STYLE:'style',QUANT:'quant_qualifier',
       DRINK:'drinks',CAN:'container',VOLUME:'drink_volume'}
WIDTHS=(5,3,4,2,2)
ROOT=Path(__file__).resolve().parent
MAXLEN=160


def bits(n,w):return tuple(1 if n>>j&1 else -1 for j in range(w-1,-1,-1))


def pack(state,op,leaf=0,root=0,wrapper=0):
    return sum((bits(n,w)for n,w in zip((state,op,leaf,root,wrapper),WIDTHS)),())


def unpack(row):
    a=np.asarray(row)
    if a.shape!=(16,)or a.dtype.kind not in 'iuf'or not np.isfinite(a).all()or np.any(a==0):return (31,0,0,0,0)
    i=int.from_bytes(np.packbits(a>0,bitorder='big').tobytes(),'big')
    return (i>>11,i>>8&7,i>>4&15,i>>2&3,i&3)


def weights(*,arm='main'):
    if arm not in ('main','reset','single','flat'):raise ValueError('arm')
    a=np.tile(np.array(pack(31,STOP),dtype='<f4'),(512,1))
    # State 0 is idle. 1..10 denote the pending subject/leaf, plus one conjunction bit.
    for s in range(32):
        state=s%16
        if state>10:continue
        sep=s>=16
        for e in range(16):
            if e==EOS:
                row=pack(30,FINISH)
            elif e==EMPTY:
                continue
            elif e in (PAD,AND,OR,HALF):
                ns=state+(16 if state and (sep or e in (AND,OR))else 0)
                row=pack(ns,HOLD)
            else:
                beverage=state in (DRINK,CAN,VOLUME)
                prefix=state in (0,NUM,SIZE)
                split=state==0
                if e==NUM:
                    split=True
                elif e==SIZE:
                    split=split or (not prefix and sep) or (beverage and state==DRINK)
                elif e==NOUN:
                    split=split or state==NOUN or beverage or (sep and state==TOP)
                elif e in (DRINK,CAN,VOLUME):
                    split=split or (not prefix and not beverage) or (beverage and (sep or e==state))
                elif e in (TOP,STYLE,QUANT,NEG):
                    split=split or beverage
                if arm=='single'and state:split=False
                side=2 if e in (DRINK,CAN,VOLUME)else 1 if split else 0
                leaf=e if e in CLASS else 0
                wrap={NEG:1,QUANT:2,TOP:3,STYLE:3}.get(e,0)
                if arm=='flat':wrap=0
                row=pack(e,OPEN if split else WRITE,leaf,side,wrap)
            a[s*16+e]=row
    if arm=='reset':a[:]=np.tile(a[:16],(32,1))
    return a


def lexicon(*,catalog=False):
    # Sparse direct ±1 rows, no examples, counts, target ids or whole-order lookup.
    u={}
    def assign(k,line):
        for phrase in line.split('|'):
            u[tuple(phrase.lower().split())]=np.asarray(bits(k,4),dtype='<f4')
    assign(NUM,'a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|1|2|3|4|5|6|7|8|9|10')
    assign(SIZE,'small|medium|large|regular|extra large|extra small|xl|personal|family size|jumbo')
    assign(TOP,'cheese|mozzarella|pepperoni|sausage|italian sausage|bacon|ham|beef|chicken|pineapple|mushroom|mushrooms|tomato|tomatoes|spinach|garlic|onion|onions|red onions|olive|olives|black olives|green olives|green pepper|green peppers|pepper|peppers|bell peppers|jalapenos|anchovies|artichokes|broccoli|basil|pesto|salami|meatballs|parmesan|feta|feta cheese|bbq chicken')
    assign(STYLE,'thin crust|thick crust|deep dish|stuffed crust|pan|thin|thick|gluten free|new york style|hand tossed|crispy crust|chicago style')
    assign(QUANT,'extra|light|a little|a lot of|lots of|double|heavy')
    assign(DRINK,'coke|coca cola|cola|pepsi|diet coke|diet pepsi|sprite|water|soda|root beer|lemonade|orange juice|iced tea|dr pepper|mountain dew|fanta|ginger ale|orange soda')
    assign(CAN,'bottle|bottles|can|cans|cup|cups|glass|glasses')
    assign(VOLUME,'two liter|two liters|2 liter|2 liters|one liter|1 liter|twenty ounce|20 ounce|12 ounce|twelve ounce')
    if catalog:
        from pizza_fetch import get
        for k,name in CLASS.items():
            for line in get('utils/catalogs/'+name+'.txt').decode('utf8').splitlines():
                if line.strip():assign(k,line.strip().split('\t')[0])
    assign(NOUN,'pizza|pizzas|pie|pies')
    assign(NEG,'without|no|hold the|hold|not|minus|exclude|skip')
    assign(AND,'and|plus|also|along with|as well as')
    assign(OR,'or')
    assign(HALF,'half|halves')
    assign(PAD,'can i|can we|can you|can someone|can u')
    return u


def lex_digest(lex):
    return hashlib.sha256(b''.join((' '.join(k)+'\n').encode()+v.tobytes()for k,v in sorted(lex.items()))).hexdigest()


def lex(text,weights):
    tokens=text.split()
    if not 1<=len(tokens)<=MAXLEN:return None
    normalized=[v.lower().strip('.,?!;:')for v in tokens]
    events=[]
    i=0
    limit=max(map(len,weights))
    while i<len(tokens):
        for j in range(min(len(tokens),i+limit),i,-1):
            route=weights.get(tuple(normalized[i:j]))
            if route is not None:
                symbol=sum(int(z>0)<<(3-k)for k,z in enumerate(route))
                break
        else:
            symbol=0
            j=i+1
        events.append((symbol,tuple(tokens[i:j])))
        i=j
    events.append((EOS,()))
    return events


def dispatch(stream):
    """Tokens are opaque payloads. No test against spelling, frequency or event id."""
    out=['(ORDER']
    stack=[]
    pending=[]
    start=None
    done=False
    def close():
        nonlocal start
        if start is not None:
            out.extend([')']*(1+len(stack)))
            start=None
            stack.clear()
    for (s,op,leaf,subject,wrap),copy in stream:
        if done or op not in (HOLD,WRITE,OPEN,FINISH)or leaf>=len(TAGS)or subject>=len(HEAD):return None
        if op==HOLD:
            pending.extend(copy)
            continue
        if op in (OPEN,FINISH):close()
        out.extend(pending)
        pending.clear()
        if op==FINISH:
            if copy:return None
            out.append(')')
            done=True
            continue
        if op==OPEN:
            if not subject:return None
            start=len(out)
            out.append('('+HEAD[subject])
        elif start is None:return None
        if subject:out[start]='('+HEAD[subject]
        if wrap in (1,2):
            if len(stack)>=3:return None
            stack.append(WRAP[wrap])
            out.append('('+WRAP[wrap])
        if leaf:
            if not TAGS[leaf]:return None
            out.append('('+TAGS[leaf])
        out.extend(copy)
        if leaf:out.append(')')
        if wrap==3:
            out.extend([')']*len(stack))
            stack.clear()
    return ' '.join(out)if done else None


def control(events,port,trace=None):
    state=0
    rows=[]
    for i,(ev,copy) in enumerate(events):
        if i>MAXLEN or type(ev)is not int or not 0<=ev<16:return None
        addr=state*16+ev
        if trace is not None:trace.append(addr)
        packet=port(addr)
        state=packet[0]
        rows.append((packet,copy))
    return dispatch(rows)


def parse(text,table,lexical):
    seq=lex(text,lexical)
    if seq is None:return None
    return control(seq,lambda i:unpack(table(i)if callable(table)else table[i]))


def batch(texts,table,lexical):
    rows=tuple(map(unpack,table))
    if len(rows)!=512:raise ValueError('shape')
    return [control(seq,rows.__getitem__) if (seq:=lex(t,lexical))else None for t in texts]
