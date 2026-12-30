"""Local calendar and alarm parameter completion, using response offsets only."""
import re
from .state import DATE,TIME,TITLE,LOCATION,Session,need

CLOCK=re.compile(r"(?<![0-9:])(?P<number>[01]?\d|2[0-3])(?P<minutes>:[0-5]\d)?"
                 r"(?:\s*(?P<suffix>[ap]\.?m\.?|o['’ ]?clock))?(?![0-9:])",re.I)
PREP=re.compile(r"(?:\bat|\bby|\baround|\bfor|\btime is|\bstart(?:s)?(?: at)?)\s*$",re.I)
CUT=re.compile(r"(?:[,;?!]|\.(?:\s|$)|\b(?:and|which|starting|starts?|begins?|at|from|"
               r"located|to be held|on|scheduled|around|by|near|where|for|as)\b)",re.I)
NAMED=re.compile(r"\b(?:(?:name|call|label|title|mark|put|record|save|schedule) "
                r"(?:it|this|that|the alarm|the event|the meeting)(?: as| for)?|"
                r"(?:title|name|label)(?: of (?:the|my|this) (?:event|appointment|alarm))?"
                r"(?: is| should be| will be| to be| it| as)?|"
                r"named|titled|called|(?:the |my |this )?(?:event|alarm|appointment) (?:is|will be|should be)(?: for)?|"
                r"it(?:'s| is| will be| should be)(?: for)?|as|for|event)\s+",re.I)
LOCATED=re.compile(r"\b(?:at|in|near|located at|held at|(?:location|place|venue|address) (?:is|will be))\s+",re.I)
DAYPART=re.compile(r"(?:\s+(?:in|of|during))?(?:\s+(?:the|this|tomorrow))?\s+(morning|afternoon|evening|night)\b",re.I)
BEFORE=re.compile(r"(?:\b(?:this|tomorrow|the) )?\b(morning|afternoon|evening|night)\s+$",re.I)
STREET=re.compile(r"(?<!\w)\d{1,6}\s+(?:[\w.'-]+\s+){0,5}(?:street|st|road|rd|drive|dr|lane|ln|court|ct|"
                  r"boulevard|blvd|avenue|ave|way|parkway|circle|place|terrace)\.?(?!\w)",re.I)
WORD=re.compile(r"[A-Za-z]\w*")
TRIM=re.compile(r"(?i)(?:^|\s+)(?:and|please|at|by|on|from|for|will be|is|starting|starts|begins)\s*$")
STOP={'yes','no','please','ok','okay','that','it','sure','the event','an event','an appointment',
      'my calendar','the meeting','the alarm','the name','me','there','then','the time'}


def trim(text,a,b):
    while a<b and text[a] in ' \'"“”«».,:-':
        a+=1
    while a<b and text[b-1] in ' \'"“”«».,:?!-':
        b-=1
    return a,b


def boundary(text,start,end,blocked):
    hit=CUT.search(text,start,end)
    if hit:
        end=hit.start()
    for a,b in blocked:
        if a<=start<b:
            return start,start
        if start<a<end:
            end=a
    m=TRIM.search(text[start:end])
    if m:
        end=start+m.start()
    return trim(text,start,end)


def allowed(text,a,b):
    return (0<b-a<=80 and WORD.search(text[a:b]) and text[a:b].casefold() not in STOP
            and len(text[a:b].split())<=9)


def extract(task,text,mask,old):
    if task not in (1,4):
        return old
    spans,status,minute=old
    found=set(spans)
    dated={(a,b) for k,a,b in found if k=='date'}
    addresses=[trim(text,*m.span()) for m in STREET.finditer(text)] if task==4 else []
    clocks=[]
    for match in CLOCK.finditer(text):
        a,b=match.span()
        if any(i<=a<j for i,j in dated|set(addresses)):
            continue
        mark=match['suffix']
        if not (mark or match['minutes'] or PREP.search(text[:a]) or DAYPART.match(text,b) or BEFORE.search(text[:a]) or
                mask&TIME and not text[:a].strip()):
            continue
        clocks.append((a,b,match))
    if len(clocks)==1:
        a,b,m=clocks[0]
        hour=int(m['number'])
        mins=int((m['minutes'] or ':00')[1:])
        part=(m['suffix'] or '').lower()
        if 1<=hour<=12 and part[:1] in ('a','p'):
            hour=hour%12+12*(part[0]=='p')
            minute='%02d:%02d'%(hour,mins)
        found={x for x in found if x[0]!='time'}
        found.add(('time',a,b))
    rewritten=set()
    for kind,a,b in found:
        if kind!='time':
            rewritten.add((kind,a,b))
            continue
        if any(i<=a<j for i,j in addresses):
            continue
        while b>a and text[b-1] in ' .':
            b-=1
        left=BEFORE.search(text[:a])
        right=DAYPART.match(text,b)
        if left:
            a=left.start()
        if right:
            b=right.end()
        if left or right:
            day=(left or right)[1].lower()
            digits=re.search(r"\b([01]?\d|2[0-3])(?::([0-5]\d))?\b",text[a:b])
            if digits and 1<=int(digits[1])<=12:
                h=int(digits[1])%12+12*(day!='morning')
                minute='%02d:%02d'%(h,int(digits[2] or 0))
        if a<b:
            rewritten.add((kind,a,b))
    found=rewritten
    if addresses:
        found={x for x in found if x[0]!='location'}
    blocked=dated|{(a,b) for a,b,m in clocks}|{(a,b) for k,a,b in found if k=='time'}
    names=[]
    for m in NAMED.finditer(text):
        a,b=boundary(text,m.end(),len(text),blocked)
        if allowed(text,a,b) and not any(i<=a<j for i,j in addresses):
            names.append((a,b))
    places=addresses.copy()
    if task==4 and not places:
        for m in LOCATED.finditer(text):
            a,b=boundary(text,m.end(),len(text),blocked)
            if allowed(text,a,b):
                places.append((a,b))
    occupied=blocked|set(places)
    if mask&TITLE and not names:
        a,b=boundary(text,0,len(text),occupied)
        if allowed(text,a,b):
            names.append((a,b))
    if mask&LOCATION and not places and not names:
        a,b=boundary(text,0,len(text),blocked)
        if allowed(text,a,b):
            places.append((a,b))
    if names:
        names=[names[0]]
    if len(names)==1:
        found={x for x in found if x[0]!='title'}
        a,b=names[0]
        if text[a:a+2].lower()=='a ':
            a+=2
        if a<b:
            found.add(('title',a,b))
    if len(places)==1 and not any(k=='title' and a==places[0][0] for k,a,_ in found):
        found={x for x in found if x[0]!='location'}
        found.add(('location',*places[0]))
    need(all(0<=a<b<=len(text) for k,a,b in found))
    return tuple(sorted(found)),status,minute


class Dialogue:
    """One offline session. Returns current utterance offsets, never a device draft."""
    def __init__(self,mode='full'):
        self.actor=Session(mode)

    def feed(self,speaker,text):
        from context_transfer.model import params
        answer=self.actor.feed(speaker,text)
        if answer is None:
            return None
        i=answer['index']
        result=((),'abstain',None)
        if i>=0:
            result=params(i,text)
            if answer['phase']=='fill':
                result=extract(i,text,answer['asked'],result)
        spans,status,minute=result
        return dict(**answer,spans=spans,prior_parser_status=status,minute=minute)
