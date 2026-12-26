"""Prefix-only scalar candidates. No raw content is serialized."""
import re,json
from collections import defaultdict

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=False)

def leaves(x,path=()):
    if isinstance(x,dict) and x:
        for k,v in sorted(x.items()):yield from leaves(v,path+(k,))
    elif isinstance(x,list) and x:
        for i,v in enumerate(x):yield from leaves(v,path+(i,))
    else:yield path,canonical(x)

def calls(messages):
    rows=[]
    for m in messages:
        if m['role']=='user':rows.append(None)
        elif m['role']=='assistant' and rows:
            if rows[-1] is None:rows[-1]=[]
            if not rows[-1] and m.get('tool_calls'):
                t=m['tool_calls'][0]
                a=t['arguments']
                if type(a)==str:a=json.loads(a)
                assert type(a)==dict
                rows[-1]=[t['name'],tuple(leaves(a))]
    assert rows[-1] is None and all(v is not None for v in rows[:-1])
    return rows

TOKEN=re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|#?[\w]+(?:[-'][\w]+)*")
DATE=re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')
PUBLIC=set(('first_name last_name zip address1 address2 city state country email user_id order_id product_id '
            'reservation_id payment_method_id item_id flight_number date origin destination amount cabin '
            'flight_type insurance total_baggages nonfree_baggages payment_id orders reservations items '
            'passengers flights payment_methods payment_history payment_method baggage price id name').split())

def shape(t):
    if '@' in t:return 'email'
    if t.startswith('#'):return 'tagged'
    if DATE.fullmatch(t):return 'iso'
    if t.isdigit():return 'digits'+str(min(len(t),12))
    if any(v.isdigit() for v in t):
        if '_' in t:return 'underscore'
        if '-' in t:return 'hyphens'
        return 'mixed'+str(min(len(t),12))
    if t.isupper():return 'upper'+str(min(4,len(t)))
    if t.istitle() and len(t)>1:return 'title'
    return 'other'

def firstlast(entries):
    first={};last={}
    for key,v in entries:
        first.setdefault('F'+key,v)
        last['L'+key]=v
    first.update(last)
    return first

def surface(content):
    tokens=TOKEN.findall(content)
    cats=[shape(t)for t in tokens]
    for i,t in enumerate(tokens):
        tag=cats[i]
        yield tag,canonical(t)
        if tag=='title':
            if i+1<len(cats) and cats[i+1]=='title':yield 'pair0',canonical(t)
            if i and cats[i-1]=='title':yield 'pair1',canonical(t)
        if tag=='tagged':yield 'untagged',canonical(t[1:])
        if t.isdigit() and len(t)<=18:
            yield 'int'+tag,canonical(int(t))
            yield 'tag'+tag,canonical('#'+t)
        if tag.startswith('mixed') or tag=='email':
            yield 'up'+tag,canonical(t.upper())
            yield 'lo'+tag,canonical(t.lower())

def scalar(v,key='root'):
    if type(v)==dict:
        for name,x in v.items():
            if name not in PUBLIC and any(c.isdigit()for c in name):
                yield 'key'+shape(name),canonical(name)
            yield from scalar(x,name if name in PUBLIC else 'misc')
    elif type(v)==list:
        for item in v:yield from scalar(item,key)
    else:
        yield '/'+key,canonical(v)
        if type(v)==str:
            cat=shape(v)
            yield '.'+cat,canonical(v)
            if cat.startswith('digits'):yield '.tag'+cat,canonical('#'+v)

def tool_candidates(content):
    try:v=json.loads(content)
    except ValueError:
        yield from surface(content)
    else:yield from scalar(v)

def remember(first,last,pairs):
    # Near/far mean the closest/farthest event containing the candidate class.
    for key,v in pairs.items():first.setdefault('E'+key,v)
    last.update({'R'+k:v for k,v in pairs.items()})

def visible(messages):
    past={};tools={};old={};recent={}
    for m in messages:
        if m['role']=='user':
            current=firstlast(surface(m['content']))
            yield current,{**past,**old},{**tools,**recent}
            remember(past,old,current)
        elif m['role']=='tool':
            remember(tools,recent,firstlast(tool_candidates(m['content'])))
