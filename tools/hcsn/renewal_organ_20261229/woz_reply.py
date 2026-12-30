"""Bilingual non-autoregressive readout for the eight visible WOZ fields.
No history kept internally. Never books, cancels or contacts any service.
"""
import json
from hashlib import sha256
import hia_q38 as h

__all__=['reply']
S=h.S
M=2048
C=S//M
HALF=S//2
Z=(0,)*20
SERVICES=('restaurant','hotel','train')
ACTIONS=('ask','confirm','correct')
LANG=('en','zh')
OWN=(0,0,0,1,1,1,2,2)
KEYS=('restaurant-bookday','restaurant-bookpeople','restaurant-booktime',
      'hotel-bookday','hotel-bookpeople','hotel-bookstay','train-day','train-bookpeople')
DAYS=('monday','tuesday','wednesday','thursday','friday','saturday','sunday')
DIGITS=tuple(map(str,range(1,9)))
TABLE=(DAYS,DIGITS,tuple('%02d:%02d'%divmod(i,60) for i in range(1440)),
       DAYS,DIGITS,DIGITS,DAYS,tuple(map(str,range(1,11)))+('15',))
CODE=tuple({v:i for i,v in enumerate(t,1)} for t in TABLE)
NAMES=(('dining day','number of diners','dining time','check-in day','number of guests',
        'length of stay','travel day','number of passengers'),
       ('用餐日','用餐人数','用餐时间','入住日','入住人数','入住时长','出发日','乘客人数'))
CN=('餐厅预订','酒店入住','火车出行')
# Service, action and language determine a sentence frame in one step.
FRAMES=tuple(
 [('For the '+d+' draft, could you provide ','?') for d in SERVICES]+
 [('Does the '+d+' draft look right with ','?') for d in SERVICES]+
 [('Compared with the previous '+d+' draft, ','.') for d in SERVICES]+
 [(d+'草稿还缺','，能补充一下吗？') for d in CN]+
 [(d+'草稿中，','。请核对这些信息。') for d in CN]+
 [('与上一份'+d+'草稿相比，','。') for d in CN])


def _mat(rows):
    rows=tuple(rows)
    if len(rows)>20:
        raise ArithmeticError('rows')
    return rows+((0,0,0,0,0),)*(20-len(rows))


def _av(i,j):
    return (i,j,HALF,HALF,0)


# Codes 0..1440 use complementary rails. A quotient computes a>=b exactly.
CMP=_mat([(i,24+i,C,C,0) for i in range(8)]+[(8+i,16+i,C,C,0) for i in range(8)])
CMP_R=(C,)*16+(0,)*4
PRES=_mat((i,0,C,0,0) for i in range(16))
PRES_R=(S-C,)*16+(0,)*4
# Index = 3*action + service. Condition code 1..5 = missing, present,
# added, changed, removed. False lanes remain zero.
TARGET=_mat(_av(i//3,3+i%3) for i in range(9))
FRAME=_mat(_av(i%9,9+i//9) for i in range(18))
JOIN=_mat([_av(i,i+8) for i in range(8)]+[_av(16+i,24+i) for i in range(8)])
DIFF=_mat(_av(i,i+8) for i in range(8))
ADD_REMOVE=_mat([_av(i,24+i) for i in range(8)]+[_av(16+i,8+i) for i in range(8)])
ASK_CONFIRM=_mat([_av(8+i,16+OWN[i]) for i in range(8)]+
                 [_av(i,19+OWN[i]) for i in range(8)])
EDIT=_mat([_av(i,16+OWN[i]) for i in range(8)]+[_av(i+8,16+OWN[i]) for i in range(8)])
CHANGE=_mat(_av(i,8+OWN[i]) for i in range(8))
# Fixed slot-local lexical index 5*i + condition in 1..40. One-hot events
# become exact phrase addresses by a three-layer, nonnegative linear map.
W=S//128
WORD1=_mat([(i,8+i,(5*i+1)*W,(5*i+2)*W,0) for i in range(8)]+
           [(16+i,24+i,(5*i+3)*W,(5*i+4)*W,0) for i in range(8)])
WORD2=_mat([_av(i,8+i) for i in range(8)]+[(16+i,0,(5*i+5)*W,0,0) for i in range(8)])
WORD3=_mat(_av(i,8+i) for i in range(8))
ACTIVE=_mat((i,0,S//64,0,0) for i in range(8))
ACTIVE_R=(S-S//64,)*8+(0,)*12
READ=_mat(_av(i,8+i) for i in range(8))
MASK=_mat(_av(i,16+i%8) for i in range(16))
PIN=sha256(json.dumps([SERVICES,ACTIONS,LANG,OWN,KEYS,TABLE,NAMES,CN,FRAMES,
    CMP,CMP_R,PRES,PRES_R,TARGET,FRAME,JOIN,DIFF,ADD_REMOVE,ASK_CONFIRM,EDIT,CHANGE,
    WORD1,WORD2,WORD3,ACTIVE,ACTIVE_R,READ,MASK],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def _step(engine,rows,x,initial=Z):
    return engine.step(tuple(x)+(0,)*(32-len(x)),rows,initial)


def _oh(k,n):
    return tuple(int(i==k) for i in range(n))


def _project(engine,a,b,owner,act,lang):
    # a=current, b=explicit earlier snapshot, 0=absent. No raw string enters
    # the generator. The previous vector is never passed to the lexical stage.
    cmp,_=_step(engine,CMP,a+b+tuple(M-1-v for v in a+b),CMP_R)
    flags,_=_step(engine,PRES,a+b,PRES_R)
    now=flags[:8]
    before=flags[8:16]
    comp=tuple(1-v for v in now+before)
    matches,_=_step(engine,TARGET,_oh(act,3)+_oh(owner,3))
    heads,_=_step(engine,FRAME,matches[:9]+_oh(lang,2))
    if sum(heads)!=1:
        raise ArithmeticError('invalid frame')
    # At least one comparison holds. Exactly one holds iff a != b.
    both,r=_step(engine,JOIN,now+before+cmp[:16])
    xor=tuple(v>>37 for v in r[8:16])
    changed,_=_step(engine,DIFF,both[:8]+xor)
    edits,_=_step(engine,ADD_REMOVE,now+before+comp)
    first,_=_step(engine,ASK_CONFIRM,now+comp[:8]+matches[:6])
    delta,_=_step(engine,EDIT,edits[:16]+matches[6:9])
    changed,_=_step(engine,CHANGE,changed[:8]+matches[6:9])
    add,drop=delta[:8],delta[8:16]
    x=first[:16]+add+changed[:8]
    u,_=_step(engine,WORD1,tuple(512*v for v in x))
    v,_=_step(engine,WORD2,u[:16]+tuple(256*w for w in drop))
    y,r=_step(engine,WORD3,v[:16])
    words=y[:8]
    if any(r) or any(w and not 5*i<w<=5*i+5 for i,w in enumerate(words)):
        raise ArithmeticError('phrase address')
    active,_=_step(engine,ACTIVE,words,ACTIVE_R)
    visible,_=_step(engine,READ,active[:8]+now)
    # All 11 value bits must independently pass the selected current-value
    # mask. Two bit planes per call. Values from other domains are zeroed.
    values=[0]*8
    for shift in range(0,11,2):
        bits=tuple((k>>j)&1 for j in (shift,shift+1) for k in a)
        picks,_=_step(engine,MASK,bits+visible[:8])
        for i,z in enumerate(picks[:16]):
            values[i%8]|=z<<(shift+i//8)
    if any((k!=0)!=(w!=0 and (w-1)%5 not in (0,4)) for k,w in zip(values,words)):
        raise ArithmeticError('value visibility')
    return heads.index(1),words,tuple(values)


def _validate(fields):
    if type(fields) is not dict or len(fields)>8:
        return None
    if any(type(k) is not str or k not in KEYS or type(v) is not str
           or v not in CODE[KEYS.index(k)] for k,v in fields.items()):
        return None
    return tuple(CODE[i].get(fields.get(k),0) for i,k in enumerate(KEYS))


def _fragment(zh,word,value):
    i,kind=divmod(word-1,5)
    noun=NAMES[zh][i]
    if kind==0:
        return noun if zh else 'the '+noun
    if kind==4:
        return noun+'不再列出' if zh else 'the '+noun+' is no longer listed'
    raw=TABLE[i][value-1]
    if i in (0,3,6):
        val='周'+'一二三四五六日'[value-1] if zh else raw.capitalize()
    elif i==2:
        val=raw
    elif zh:
        val=raw+('晚' if i==5 else '人')
    elif i==5:
        val=raw+(' night' if raw=='1' else ' nights')
    else:
        val=raw
    if zh:
        return (noun+'为'+val,'新增了'+noun+'（'+val+'）',noun+'改为'+val)[kind-1]
    if kind==1:
        if i in (1,4,7):
            unit={1:'diner',4:'guest',7:'passenger'}[i]
            return raw+' '+unit+('' if raw=='1' else 's')
        return val+' as the '+noun if i!=5 else 'a stay of '+val
    return 'the '+noun+(' was added as ' if kind==2 else ' changed to ')+val


def _realize(frame,words,values):
    if not any(words):
        return None
    zh=frame//9
    left,right=FRAMES[frame]
    parts=[_fragment(zh,w,k) for w,k in zip(words,values) if w]
    if zh:
        body=('、' if frame<12 else '，').join(parts)
    else:
        body=', '.join(parts[:-1])+' and '+parts[-1] if len(parts)>1 else parts[0]
    return left+body+right


def reply(visible,service,action,lang='zh',*,previous=None,engine=None):
    """One explicit dialogue act for one service. None is an abstention.
    Inputs are canonical dictionaries from woz_cell.visible(). A correction
    needs two snapshots of the same draft and is not an authorization.
    """
    if any(type(k) is not str or k not in labels for k,labels in
           ((service,SERVICES),(action,ACTIONS),(lang,LANG))):
        return None
    if action=='correct' and previous is None:
        return None
    a=_validate(visible)
    b=_validate(previous if previous is not None else {})
    if a is None or b is None:
        return None
    eng=h.CarryNative() if engine is None else engine
    head,ids,v=_project(eng,a,b,SERVICES.index(service),ACTIONS.index(action),LANG.index(lang))
    return _realize(head,ids,v)
