"""Closed in-process transition model. No calendar adapter, scheduler, persistence or device hooks."""
from dataclasses import dataclass,asdict
from .parser import parse,response
from .temporal import instant,zone

LIMIT = 64
HISTORY = 32


@dataclass(frozen=True)
class Entry:
    id: str
    object: str
    title: str|None
    start_utc: str
    end_utc: str|None
    timezone: str


def match(row,filters):
    if row.object!=filters['object']:
        return False
    if any(k in filters and filters[k]!=getattr(row,k) for k in ('id','title','start_utc')):
        return False
    if 'date' in filters or 'time' in filters:
        local = instant(row.start_utc).astimezone(zone(filters['timezone']))
        if 'date' in filters and local.date().isoformat()!=filters['date']:
            return False
        if 'time' in filters and local.strftime('%H:%M')!=filters['time'][:5]:
            return False
    return True


def overlap(row,slots):
    if row.object!=slots['object']:
        return False
    if row.object=='alarm':
        return row.start_utc==slots['start_utc']
    # Normalized UTC timestamps have equal widths and support lexical ordering.
    return row.start_utc<slots['end_utc'] and slots['start_utc']<row.end_utc


class Sandbox:
    """An explicit test double. Reparse every command rather than accepting mutable drafts."""
    def __init__(self):
        self._rows = ()
        self._history = ()
        self._rev = self._request = self._serial = 0

    def report(self,status,**fields):
        return response(status,rev=self._rev,sandbox=True,**fields)

    def snapshot(self):
        return self.report('snapshot',records=[asdict(row) for row in self._rows])

    def _check(self,request,rev):
        if not (type(request) is int and 1<=request<2**53 and type(rev) is int and rev>=0):
            return self.report('invalid_header')
        if request<=self._request:
            return self.report('old_request')
        self._request = request
        if rev!=self._rev:
            return self.report('stale_revision')
        return None

    def _replace(self,rows):
        self._history = (*self._history,self._rows)[-HISTORY:]
        self._rows = tuple(rows)
        self._rev+=1

    def undo(self,*,request,rev):
        error = self._check(request,rev)
        if error:
            return error
        if not self._history:
            return self.report('no_history')
        self._rows,self._history = self._history[-1],self._history[:-1]
        self._rev+=1
        return self.report('undone')

    def step(self,task,text,*,request,rev,now=None,timezone=None):
        error = self._check(request,rev)
        if error:
            return error
        parsed = parse(task,text,now=now,timezone=timezone)
        if parsed['status']!='draft':
            return self.report(parsed['status'],review=parsed['review'],veto=parsed['veto'])
        slots = parsed['draft']
        if slots['action']=='set':
            if len(self._rows)>=LIMIT or self._serial>=9999999:
                return self.report('capacity')
            if any(overlap(row,slots) for row in self._rows):
                return self.report('conflict')
            self._serial+=1
            key = slots['object'][0].upper()+str(self._serial)
            row = Entry(key,slots['object'],slots.get('title'),slots['start_utc'],slots.get('end_utc'),slots['timezone'])
            self._replace((*self._rows,row))
            return self.report('simulated_add',record=asdict(row))
        matches = tuple(row for row in self._rows if match(row,slots))
        if slots['action']=='query':
            return self.report('simulated_query',records=[asdict(row) for row in matches])
        if len(matches)!=1:
            return self.report('not_found' if not matches else 'ambiguous_target')
        self._replace(row for row in self._rows if row.id!=matches[0].id)
        return self.report('simulated_remove',id=matches[0].id)
