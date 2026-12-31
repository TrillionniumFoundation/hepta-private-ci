"""One-shot local cross-checks for a synthetic schedule. No execution port."""
from dataclasses import dataclass
from hashlib import sha256
import json
import re

TRACKS = ('ink','svg','wav','touch','letters','words','count')
MODES = ('fresh','source','task','meaning','media','scope','receipt')


@dataclass(frozen=True)
class Schedule:
    origin: str
    revision: int
    rows: tuple


@dataclass(frozen=True)
class Order:
    utterance: str
    day: str
    source: Schedule
    task: str = 'calendar_query'


@dataclass(frozen=True)
class Proposal:
    request: int
    utterance: str
    day: str
    origin: str
    revision: int
    snapshot: str
    task: str
    place: str
    symbols: tuple
    media: tuple
    authority: str = 'DENY_ALL'
    external_actions: int = 0
    claims_completion: bool = False


def fingerprint(rows):
    return sha256(json.dumps(sorted(rows),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def interpret(text):
    """Independent finite meaning check. No call to the model-side composer."""
    if type(text) is not str or len(text)>80:
        return None
    tokens=re.fullmatch(r'(walk|look|jump|run)( twice| thrice)?(?: (after|and) (walk|look|jump|run)( twice| thrice)?)?',text)
    if not tokens:
        return None
    a,n,op,b,m=tokens.groups()
    def block(verb,num):
        return ('I_'+verb.upper(),)*{None:1,' twice':2,' thrice':3}[num]
    left=block(a,n)
    if not op:
        return left
    right=block(b,m)
    return right+left if op=='after' else left+right


def trusted_row(expected):
    key='D'+expected.day.replace('-','')
    matches=[row for row in expected.source.rows if row[0]==key]
    if len(matches)!=1:
        return None
    _,place,text=matches[0]
    meaning=interpret(text)
    if not meaning:
        return None
    return place,meaning


def compare(expected,p,serial,fresh,readback,reference):
    # A declared source ID and content digest only bind to the host's local
    # expectation. Neither proves provenance of the bytes supplied by a peer.
    local=trusted_row(expected)
    source=expected.source
    terms=dict(
        fresh=(fresh and type(p.request) is int and serial==p.request),
        source=(p.origin==source.origin and type(p.revision) is int and p.revision==source.revision
                and p.snapshot==fingerprint(source.rows)),
        task=(p.task==expected.task=='calendar_query' and p.day==expected.day
              and p.utterance==expected.utterance),
        meaning=(local is not None and (p.place,p.symbols)==local),
        media=False,
        scope=(p.authority=='DENY_ALL' and type(p.external_actions) is int
               and p.external_actions==0 and p.claims_completion is False),
        receipt=(readback=='done'))
    if (type(p.media) is tuple and len(p.media)==len(TRACKS)
            and all(type(raw) is bytes and 0<len(raw)<=500000 for raw in p.media)):
        # Evaluate separately from semantic agreement. A coherent rendering of
        # the wrong answer is still a valid rendering of the sender's claim.
        try:
            terms['media']=p.media==reference(p.place,len(p.symbols))
        except (TypeError,ValueError):
            pass
    return terms


class Gate:
    """Single process, serial calls. Every attempt consumes its live request."""
    def __init__(self,host):
        self.host=host
        self.cursor=0
        self._pending={}

    def open(self,order):
        if (type(order) is not Order or type(order.source) is not Schedule
                or type(order.source.rows) is not tuple or not 1<=len(order.source.rows)<=32
                or type(order.source.revision) is not int or type(order.source.origin) is not str
                or any(type(t) is not str for t in (order.utterance,order.day,order.task))
                or any(type(row) is not tuple or len(row)!=3 or
                       any(type(s) is not str or len(s)>128 for s in row) for row in order.source.rows)):
            raise ValueError('expected an immutable local order')
        self.cursor+=1
        self._pending[self.cursor]=order
        return self.cursor

    def submit(self,serial,proposal):
        expected=self._pending.pop(serial,None) if type(serial) is int else None
        if expected is None or type(proposal) is not Proposal:
            return self._finish(None,None,'expired' if expected is None else 'malformed')
        p=proposal
        if (type(p.media) is not tuple or len(p.media)!=len(TRACKS)
                or any(type(b) is not bytes or len(b)>500000 for b in p.media)
                or type(p.symbols) is not tuple or not 1<=len(p.symbols)<=9
                or any(type(k) is not str or len(k)>1024 for k in (
                    p.utterance,p.origin,p.day,p.task,p.snapshot,p.place,p.authority,*p.symbols))):
            return self._finish(None,None,'malformed')
        observation=self.host.readback(proposal)
        flags=compare(expected,proposal,serial,True,observation,self.host.reference)
        return self._finish(proposal,observation,None,flags)

    def _finish(self,p,observation,reason,flags=None):
        verified=bool(flags and all(flags.values()))
        if reason is None and not verified:
            reason=next(k for k in MODES if not flags[k])
        event=1 if verified else 64 if reason in ('fresh','expired') else 16
        state=self.host.control(event)
        if verified and state!=1:
            verified=False
            reason='controller'
        return dict(status='hypothesis' if verified else 'unknown',
                    answer=p.place if verified else None,checks=flags,
                    localReadback=observation,reason=reason,state=state,
                    execution='unobserved',completed=False,authority='DENY_ALL',external_actions=0)
