"""Offline multi-value slot storage. No raw request text is accepted by this state machine."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from slot_expansion import LABELS
from slot_expansion.field import ADDRESSES, INDEX, CAPACITY
from task_memory.memory import (Sparse, label, integer, text_ok, MAX_COUNTER, MAX_TTL, MAX_BRANCHES)

HISTORY = 32
PLURAL = frozenset({
    ('AddToPlaylist','artist'),('AddToPlaylist','entity_name'),
    ('PlayMusic','artist'),('PlayMusic','album'),('PlayMusic','track'),('PlayMusic','playlist'),
    ('SearchCreativeWork','object_name'),('SearchScreeningEvent','movie_name'),
})
BASE = frozenset(('role','device','session','op','request','rev'))
SHAPES = {
    'open':(), 'recall':('task',), 'withdraw':('task','slot'),
    'put':('task','slots','plural','ttl'), 'replace':('task','slots','expected','plural','ttl'),
    'restore':('source_rev',), 'fork':('child_role','child_device','child_session'),
    'clear':(),
}


def reply(status,**fields):
    return dict(status=status,authority='DENY_ALL',executed=False,**fields)


def scope(role,device,session):
    # The ASCII grammar forbids leading NULs, so this encoding is injective.
    if not all(label(s) for s in (role,device,session)):
        return None
    return tuple(int.from_bytes(s.encode('ascii'),'big') for s in (role,device,session))


def pack(mode,value):
    return Sparse.encode(value) if mode==1 else tuple(map(ord,value))


def unpack(mode,value):
    return Sparse.decode(value) if mode==1 else ''.join(map(chr,value))


def canonical_values(task,slots):
    return (type(slots) is dict and 1<=len(slots)<=len(LABELS[task]) and
            all(type(k) is str and k in LABELS[task] and type(v) is list and 1<=len(v)<=CAPACITY
                and all(text_ok(s) for s in v) and len(v)==len(set(v)) for k,v in slots.items()))


def prune(history,*,now=0,remove=None):
    # Create new mappings instead of mutating a snapshot inherited by a child.
    return {rev:{k:cell for k,cell in state.items() if k!=remove and cell[0]>now}
            for rev,state in history.items()}


class Memory:
    """Long-lived instance data: exact int, tuple and dict objects only."""
    __slots__ = ('_now','_mode','_scopes')

    def __init__(self,mode='weights'):
        self._now = 0
        self._mode = {'weights':1,'dict':0}[mode]
        self._scopes = {}

    def audit(self):
        # Traverse all instance fields, all mapping keys and values, and all tuple items.
        # No repr(), user-defined conversion hook, object serialization, or raw data in report.
        counts = [0,0,0]
        def visit(obj):
            if type(obj) is int:
                counts[0]+=1
            elif type(obj) is dict:
                counts[1]+=1
                for k,v in obj.items():
                    visit(k)
                    visit(v)
            elif type(obj) is tuple:
                counts[2]+=1
                for v in obj:
                    visit(v)
            else:
                raise ValueError('non-numeric retained payload')
        for attr in Memory.__slots__:
            visit(getattr(self,attr))
        cells = sum(len(state) for _,history in self._scopes.values() for state in history.values())
        return reply('numeric_only',int_nodes=counts[0],dict_nodes=counts[1],
                     tuple_nodes=counts[2],historical_cells=cells,retained_text_nodes=0)

    def apply(self,event,*,now):
        if not integer(now) or now<self._now:
            return reply('bad_clock')
        if now>self._now:
            self._scopes = {k:(req,prune(history,now=now))
                            for k,(req,history) in self._scopes.items()}
            self._now = now
        if (type(event) is not dict or any(type(k) is not str for k in event)
                or not BASE.issubset(event) or not integer(event['request'],1)
                or not integer(event['rev'])):
            return reply('bad_header')
        key = scope(event['role'],event['device'],event['session'])
        if key is None:
            return reply('bad_scope')
        request,op = event['request'],event['op']
        branch = self._scopes.get(key)
        if branch is not None:
            prior,history = branch
            if request<=prior:
                return reply('old_request')
            self._scopes[key] = request,history
        if type(op) is not str or op not in SHAPES or set(event)!=BASE.union(SHAPES[op]):
            return reply('bad_shape')
        if op=='open':
            if branch is not None:
                return reply('exists')
            if event['rev']!=0:
                return reply('stale_revision')
            if len(self._scopes)>=MAX_BRANCHES:
                return reply('branch_limit')
            self._scopes[key] = request,{1:{}}
            return reply('opened',rev=1)
        if branch is None:
            return reply('unknown_scope')
        rev = max(history)
        if event['rev']!=rev:
            return reply('stale_revision')
        state = history[rev]
        if op=='fork':
            child = scope(event['child_role'],event['child_device'],event['child_session'])
            if child is None or key[0]!=child[0]:
                return reply('bad_child')
            if child in self._scopes:
                return reply('exists')
            if len(self._scopes)>=MAX_BRANCHES:
                return reply('branch_limit')
            self._scopes[child] = 0,{1:state.copy()}
            return reply('forked',rev=rev,child_rev=1)
        if op=='recall':
            task = event['task']
            if type(task) is not str or task not in LABELS:
                return reply('bad_task')
            slots = {}
            for address,(_,payload) in sorted(state.items()):
                name,slot = ADDRESSES[address]
                if name==task:
                    slots[slot] = [unpack(self._mode,row) for row in payload]
            return reply('recalled',rev=rev,slots=slots)
        if rev>=MAX_COUNTER:
            return reply('revision_limit')
        if op=='clear':
            self._scopes[key] = request,{rev+1:{}}
            return reply('cleared',rev=rev+1)
        if op=='restore':
            source = event['source_rev']
            if not integer(source,1,rev-1) or source not in history:
                return reply('bad_source')
            next_state,status = history[source].copy(),'restored'
        else:
            task = event['task']
            if type(task) is not str or task not in LABELS:
                return reply('bad_task')
            if op=='withdraw':
                slot = event['slot']
                if type(slot) is not str or slot not in LABELS[task]:
                    return reply('bad_slot')
                history = prune(history,remove=INDEX[task,slot])
                next_state,status = history[rev].copy(),'withdrawn'
            else:
                slots,plural,ttl = event['slots'],event['plural'],event['ttl']
                if not canonical_values(task,slots):
                    return reply('bad_values')
                if not integer(ttl,1,MAX_TTL) or now+ttl>MAX_COUNTER:
                    return reply('bad_ttl')
                repeats = {k for k,v in slots.items() if len(v)>1}
                if (type(plural) is not list or not all(type(k) is str for k in plural)
                        or len(plural)!=len(set(plural)) or set(plural)!=repeats
                        or not all((task,k) in PLURAL for k in repeats)):
                    return reply('ambiguous')
                if op=='replace':
                    expected = event['expected']
                    if not canonical_values(task,expected) or set(expected)!=set(slots):
                        return reply('bad_expected')
                # No storage changes before the entire batch passes its preconditions.
                for slot in slots:
                    current = state.get(INDEX[task,slot])
                    if op=='put':
                        if current is not None:
                            return reply('conflict')
                    elif current is None or current[1]!=tuple(pack(self._mode,x) for x in expected[slot]):
                        return reply('conflict')
                next_state = state.copy()
                for slot,values in slots.items():
                    next_state[INDEX[task,slot]] = now+ttl,tuple(pack(self._mode,v) for v in values)
                status = 'stored'
        history = dict(history)
        history[rev+1] = next_state
        if len(history)>HISTORY:
            del history[min(history)]
        self._scopes[key] = request,history
        return reply(status,rev=rev+1)
