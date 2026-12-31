"""Role refinement for overt rate chains, changes in stock and incompatible units."""
from semantic import *
UNITS=[
    ('milliliter ml millilitre','liter litre l gallon'),('gram g','kilogram kg pound'),
    ('inch','foot feet yard mile'),('meter metre m','kilometer km centimeter cm'),
    ('minute','hour second'),('penny cent nickel quarter dime','dollar'),
]
def refine(raw):
    p=extract(raw)
    s=norm(raw)
    if not p.events:return p
    b,q=split(s)
    v=quantities(s)
    n=len(v)
    txt=set(words(s))
    if any(txt.intersection(a.split()) and txt.intersection(c.split()) for a,c in UNITS):return no('conversion')
    if has(s,'how many times .* than|same amount|same number as|how many .* must .* give|equal amount|how many .* can be left|age .* years ago'):return no('direction')
    k=ask_type(q)
    if p.name!='pair':
        if p.name=='parallel':
            if has(b,'a minute|an hour|per|day|yesterday|today|tomorrow|long|high|tall|away|top|later|up|down|left|bought|paid|spent|each'):
                return no('span')
            if has(q,'and') or any(has(x.after,'of|to|per') for x in v[:-1]):return no('selection')
            if not (n==3 and has(b,'and') and has(q,TOTAL)):return no('span')
        if p.name=='distribution':
            if not has(b,TOTAL+'|rest|remaining') or not has(q,'left|remaining|rest'):return no('stock')
        return p
    assert n==2
    i,j,a,c=p.events[0]
    def emit(r,t,flag=None):
        code=t+(j&24)
        if flag is True:code+=32
        return Plan(p.values,((r,code,a,c),),'pair')
    def at(x):
        return bool(set(x.content)&set(words(q)[:4]))
    # A quantity described as a change may be queried as the initial stock.
    if i==4 and k==6 and has(q,'buy|receive|win|start|collect|pick|get|earn|bring|have') and has(b,'left|remaining|now'):
        return emit(4,5)
    if i==4 and k==6 and not has(q,ACT):return no('start')
    if i==3 and k in (0,5) and not has(q,'rest|remaining') and has(b,'than|more|together|another|first|last|combined'):return no('total')
    if i==1 and k==2 and has(q,'need') and has(s,'per|each|hold|contain|sets of|at a time|to fit|to carry'):return no('container')
    if i==7:
        if k==2 and has(q,'left|remain|remaining|leftover'):return no('remainder')
        if has(b,'each|per|every') and has(q,'each|every|per'):
            if len(re.findall(r'\b(?:each|every|per)\b',b))>1:return no('nested')
            if has(q,'per day|every day|in each') and not has(b,SPLIT):return no('nested')
        if k==1 and has(b,'each|per|every') and not has(b,TOTAL+'|divided|share'):
            if at(v[0])!=at(v[1]) and not has(b,'some|unknown|same size|into groups'):return emit(6,1)
        if k==1 and not has(b,'total|in all|altogether'):return no('inverse')
        if has(q,'drink|cost|price|money|pay|dollar|earn|spend') and '$' in s:
            return emit(7,4,flag=True)
        if k==4 and has(q,'how many .* each') and has(b,'how many|more than'):return no('nested')
        if j%8 in (4,7):return emit(7,j%8)
    return p

def rule2(i,j):
    if i==7 and j&32 and j%8==4:return 'div'
    if i==6 and j%8==6 and j&16:return 'stop'
    if i==4 and j%8==0 and j&16:return 'stop'
    if i==3 and j%8==0 and j&8 and not j&16:return 'stop'
    return rule(i,j)
def admissible(i,j,x):
    # Absent a money unit, only issue a whole count for the grouping role.
    return not (i==7 and not j&32 and x is not None and '.' in x)
