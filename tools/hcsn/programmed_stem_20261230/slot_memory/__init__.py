"""Per-request offline roundtrip, compatible with RequestOrgan.read and raw entity labels."""
from operator import index
import re

from .memory import Memory, PLURAL, reply
from slot_expansion import parse, LABELS

ROOT = dict(role='reviewer',device='desk',session='scratch')
CHILD = dict(role='reviewer',device='phone',session='branch')


def require(ok):
    if not ok:
        raise ValueError('private request invariant failed')


def act(memory,scope,op,q,rev,tick,status,**fields):
    result = memory.apply(dict(**scope,op=op,request=q,rev=rev,**fields),now=tick)
    require(result['status']==status and result['authority']=='DENY_ALL' and result['executed'] is False)
    require(memory.audit()['retained_text_nodes']==0)
    return result


def remember(task,slots,mode='weights',*,plural=()):
    """Write a single atomic local batch, fork, restore, independently revoke, then expire."""
    m = Memory(mode)
    act(m,ROOT,'open',1,0,0,'opened')
    answer = m.apply(dict(**ROOT,op='put',request=2,rev=1,task=task,slots=slots,
                          plural=list(plural),ttl=30),now=1)
    require(m.audit()['retained_text_nodes']==0)
    if answer['status']!='stored':
        require(m.audit()['historical_cells']==0)
        return reply(answer['status'],slots={})
    act(m,ROOT,'fork',3,2,2,'forked',child_role=CHILD['role'],
        child_device=CHILD['device'],child_session=CHILD['session'])
    act(m,ROOT,'restore',4,2,3,'restored',source_rev=1)
    empty = act(m,ROOT,'recall',5,3,3,'recalled',task=task)
    require(not empty['slots'])
    saved = act(m,CHILD,'recall',1,1,4,'recalled',task=task)
    require(saved['slots']==slots)
    # Clear purges the parent's entire journal without affecting the fork.
    act(m,ROOT,'clear',6,3,5,'cleared')
    require(act(m,CHILD,'recall',2,1,5,'recalled',task=task)['slots']==slots)
    require(m.audit()['historical_cells']==len(slots))
    expired = act(m,CHILD,'recall',3,1,31,'recalled',task=task)
    require(not expired['slots'] and m.audit()['historical_cells']==0)
    return reply('roundtrip',slots=saved['slots'],parent_restored=True,
                 parent_cleared=True,child_independent=True,expired=True)


def consume(task,text,mode='weights'):
    """The parser receives text. Only typed slot values reach the memory state machine."""
    parsed = parse(task,text)
    task = parsed['task']
    def refuse(status,review):
        return reply(status,task=task,slots={},spans=[],review=sorted(review))
    if task is None:
        return refuse('unresolved_intent',[])
    if not parsed['spans'] or parsed['review']:
        return refuse('review',parsed['review'])
    groups = {}
    for row in parsed['spans']:
        require(text[row['start']:row['end']]==row['value'])
        groups.setdefault(row['slot'],[]).append(row)
    plural,unclear = [],[]
    for slot,rows in groups.items():
        if len(rows)==1:
            continue
        between = [text[a['end']:b['start']].strip(' "“”‘’\t\n\r') for a,b in zip(rows,rows[1:])]
        if ((task,slot) not in PLURAL or
                not all(re.fullmatch(r',?\s*(?:and|&)',gap,re.I) for gap in between)):
            unclear.append(slot)
        else:
            plural.append(slot)
    if unclear:
        return refuse('review',unclear)
    result = remember(task,parsed['slots'],mode,plural=plural)
    if result['status']!='roundtrip':
        return refuse('review',list(groups))
    return dict(parsed,slots=result['slots'],status='draft')


def route(router,text,version='both',mode='weights'):
    """Use the existing upstream .read(text) protocol. No route state is kept here."""
    if version not in ('base','both'):
        raise ValueError('unknown version')
    if type(text) is not str or not 1<=len(text)<=4096 or not text.strip() or '\x00' in text:
        return consume(None,text,mode)
    try:
        text.encode('utf8')
    except UnicodeEncodeError:
        return consume(None,text,mode)
    ids,calls = router.read(text)
    chosen = ids[0] if version=='base' else ids[-1]
    require(type(chosen) is not bool and type(calls) is not bool)
    k,count = index(chosen),index(calls)
    require(-1<=k<len(LABELS) and count>=0)
    response = consume(tuple(LABELS)[k] if k>=0 else None,text,mode)
    return dict(response,version=version,hia_calls=count)


__all__ = ['Memory','remember','consume','route']
