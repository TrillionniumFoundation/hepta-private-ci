"""English slot expansion for supplied tasks. No execution."""
from pathlib import Path
import sys
import re

from .field import LABELS, INDEX, MASK, Tape, Weights, CAPACITY
from .context import dinner,weather
from .media import add,creative,music,rate,screening
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from task_memory.memory import Sparse, SLOTS, integer, label, MAX_REVISIONS, MAX_COUNTER, MAX_TTL

HANDLERS = {'AddToPlaylist':add,'BookRestaurant':dinner,'GetWeather':weather,
            'PlayMusic':music,'RateBook':rate,'SearchCreativeWork':creative,
            'SearchScreeningEvent':screening}
if tuple(HANDLERS)!=tuple(LABELS) or tuple(LABELS)!=tuple(SLOTS):
    raise RuntimeError('task taxonomy mismatch')


def quoted(tape):
    defaults = {'AddToPlaylist':'entity_name','BookRestaurant':'restaurant_name','GetWeather':'city',
                'PlayMusic':'track','RateBook':'object_name','SearchCreativeWork':'object_name',
                'SearchScreeningEvent':'movie_name'}
    for m in re.finditer(r'"([^"\n]+)"|“([^”\n]+)”|‘([^’\n]+)’',tape.text):
        left = tape.text[:m.start()].lower().rstrip()
        slot = defaults[tape.task]
        if tape.task in ('AddToPlaylist','PlayMusic'):
            if re.search(r"\b(?:by|artist)$",left):
                slot = 'artist'
            elif re.search(r"\bplaylist(?: called| named)?$",left) or (tape.task=='AddToPlaylist' and
                    re.search(r"\b(?:to|onto)(?: my| the)?$",left)):
                slot = 'playlist'
            elif tape.task=='PlayMusic' and re.search(r"\balbum(?: called| named)?$",left):
                slot = 'album'
        elif tape.task=='BookRestaurant' and re.search(r'\b(?:in|city of)$',left):
            slot = 'city'
        elif tape.task=='SearchScreeningEvent' and re.search(r'\bat(?: the)?$',left):
            slot = 'location_name'
        tape.propose(slot,*m.span(m.lastindex),'quote',chars=' \t\r\n')
        tape.hide(*m.span())


class Parser:
    def __init__(self,edits=None):
        self.weights = Weights(edits)

    def parse(self,task,text):
        valid = type(task) is str and task in LABELS and type(text) is str and 1<=len(text)<=4096
        if valid:
            try:
                text.encode('utf8')
                valid = MASK not in text and bool(text.strip())
            except UnicodeEncodeError:
                valid = False
        if not valid:
            return Tape(None,'',self.weights).finish()
        tape = Tape(task,text,self.weights)
        quoted(tape)
        HANDLERS[task](tape)
        return tape.finish()


_DEFAULT = Parser()


def parse(task,text):
    return _DEFAULT.parse(task,text)


def consume(task,text,mode='weights'):
    if mode not in ('weights','dict'):
        raise ValueError('unsupported mode')
    result = parse(task,text)
    columns,counts,order = {},{},[]
    for span in result['spans']:
        slot = span['slot']
        n = counts.get(slot,0)
        counts[slot] = n+1
        if mode=='weights':
            key = CAPACITY*INDEX[(task,slot)]+n
            payload = Sparse.encode(span['value'])
        else:
            key = task,slot,n
            payload = span['value']
        if n>=CAPACITY or key in columns:
            raise ArithmeticError('slot address collision')
        columns[key] = span['start'],span['end'],payload
        order.append((slot,n))
    values,new_spans = {},[]
    for slot,n in order:
        key = CAPACITY*INDEX[(task,slot)]+n if mode=='weights' else (task,slot,n)
        a,b,payload = columns[key]
        value = Sparse.decode(payload) if mode=='weights' else payload
        values.setdefault(slot,[]).append(value)
        new_spans.append(dict(slot=slot,start=a,end=b,value=value))
    return dict(result,slots=values,spans=new_spans)


LEGACY = {
    'AddToPlaylist':dict(artist='artist',entity_name='title',playlist='playlist'),
    'BookRestaurant':dict(city='city',cuisine='cuisine',restaurant_name='restaurant',
                          party_size_number='party_size',timeRange='time',poi='location'),
    'GetWeather':dict(city='city',condition_description='condition',condition_temperature='condition',
                      current_location='location',geographic_poi='location',timeRange='time'),
    'PlayMusic':dict(track='title',album='album',artist='artist',playlist='playlist',genre='genre',service='service'),
    'RateBook':dict(best_rating='scale',object_name='title',rating_value='rating'),
    'SearchCreativeWork':dict(object_name='title',object_type='work_type'),
    'SearchScreeningEvent':dict(location_name='cinema',movie_name='title',timeRange='time'),
}
if any(not set(m).issubset(LABELS[t]) or not set(m.values()).issubset(SLOTS[t]) for t,m in LEGACY.items()):
    raise ValueError('unknown legacy projection')


def legacy_plan(task,text,*,device,session,request,rev,ttl):
    """Loss-aware offline projection. All raw occurrences remain in the result."""
    result = consume(task,text)
    mapping = LEGACY.get(result['task'],{})
    by_target,unmapped = {},[]
    for span in result['spans']:
        if span['slot'] not in mapping:
            unmapped.append(span['slot'])
        else:
            by_target.setdefault(mapping[span['slot']],[]).append(span['value'])
    collisions = sorted(k for k,v in by_target.items() if len(v)>1)
    plan = dict(result,unmapped=unmapped,collisions=collisions,events=[],status='review')
    if result['review'] or collisions or not by_target:
        return plan
    n = len(by_target)
    if not (label(device) and label(session) and integer(rev,1,MAX_REVISIONS-n)
            and integer(request,1,MAX_COUNTER-n+1) and integer(ttl,1,MAX_TTL)):
        plan['status'] = 'bad_header'
        return plan
    plan['events'] = [dict(op='put',task=task,slot=slot,value=values[0],device=device,session=session,
                           request=request+i,rev=rev+i,ttl=ttl) for i,(slot,values) in enumerate(by_target.items())]
    plan['status'] = 'partial' if unmapped else 'draft'
    return plan


__all__ = ['parse','LABELS','consume','Parser','legacy_plan']
