"""Secondary grammar and review controls. No annotation input or execution authority."""
from . import read as A,model as M,normalize as N
from dialogue_ask import replay
import re

MODES=('base','shape','anchor','revised','city','precise','agreement')
PREFIX=re.compile(r"\b(?:name|call|label|record|save|list|title|mark|put)(?: this| it| that| the event| the meeting)"
                  r"(?: as| down as| under)?\s+|\b(?:called|named|titled|labelled|entitled|listed as|saved as|"
                  r"(?:event|title|name|meeting|appointment|it)(?:'s|'ll be| is| will be| should be| would be| can be| to be)"
                  r"(?: called| named| titled| listed as| for)?)\s+",re.I)
STOP=re.compile(r"(?:[,;?!]|\.(?:\s|$)|\s+(?:and|by|around|starts?|starting|beginning|begins?|"
                r"scheduled|happens|takes place|on|from|at|which|that|is at|will be at|for|"
                r"this (?:morning|afternoon|evening)|in the (?:morning|afternoon|evening))\b)",re.I)
TRAIL=re.compile(r"(?:\s+(?:and|at|on|for|from|by|to start|should be|will be|is|the time|please))+$",re.I)
DETERMINER=re.compile(r"(?i)(?:a|an)\s+")
BAD=re.compile(r"^(?:it|them|the title|meeting|event|a meeting|this event|my calendar|there|one|the event|me|the time|"
               r"next|tomorrow|this|for|my|please|this event|the appointment)$",re.I)
CITY=re.compile(r",\s*([A-Z][\w'-]*(?: [A-Z][\w'-]*){0,3})(?:,\s*[A-Z]{2}(?: \d{5})?)?")
DISTRACT=re.compile(r"\b(?:weather|forecast|alarm|what time|what day|availability|delete|remove|cancel|"
                     r"drop|free time|how much|find a|show me|payment|buy|order)\b",re.I)
CALENDAR=re.compile(r"\b(?:calendar|my (?:schedule|agenda|planner)|remind me)\b",re.I)
OPENER=re.compile(r"\b(?:log|add|save|put|note|enter|schedule|create|mark|place|update|remind|record|include|write|"
                  r"pencil|insert|make)\b",re.I)
RISK={'quoted':90,'named':65,'prefix':65,'weak_title':30,'question_title':20,
      'located':25,'street':70,'city':60,'address':35,'question_place':20,'weak_place':20,
      'clock':80,'bare_time':50,'date':65,'wildcard':20}


def anchor(turns):
    active=False
    for j,(r,x) in enumerate(turns):
        if r!='USER':
            continue
        asked=turns[j-1][1] if j and turns[j-1][0]=='SYSTEM' else ''
        if A.DECLINE.search(x) or A.A.stop(x):
            active=False
        elif (CALENDAR.search(x) and OPENER.search(x)) or (
              A.ACCEPT.search(x) and CALENDAR.search(asked) and OPENER.search(asked)):
            active=True
        elif DISTRACT.search(x) and not A.question(asked):
            active=False
    return active


def one_title(x):
    hits=set()
    for m in PREFIX.finditer(x):
        a=m.end()
        d=DETERMINER.match(x,a)
        if d:
            a=d.end()
        c=STOP.search(x,a)
        b=c.start() if c else len(x)
        if a>=b:
            continue
        cut=TRAIL.search(x,a,b)
        if cut:
            b=cut.start()
        a,b=A.clip(x,a,b)
        title=x[a:b]
        if (not A.X.allowed(x,a,b) or BAD.fullmatch(title) or A.FILLER.search(title)
            or N.DATE.search(title) or A.STREET.search(title)
            or any(N.time(t[0]) for t in N.TIME.finditer(title)) or A.OPEN.search(title)):
            continue
        if title:
            hits.add((a,b))
    return next(iter(hits)) if len(hits)==1 else None


def calibrated(i,row,turns):
    if not row:
        return None
    j,a,b,kind,origin,s,p=row
    # Fixed integer probability table. Each active source contributes one address.
    q=RISK[kind]
    if i in (0,3) and origin in ('context_user','context_assistant'):
        q-=10
    if i==1 and origin=='current':
        q+=5
    return (j,a,b,kind,origin,s,q)


def refine(turns,rows,allow_city):
    z=list(rows)
    title=rows[2]
    if title and title[3]!='quoted' and turns[title[0]][0]=='USER':
        j,a,b,k,o,s,p=title
        got=one_title(turns[j][1])
        if got:
            z[2]=(j,*got,'prefix',o,s,p)
    loc=rows[3]
    if loc and allow_city and loc[3] in ('street','address'):
        j,a,b,k,o,s,p=loc
        hit=CITY.match(turns[j][1],b)
        if hit and hit[1] not in ('I','It','What','Would','Could','At','The','Do','And'):
            z[3]=(j,a,hit.end(),'city',o,s,p)
    return tuple(calibrated(i,v,turns) for i,v in enumerate(z))


def prediction(hist,x,old,original):
    active,fields=original['edited']
    turns=(*hist,('USER',x))
    own=bool(active and anchor(turns))
    revised=refine(turns,fields,False)
    expanded=refine(turns,fields,True)
    precise=tuple(p if p and p[3] in family and p[4] not in ('context_assistant','context_user')
                  else None for p,family in zip(revised,(
                      ('date',),('clock',),('prefix','named','quoted'),('street',)),strict=True))
    two=bool(own and old and old['guard'][0][0]==4)
    return {'base':(active,fields),'shape':(active,revised),
            'anchor':(own,fields if own else M.EMPTY),'revised':(own,revised if own else M.EMPTY),
            'city':(own,expanded if own else M.EMPTY),'precise':(own,precise if own else M.EMPTY),
            'agreement':(two,precise if two else M.EMPTY)}


def review(history,text):
    if type(history) not in (list,tuple) or len(history)>=64:
        raise ValueError('history')
    history=tuple(history)
    for role,x in (*history,('USER',text)):
        if role not in ('USER','SYSTEM'):
            raise ValueError('speaker')
        A.A.validate(x)
    old=replay.run(history,text)
    raw=M.run(history,text,old)
    out=prediction(history,text,old,raw)
    active,rows=out['revised']
    return dict(task=4 if active else -1,fields=rows,complete=bool(active and all(rows)),
                review=tuple(name for name,row in zip(M.FIELDS,rows,strict=True) if row),
                confirmed=False,authority='DENY_ALL',executed=False)
