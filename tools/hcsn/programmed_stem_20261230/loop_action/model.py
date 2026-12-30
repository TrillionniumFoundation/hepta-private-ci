"""Direct contextual edge scores. Selection and pointer walks are neural."""
from collections import defaultdict
from functools import lru_cache
from types import MappingProxyType
import re
from bilingual_slots import TASKS
from bilingual_slots.parser import QUOTE, IDENTIFIER
from clock_spans import Sensor
from clock_spans import patterns as p
from clock_spans.sensor import Hit, mask
from loop_field import Network
from loop_field.bridge import as_spans
from .weights import load

W = MappingProxyType(load())
LEXER = Sensor()
PRIMITIVE = ('clock','bare_hour','spoken_clock')
DATE = ('calendar_date','spoken_date','numeric_date','day_number')
PUNCTUATION = re.compile(r'[, ]{0,3}')
JOIN = re.compile(r' *(?:(?P<and>and|及|和|与|與)|(?P<to>to|through|till|until|到|至|-)) *')
BEGIN = re.compile(r'(?:\bbetween |介于|介於|在|时段为|区间为)$')
END = re.compile(r'^(?:之[间間]|[期之]内)')
NTH_WEEK = (
    p.english(rf"(?:first|second|third|fourth|fifth|last|[1-5](?:st|nd|rd|th)) {p.DOW} (?:of|in) (?:{p.MTH}|(?:this|next|last) month)"),
    re.compile(rf'(?:(?:{p.ZH_YEAR})?{p.ZH_MONTH}|(?:本|上|下|这)个?月)(?:的)?(?:第[一二三四五1-5]|最后一)个?{p.ZH_DOW}'),
)


def address(h):
    return (h.left,h.right,h.slot)


def contains(outer,h):
    return (outer.slot == h.slot and outer.left <= h.left and h.right <= outer.right
            and (outer.left != h.left or outer.right != h.right))


def lexical_edges(task,text):
    if type(task) is not str or task not in TASKS or type(text) is not str:
        return '',[],[]
    if not 1 <= len(text) <= 1024 or not text.strip() or not text.isprintable():
        return '',[],[]
    folded,positions = p.fold(text)
    return folded,positions,LEXER._hits(task,folded)


def candidates(task,text,stage='full'):
    if stage not in ('prior','tie','grammar','full'):
        raise ValueError('variant')
    s,positions,raw = lexical_edges(task,text)
    if not s or stage=='prior':
        return len(s),raw,positions
    indexed = {address(h):h for h in raw}
    starts = defaultdict(list)
    for h in raw:
        starts[h.left].append(h)
    blocked = mask(len(s),s,(QUOTE,IDENTIFIER,p.RECURRENT_LIST))
    def protected(a,b):
        return blocked[b]!=blocked[a] or bool(p.RECURRENT.search(s[max(0,a-32):a]))
    def put(h):
        key = address(h)
        if key not in indexed or h.weight>indexed[key].weight:
            indexed[key] = h

    # Weekday suffixes sometimes share a unit with the preceding duration.
    if stage in ('tie','full'):
        periods = [h for h in raw if h.row=='period']
        for h in raw:
            if h.row not in ('weekday','calendar_unit'):
                continue
            if any(q.left < h.left < q.right < h.right for q in periods):
                gain = W['weekday_on_period' if h.row=='weekday' else 'weekend_on_period']
                put(Hit(h.left,h.right,h.slot,min(16,h.weight+gain),h.row))
    if stage=='tie':
        return len(s),sorted(indexed.values()),positions

    # Propose all compatible adjacent constituents. No choice of a global path here.
    scopes, separate = [],set()
    for q in NTH_WEEK:
        for m in q.finditer(s):
            if not protected(*m.span()):
                group = Hit(*m.span(),'date',W['calendar_position'],'calendar_position')
                scopes.append(group)
                put(group)
    for h in raw:
        if h.slot=='date' and h.row in DATE+('weekday',):
            for k in range(h.right,min(h.right+4,len(s))):
                if not PUNCTUATION.fullmatch(s[h.right:k]):
                    break
                for z in starts[k]:
                    coherent = ((h.row=='weekday' and z.row in DATE) or
                                (h.row in DATE and z.row=='weekday'))
                    if not coherent or protected(h.left,z.right):
                        continue
                    # A month alone plus an adjacent weekday need not identify a day.
                    if any(e.row=='calendar_date' and s[e.left:e.right].endswith(('年','月','份'))
                           for e in (h,z)):
                        continue
                    combined = Hit(h.left,z.right,'date',W['cluster_date'],'cluster_date')
                    put(combined)
                    scopes.append(combined)
        if h.row not in PRIMITIVE:
            continue
        j = JOIN.match(s,h.right)
        if not j:
            continue
        for z in starts[j.end()]:
            if z.row not in PRIMITIVE or protected(h.left,z.right):
                continue
            link = j['and'] is not None
            context = bool(BEGIN.search(s[max(0,h.left-32):h.left])
                           or END.match(s[z.right:z.right+6]))
            score = W['range_conjunction' if link else 'range_direct']
            if stage=='full' and link and context:
                score += W['range_context']
            group = Hit(h.left,z.right,'time',min(16,score),'bounded_range')
            put(group)
            if context or not link:
                scopes.append(group)
            else:
                separate.update((address(h),address(z)))

    edited = []
    for h in indexed.values():
        weight = h.weight
        if stage=='full':
            if address(h) in separate:
                weight = max(weight,W['distinct_clock_floor'])
            if any(contains(q,h) for q in scopes):
                weight = min(weight,W[h.slot+'_child_cap'])
        edited.append(Hit(h.left,h.right,h.slot,weight,h.row))
    return len(s),sorted(edited),positions


@lru_cache(maxsize=1)
def default():
    return Network()


def extract(task,text):
    n,hits,pos = candidates(task,text)
    return as_spans(text,pos,default().decode(n,hits))
