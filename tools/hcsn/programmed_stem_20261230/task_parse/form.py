"""Compile DENY_ALL suggestions to an ordered list of local task_memory inputs."""
from calendar import monthrange
import re
from . import parse, LABELS
from .rules import MONTH, NUMBER, QUOTES
from task_memory.memory import (MAX_TTL, MAX_COUNTER, MAX_REVISIONS, integer, label)


def extra_review(task,text,slots):
    # Post-freeze development guard. Never changes the baseline extractor.
    flags = set()
    if not slots:
        return flags
    plain = QUOTES.sub(' ',text) if type(text) is str else ''
    if task=='BookRestaurant' and 'party_size' in slots:
        if (re.search(r'\b(?:hundred|thousand|million|plus|except|minus|not)\b|[+]',plain,re.I)
                or re.search(rf'\b(?:and|with|or)\s+{NUMBER}\s+(?:people|adults?|kids?|children|guests?)\b',plain,re.I)
                or re.search(r'\b(?:adults?|children|kids?)\s+(?:and|with|or)\b',plain,re.I)):
            flags.add('party_size')
    if 'time' in slots:
        m = re.search(rf'\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)?\s+({MONTH})(?:[, ]+([0-9]{{4}}))?',slots['time'],re.I)
        if m:
            month = 'jan feb mar apr may jun jul aug sep oct nov dec'.split().index(m[2][:3].lower())+1
            if not 1<=int(m[1])<=monthrange(int(m[3] or '2000'),month)[1]:
                flags.add('time')
    return flags


def plan(task,text,*,device,session,request,rev,ttl):
    """Prepare insert-only events for an explicit scope. No reads, writes, or live calls."""
    parsed = parse(task,text)
    result = dict(parsed,events=[],status='review')
    flags = extra_review(task,text,parsed['slots'])
    if flags:
        result['review'] = [s for s in LABELS[task] if s in flags or s in parsed['review']]
        result['slots'] = {k:v for k,v in parsed['slots'].items() if k not in flags}
        result['spans'] = [r for r in parsed['spans'] if r['slot'] not in flags]
    rows = result['spans']
    if result['review'] or not rows:
        return result
    if not (label(device) and label(session) and integer(request,1,MAX_COUNTER-len(rows)+1)
            and integer(rev,1,MAX_REVISIONS-len(rows)) and integer(ttl,1,MAX_TTL)):
        result['status'] = 'bad_header'
        return result
    result['events'] = [
        dict(op='put',device=device,session=session,request=request+i,rev=rev+i,task=task,
             slot=span['slot'],value=span['value'],ttl=ttl)
        for i,span in enumerate(rows)]
    result['status'] = 'draft'
    return result
