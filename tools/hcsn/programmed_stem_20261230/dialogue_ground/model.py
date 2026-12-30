"""Ground a non-transactional dining draft in visible utterances only."""
from .extract import observe,WEIGHTS as W,validate
from dialogue_transfer.transfer import adapted

Q=W['q']
MODES=('ground','direct','alias','no_system','no_selection','allow_assertion','keep_cancel','keep_shift','no_expiry')
EMPTY=(False,(None,None,None))


def proposed(e,j,kind):
    if e is None:
        return None
    weight=(e.coeff+W['bind'][kind])*Q
    if not (0<=e.turn<=j<64 and 0<weight<1<<31):
        raise ValueError('address')
    if weight<W['cutoff']*Q:
        return None
    return (e.turn,e.a,e.b,j,kind,weight,e.witness)


def unique(turn,i):
    candidates=[e for e in turn.items if e.field==i]
    if candidates:
        top=max(e.coeff for e in candidates)
        best=[e for e in candidates if e.coeff==top]
        if len(best)==1:
            return best[0]
    return None


def event(turns,mode):
    # All carried hypotheses disappear on withdrawal. No instructions are sent.
    slots=[None,None,None]
    last=-100
    owner=False
    hinted=False
    open_goal=False
    offered=()
    prompted=False
    auxiliary=(None,None)
    def clear():
        nonlocal owner,hinted,open_goal,slots,offered,auxiliary,last,prompted
        owner=hinted=open_goal=prompted=False
        slots=[None,None,None]
        offered=()
        auxiliary=(None,None)
        last=-100
    def link(e,kind):
        if e is not None:
            slots[e.field]=proposed(e,j,kind)
    for j,z in enumerate(turns):
        c=z.flags
        names=[e for e in z.items if e.field==1]
        place=unique(z,2)
        time=unique(z,0)
        name=unique(z,1)
        if j-last>W['life']*2 and mode!='no_expiry':
            clear()
        if not z.user:
            if mode=='no_system':
                continue
            if 'other' in c and 'food' not in c:
                if mode!='keep_shift':
                    clear()
                continue
            if 'closed' in c:
                if mode=='allow_assertion' and owner:
                    link(name,'assertion')
                    link(place,'assertion')
                    link(time,'assertion')
                    open_goal=True
                offered=()
                auxiliary=(None,None)
                prompted=False
                continue
            prompted=bool('ask' in c and 'booking' in c and (owner or 'food' in c))
            if 'food' in c and not owner:
                hinted=True
                last=j
            if not (owner or hinted):
                continue
            if names:
                offered=tuple(names) if len(names)<=W['max_options'] else ()
                auxiliary=(time,place)
            elif place or time:
                auxiliary=(time or auxiliary[0],place or auxiliary[1])
            continue
        if 'withdraw' in c or 'negative' in c or 'different' in c:
            if mode!='keep_cancel':
                clear()
            continue
        if 'other' in c and 'food' not in c and ('switch' in c or 'booking' in c):
            if mode!='keep_shift':
                clear()
            continue
        if 'food' in c or hinted and 'booking' in c or 'booking' in c and (place or name and name.witness in ('quote','name','marker')) and 'other' not in c:
            owner=True
            last=j
        if not owner:
            continue
        action='booking' in c or prompted and 'positive' in c
        if action:
            open_goal=True
            last=j
        if z.choice and mode!='no_selection':
            index=len(offered)-1 if z.choice==-1 else z.choice-1
            if 0<=index<len(offered):
                chosen=offered[index]
                if name and name.witness in ('quote','name','marker'):
                    # An ordinal and an independently named target can conflict.
                    slots[1]=None
                else:
                    link(chosen,'choice')
                if not slots[2]:
                    link(auxiliary[1],'choice')
            else:
                slots[1]=None
        elif name and (action or name.witness!='capital' or not offered and not place):
            link(name,'user')
        elif len(offered)==1 and (action or 'positive' in c or 'reference' in c):
            if slots[1] is None or 'positive' in c or 'reference' in c:
                link(offered[0],'affirm' if 'positive' in c or 'reference' in c else 'implied')
        elif len(offered)>1 and action and slots[1] is None:
            if mode=='no_selection':
                link(offered[-1],'implied')
        if place:
            link(place,'user')
        elif not slots[2] and (action or 'positive' in c or 'reference' in c):
            link(auxiliary[1],'affirm')
        if time:
            link(time,'user')
        elif 'positive' in c and open_goal and not slots[0]:
            link(auxiliary[0],'affirm')
        if action or 'positive' in c or z.choice or name:
            offered=()
            auxiliary=(None,None)
        prompted=False
    return (True,tuple(slots)) if open_goal else EMPTY


def direct(turns):
    # Latest printed candidate per field. No selection, confidence or matching of lists.
    rows=[None]*3
    seen=active=False
    for j,z in enumerate(turns):
        if z.user and ('withdraw' in z.flags or 'other' in z.flags and 'food' not in z.flags):
            rows=[None]*3
            seen=active=False
            continue
        if z.user and 'food' in z.flags:
            seen=True
        if not seen:
            continue
        if z.user and 'booking' in z.flags:
            active=True
        for e in z.items:
            rows[e.field]=(j,e.a,e.b,j,'latest',0,e.witness)
    return (True,tuple(rows)) if active else EMPTY


def predict(history,text):
    if len(history)>=64:
        return None
    utterances=(*history,('USER',text))
    parsed=[]
    only=[]
    ask=0
    for j,(r,s) in enumerate(utterances):
        z=observe(j,r,s,ask)
        parsed.append(z)
        only.append(observe(j,r,s,0) if r=='USER' and ask else z)
        ask=z.asked if r=='SYSTEM' else 0
    a,r=adapted(history,text,True)
    legacy=(a,tuple((p[0],p[1],p[2],p[0],'alias',0,p[3]) if p else None for p in r[1:]))
    out={mode:event(only if mode=='no_system' else parsed,mode) for mode in MODES if mode not in ('alias','direct')}
    out.update(alias=legacy,direct=direct(parsed))
    return out


def inspect(history,text):
    if type(history) not in (tuple,list) or len(history)>=64:
        raise ValueError('history')
    for r,x in (*history,('USER',text)):
        if r not in ('SYSTEM','USER'):
            raise ValueError('role')
        validate(x)
    active,rows=predict(tuple(history),text)['ground']
    return dict(proposed=active,rows=rows,missing=tuple(k for k,v in zip(W['fields'],rows) if v is None),
                authority='DENY_ALL',confirmed=False,executed=False)
