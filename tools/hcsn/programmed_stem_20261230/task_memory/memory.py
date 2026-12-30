"""Append-only local revisions, typed slot addresses and sparse Q24 columns."""
from dataclasses import dataclass, field
from pathlib import Path
import re
import sys
from types import MappingProxyType

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from intent.weights import TASKS

SLOTS = MappingProxyType({
    'AddToPlaylist': ('playlist','title','artist','album'),
    'BookRestaurant': ('restaurant','city','location','time','party_size','cuisine'),
    'GetWeather': ('city','location','time','condition'),
    'PlayMusic': ('title','artist','album','playlist','genre','service'),
    'RateBook': ('title','rating','scale'),
    'SearchCreativeWork': ('title','creator','work_type'),
    'SearchScreeningEvent': ('title','cinema','city','location','time')
})
if tuple(SLOTS)!=TASKS:
    raise RuntimeError('task taxonomy changed')
ADDRESSES = tuple((task,slot) for task in TASKS for slot in SLOTS[task])
COLUMN = MappingProxyType({pair:i for i,pair in enumerate(ADDRESSES)})
Q = 1<<24
WIDTH = 96
MAX_COUNTER = (1<<31)-1
MAX_TTL = 86400
MAX_BRANCHES = 16
MAX_REVISIONS = 256
ID = re.compile('[A-Za-z][A-Za-z0-9_-]{0,23}')
HEADER = frozenset(('op','device','session','request','rev'))
FIELDS = {
    'open':(), 'fork':('child_device','child_session'), 'restore':('source_rev',),
    'recall':('task',), 'read':('task','slot'), 'withdraw':('task','slot'),
    'put':('task','slot','value','ttl'),
    'replace':('task','slot','expected','value','ttl'),
}


def integer(x,lo=0,hi=MAX_COUNTER):
    return type(x) is int and lo<=x<=hi


def label(x):
    return type(x) is str and ID.fullmatch(x) is not None


def text_ok(x):
    if type(x) is not str or len(x)>WIDTH:
        return False
    try:
        return 1<=len(x.encode('utf-8'))<=WIDTH
    except UnicodeEncodeError:
        return False


def reply(status,**fields):
    return dict(status=status,authority='DENY_ALL',executed=False,**fields)


class Sparse:
    """Column j stores [n, b_1, ..., b_n, 0, ...] multiplied by 2^24."""
    @staticmethod
    def key(task,slot):
        return COLUMN[(task,slot)]

    @staticmethod
    def encode(value):
        b = value.encode('utf-8')
        return tuple(v*Q for v in bytes([len(b)])+b.ljust(WIDTH,b'\0'))

    @staticmethod
    def decode(weights):
        # The sparse one-hot query has only one nonzero coordinate q_j = Q.
        # All other columns contribute zero, even if they store the same name.
        qj = Q
        output = tuple((weight*qj)//Q for weight in weights)
        if len(output)!=WIDTH+1 or any(w%Q or not 0<=w<=255*Q for w in output):
            raise ArithmeticError('noncanonical column')
        data = bytes(w//Q for w in output)
        n = data[0]
        if not 1<=n<=WIDTH or any(data[n+1:]):
            raise ArithmeticError('invalid length or padding')
        return data[1:1+n].decode('utf-8')


class Plain:
    """Same event checks, ordinary string values and (task,slot) dictionary keys."""
    @staticmethod
    def key(task,slot):
        return task,slot

    @staticmethod
    def encode(value):
        return value

    @staticmethod
    def decode(value):
        return value


@dataclass(frozen=True)
class Cell:
    payload: object
    born: int
    expires: int


@dataclass
class Scope:
    snapshots: list
    last_request: int
    withdrawn: dict = field(default_factory=dict)

    @property
    def rev(self):
        return len(self.snapshots)

    def live(self,now,rev):
        return {k:c for k,c in self.snapshots[rev-1].items()
                if c.expires>now and c.born>self.withdrawn.get(k,0)}

    def record(self,next_state):
        self.snapshots.append(MappingProxyType(next_state))

    @classmethod
    def child(cls,state,request=0):
        # Rebase birth revisions. Cells and their payloads are immutable.
        return cls([MappingProxyType({k:Cell(c.payload,1,c.expires)
                                     for k,c in state.items()})],request)


class Memory:
    """Single ordered offline stream with a trusted monotone clock argument."""
    def __init__(self,mode='weights'):
        self._codec = {'weights':Sparse,'dict':Plain}[mode]
        self._scopes = {}
        self._now = 0

    def apply(self,event,*,now):
        if not integer(now) or now<self._now:
            return reply('bad_clock')
        self._now = now
        if (type(event) is not dict or not HEADER.issubset(event)
                or any(type(k) is not str for k in event)
                or not label(event['device']) or not label(event['session'])
                or not integer(event['request'],1) or not integer(event['rev'])):
            return reply('bad_header')
        key = event['device'],event['session']
        branch = self._scopes.get(key)
        request,op = event['request'],event['op']
        if branch is not None:
            if request<=branch.last_request:
                return reply('old_request')
            # A fresh well-formed header burns its ID even if the body is denied.
            branch.last_request = request
        if type(op) is not str or op not in FIELDS or set(event)!=HEADER.union(FIELDS[op]):
            return reply('bad_shape')
        if op=='open':
            if branch is not None:
                return reply('exists')
            if event['rev']!=0:
                return reply('stale_revision')
            if len(self._scopes)>=MAX_BRANCHES:
                return reply('branch_limit')
            self._scopes[key] = Scope.child({},request)
            return reply('opened',rev=1)
        if branch is None:
            return reply('unknown_scope')
        if event['rev']!=branch.rev:
            return reply('stale_revision')
        current = branch.live(now,branch.rev)
        if op=='fork':
            child = event['child_device'],event['child_session']
            if not all(map(label,child)):
                return reply('bad_child')
            if child in self._scopes:
                return reply('exists')
            if len(self._scopes)>=MAX_BRANCHES:
                return reply('branch_limit')
            self._scopes[child] = Scope.child(current)
            return reply('forked',rev=branch.rev,child_rev=1)
        if op=='restore':
            src = event['source_rev']
            if not integer(src,1,branch.rev-1):
                return reply('bad_source')
            if branch.rev>=MAX_REVISIONS:
                return reply('revision_limit')
            branch.record(branch.live(now,src))
            return reply('restored',rev=branch.rev)
        task = event['task']
        if type(task) is not str or task not in SLOTS:
            return reply('bad_task')
        if op=='recall':
            slots = {}
            for slot in SLOTS[task]:
                cell = current.get(self._codec.key(task,slot))
                if cell is not None:
                    slots[slot] = self._codec.decode(cell.payload)
            return reply('recalled',rev=branch.rev,slots=slots)
        slot = event['slot']
        if type(slot) is not str or slot not in SLOTS[task]:
            return reply('bad_slot')
        address = self._codec.key(task,slot)
        cell = current.get(address)
        if op=='read':
            if cell is None:
                return reply('missing',rev=branch.rev)
            return reply('found',rev=branch.rev,value=self._codec.decode(cell.payload),
                         expires=cell.expires)
        if branch.rev>=MAX_REVISIONS:
            return reply('revision_limit')
        if op=='withdraw':
            # A withdrawal also covers older snapshots when no value is live.
            branch.withdrawn[address] = branch.rev+1
            current.pop(address,None)
            branch.record(current)
            return reply('withdrawn',rev=branch.rev)
        if not text_ok(event['value']) or not integer(event['ttl'],1,MAX_TTL):
            return reply('bad_value')
        if event['ttl']>MAX_COUNTER-now:
            return reply('bad_expiry')
        if op=='put' and cell is not None:
            return reply('conflict')
        if op=='replace':
            if not text_ok(event['expected']):
                return reply('bad_expected')
            if cell is None or event['expected']!=self._codec.decode(cell.payload):
                return reply('conflict')
        expiry = now+event['ttl']
        current[address] = Cell(self._codec.encode(event['value']),branch.rev+1,expiry)
        branch.record(current)
        return reply('stored',rev=branch.rev,expires=expiry)
