"""Frozen surface-form extraction. All accepted values are exact source substrings."""
from dataclasses import dataclass
import re
from .weights import LABELS, load
from .rules import candidates


@dataclass(frozen=True)
class Hit:
    slot: str
    start: int
    end: int
    score: int


def intersects(a,b):
    return a.start<b.end and b.start<a.end


def time_chain(text,hits):
    # A single contiguous temporal phrase can combine a day and a clock point.
    # Two different days or clocks at the same address are never silently fused.
    rows = sorted(hits,key=lambda h:(h.start,-h.end))
    day = r"(?i)\b(?:mon\w*|tue\w*|wed\w*|thu\w*|fri\w*|sat\w*|sun\w*|today|yesterday|tomorrow|tonight)\b"
    def kind(h):
        s = text[h.start:h.end]
        if re.search(day,s) or re.search(r'\d[-/]\d|\d(?:st|nd|rd|th)\b|\b(?:weekend|week|year|month)\b',s,re.I):
            return 'day'
        if re.search(r'\b(?:morning|noon|afternoon|evening|night|midnight|dusk|dawn)\b',s,re.I):
            return 'part'
        if re.search(r'\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)',s,re.I):
            return 'day'
        return 'clock'
    if len({kind(h) for h in rows})!=len(rows):
        return None
    if not all(re.fullmatch(r'\s*,?\s*(?:(?:at|on|around|by|in the|this)\s+)?',
                            text[a.end:b.start],re.I) for a,b in zip(rows,rows[1:])):
        return None
    return Hit('time',rows[0].start,rows[-1].end,min(h.score for h in rows))


class Parser:
    def __init__(self,edits=None):
        model = load()
        changes = {} if edits is None else edits
        rows = model['integer_scores']
        if type(changes) is not dict or any(
                name not in rows or type(w) is not int or not 0<=w<=16 for name,w in changes.items()):
            raise ValueError('invalid rule edit')
        self._weights = {}
        for name,row in rows.items():
            i = row.index(max(row))
            self._weights[name] = model['labels'][i],changes.get(name,row[i])
        self._threshold,self._gap = model['threshold'],model['min_gap']

    def parse(self,task,text):
        valid = type(task) is str and task in LABELS and type(text) is str and 0<len(text)<=4096
        result = dict(task=task if valid else None,slots={},spans=[],review=[],authority='DENY_ALL',executed=False)
        if not valid or not text.strip():
            return result
        try:
            text.encode('utf-8')
        except UnicodeEncodeError:
            result['task'] = None
            return result
        evidence = {}
        review = set()
        def emit(rule,a,b):
            slot,weight = self._weights[rule]
            if slot not in LABELS[task] or not weight:
                return
            while a<b and text[a].isspace():
                a+=1
            while a<b and text[b-1].isspace():
                b-=1
            if a==b or len(text[a:b].encode('utf-8'))>96:
                review.add(slot)
                return
            evidence[slot,a,b] = max(evidence.get((slot,a,b),0),weight)
        candidates(task,text,emit,review)
        resolved = {}
        for slot in LABELS[task]:
            hits = [Hit(s,a,b,w) for (s,a,b),w in evidence.items() if s==slot]
            if not hits:
                continue
            chosen = []
            for h in sorted(hits,key=lambda r:(-r.score,r.start,-r.end)):
                if not any(intersects(h,k) or text[h.start:h.end]==text[k.start:k.end] for k in chosen):
                    chosen.append(h)
            pick = chosen[0] if len(chosen)==1 else time_chain(text,chosen) if slot=='time' else None
            if pick is None or pick.score<self._threshold or len(text[pick.start:pick.end].encode('utf-8'))>96:
                review.add(slot)
            else:
                resolved[slot] = pick
        for a,h in resolved.items():
            for b,k in resolved.items():
                if a!=b and intersects(h,k) and h.score-k.score<self._gap:
                    review.add(a)
        result['review'] = [slot for slot in LABELS[task] if slot in review]
        for slot,h in sorted(resolved.items(),key=lambda p:p[1].start):
            if slot not in review:
                value = text[h.start:h.end]
                result['slots'][slot] = value
                result['spans'].append(dict(slot=slot,start=h.start,end=h.end,value=value))
        return result


_DEFAULT = Parser()


def parse(task,text):
    return _DEFAULT.parse(task,text)


__all__ = ['LABELS','Parser','parse']
