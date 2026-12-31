"""Hand-coded relation features. Candidate numbers and stage addresses only."""
from frames import *
from controller import OPS
STRUCTURAL='plus|minus|subtract|add the|sum of|consecutive|equation|equal to|divided by|pages? per minute|hour[s]? later'
GROUPS=set(GROUP)|set('truck ship pot vase car bus box book sort pile shirt person child student friend girl boy bowl tray floor machine envelope plate jar drawer ticket school grade friend train container day week year month second hour minute night basket bracelet'.split())
POSITION='now|after|finally|remaining|remain|left|rest|still|in the end|ended up'
SPLIT='divided|split|shared|distributed|dividing|evenly|equally|equal|same number|same size'
CONTAINER='hold|holds|can fit|contain|contains|fit in|fits|put into'
UNIT='per|each|every|each of|equal number|each one|same number|a piece|apiece|packs? of|boxes? of|groups? of|rows? of|a day|a week|an hour|a year'
CASH='cost|pay|money|price|dollars|spend|spends|spent|charge|value|sell for|worth|earn|paid'
ACT='give|gave|sell|sold|lose|lost|take|take away|buy|bought|eat|ate|use|spend|gain|get|receive|collect|pick|add|join|leave|fly|come|bring|find|purchase|win|put|plant|pick up|save'
PARTIAL='than|except|another|difference|fewer|greater|times as|as many|less than'
VERBS='gave|sold|spent|ate|lost|used|died|flew away|taken|took away|dropped|sent|removed|broke|gave away|went away|donated|decreased|threw away|handed|took|returned|paid|read|burned|left the|eaten|picked|cut off|passed out|planted|drank'
BUY='received|added|found|joined|picked up|bought|came|earned|collected|gained|purchased|wins|won|got|more|grew|saved|brought|increased'
DELTAS='how many more|how much more|how many less|how many fewer|how much less'
def ask_type(q):
    if has(q,'how many times'):return 7
    if has(q,'how many more|how much more') and has(q,'need|to have|to get|to make|to reach|to finish|will .* need'):return 2
    if has(q,COMP+'|'+DELTAS):return 3
    if has(q,'each|per|every|equally|evenly|cost of one|for one|one of|a piece|apiece'):return 4
    if has(q,START):return 5
    if has(q,TOTAL):return 1
    if has(q,'left|remain|remaining|rest|still|yet|now|need'):return 2
    if has(q,ACT):return 6
    return 0
def extract(raw):
    s=norm(raw)
    b,q=split(s)
    if not q or s.count('?')>1:return no('question')
    if has(s,HARD+'|'+STRUCTURAL) or re.search(r'[%/:]|-\s*\d',s):return no('out_of_scope')
    v=quantities(s)
    n=len(v)
    if not 2<=n<=5:return no('arity')
    nums=tuple(y.value for y in v)
    ix=[m.start() for m in re.finditer(DIG,s)]
    if len(ix)==n:
        if has(s,WORD.replace('one|','')):return no('extra')
        local=re.split(r'[.?!]\s+',s[:ix[0]])[-1][-56:]+s[ix[0]:]
        mid=s[ix[0]:ix[-1]]
        tail=s[ix[-1]:]
    else:
        local=s;mid=b;tail=q
    recent,_=split(local)
    # Distinguish cue words near the quantities from incidental backstory.
    if not recent:recent=local
    k=ask_type(q)
    tags=[set(x.content) for x in v]
    same=bool(set.intersection(*tags))
    first=tags[0];second=tags[1]
    focus=set(words(q)[:5])
    match=[bool(t&focus) for t in tags]
    prices=sum(x.currency for x in v)
    money=has(q,CASH) or 'how much' in q and prices
    loss=has(recent,VERBS);gain=has(recent,BUY)
    compound=has(recent,PARTIAL)
    rate=has(recent,UNIT);share=has(recent,SPLIT)
    ratio=has(recent,'times as|times the')
    known=has(recent,TOTAL+'|initial|included|among|out of')
    initial=has(b,'some|several|a few|certain number|unknown')
    finish=has(recent,POSITION)
    q_amount=bool(re.search(DIG,q))
    def event(r,ask,x,y,thin=False,chain=False):
        return (r,ask+8*int(same)+16*int(initial)+32*int(thin)+64*int(chain),x,y)
    def pair(r,ask=k,thin=False):
        return Plan(nums,(event(r,ask,0,1,thin),),'pair')
    if n>2:
        if compound or q_amount:return no('complex')
        if n==3 and (rate or share) and k==1 and not loss and not known:
            if has(v[2].after,'each|apiece|a piece|every') and (first&second or v[2].currency):
                return Plan(nums,(event(0,1,0,1,chain=True),event(6,k,3,2,chain=True)),'repeat')
        if n==4 and k==1 and prices==2 and v[0].currency!=v[1].currency and v[2].currency!=v[3].currency and rate:
            return Plan(nums,(event(6,1,0,1,chain=True),event(6,1,2,3,chain=True),event(0,1,4,5,chain=True)),'two_rates')
        if rate or share or ratio or has(b,'rest|left|now|times|more|less|each'):return no('complex')
        if k==1 and not known and not loss and (same or prices==n or all(match)):
            stages=[];x=0
            for y in range(1,n):
                stages.append(event(0,k,x,y,chain=True));x=n+len(stages)-1
            return Plan(nums,tuple(stages),'parallel')
        if n==3 and k==2 and (known or loss) and (same or prices==n) and not gain:
            return Plan(nums,(event(0,1,1,2,chain=True),event(1,k,0,3,chain=True)),'distribution')
        return no('multiple')
    if k==3:
        if has(q,'need|to get|to have') and q_amount:return pair(1,2)
        return pair(0,thin=compound or rate or share or ratio or loss or known or finish or
                has(b,'joined|received|picked up|added|gained|bought .* more|increased|ago'))
    if k==7:return pair(7,thin=rate or loss or share)
    if compound or ratio:return no('offset')
    if has(q,DELTAS) and q_amount:return pair(1,2)
    if k==4:
        if has(q,'how many .* did .* each') and has(b,'each'):return no('double_rate')
        return pair(7,thin=has(b,'left|still|remaining|more|than|less|but') or q_amount and not share)
    if rate or share or has(recent,CONTAINER):
        target=set(words(q)[:2])
        kinds=target&GROUPS
        if prices==1 and money and not share and not (initial and known):
            return pair(6,thin=known or k in (2,5) or same)
        if share and not rate:return pair(7,thin=k==1 or has(q,'left|remaining'))
        if (same and not any(match)) or (kinds and not (first|second)&kinds) or has(q,'how long|how many .* can .* make'):
            return pair(7,7,thin=prices==1 or k==1 and not same)
        if known or same or has(recent,'divide|divided|split'):
            return pair(7,7,thin=has(q,'left|rest|remaining') or k==1 and not same)
        return pair(6,thin=k in (2,5) or has(b,'left|still|remaining|needed|needs') or not (any(match) or k==1 or money))
    if prices==1:return no('mixed_units')
    if known:
        if k==1:return no('ambiguous_total')
        return pair(3,thin=k==6 and not initial or gain and k==0)
    if finish and k in (5,6,0):
        if loss and gain:return no('double_move')
        return pair(4 if loss else 5,thin=not (loss or gain) or k==0 and not initial)
    if k==1:
        if loss and not has(q,'spent|sold|gave|used|picked|planted|paid|ate|earned|eaten'):return no('outflow')
        return pair(0,thin=initial or has(b,'some .* more|but|rest|now|left|another .* times'))
    if loss and gain:return no('mixed')
    if loss:return pair(1,thin=k==0 and not same or k==6 and not (finish or initial))
    if gain:
        if k==5:return pair(5)
        if k==6:return pair(5,thin=not finish)
        return pair(2,thin=not(same and has(recent,'more|added|another|received|collected')) or initial)
    if k==2:return pair(1,thin=not has(q,'left|remain|remaining|need|rest'))
    return pair(0,thin=not (same and has(q,'both|did .* and|are there in|altogether')))

def rule(row,j):
    k=j%8
    common,initial,thin,chain=[bool(j&(1<<b)) for b in range(3,7)]
    if thin:return 'stop'
    if row==0:
        if k==3:return 'diff'
        if k==1 or k==0:return 'add'
    if row==1:
        if k==5:return 'add'
        if k in (0,2,6):return 'diff'
    if row==2 and k in (0,1,2):return 'add'
    if row==3 and k!=1:return 'diff'
    if row==4:
        if k in (5,0):return 'add'
        if k==6:return 'diff'
    if row==5 and k in (0,5,6):return 'diff'
    if row==6 and k in (0,1,2,6):return 'mul'
    if row==7 and k in (0,2,4,6,7):return 'div'
    return 'stop'
