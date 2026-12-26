"""Canonical same-envelope storage comparisons for a local, trusted in-memory fixture."""
from collections import defaultdict
import json
import zlib

from prefix import encoded
from stream_owner import require
from . import records as x

SCOPES = ("missing","known","conflict")
MAX = x.s.MAX_SLOTS
LIMIT = 2**20


def digits(values,base):
    out = 0
    for v in values:
        require(x.s.number(v,base),"digit")
        out = out*base+v
    return out


def expand(packed,base):
    require(type(packed) is int and packed>=0,"packed number")
    values = []
    for _ in range(x.N):
        packed,v = divmod(packed,base)
        values.append(v)
    require(packed==0,"fixed width")
    return tuple(reversed(values))


def row_data(row,summary):
    if summary:
        return [row.state,row.target_class,digits((v+MAX for v in row.net),MAX+2),
                digits(row.size,MAX+1),row.exact,row.relation]
    obs = row.context.observed
    require(obs.roster==tuple(range(len(obs.roster))),"integer list")
    key = x.codec.INDEX[row.context.state(x.r.batch.options(obs)[0])]
    return [key,SCOPES.index(obs.scope),len(obs.roster),sorted(obs.past),obs.references,sorted(row.target)]


def restore(task,fields,summary):
    key,a,b,c,d,e = fields
    require(x.s.number(key,len(x.codec.KEYS)) and key>=len(x.codec.COARSE),"fine state")
    if summary:
        require(x.s.number(a,3) and x.s.number(d,1<<x.N) and x.s.number(e,1<<(2*len(x.PAIRS))),
                "score dimensions")
        net = tuple(v-MAX for v in expand(b,MAX+2))
        return x.Fact(task,key,a,net,expand(c,MAX+1),d,e)
    require(x.s.number(a,len(SCOPES)) and x.s.number(b,MAX+1),"scope")
    obs = x.s.View(b,tuple(c),tuple(d),SCOPES[a]).observer()
    coarse,event,last,user = x.codec.KEYS[key].split(".")
    require(coarse==x.r.batch.options(obs)[0],"coarse state")
    return x.r.Turn(task,x.r.Context(obs,event,last,user=="1"),frozenset(e))


def serialize(local,summary,deduplicate):
    ids,table,groups = {},[],[]
    for name,trials in sorted(local.items()):
        rows = []
        for trial in trials:
            task = trial[0].task
            payload = []
            for turn in trial:
                require(turn.task==task,"trial task")
                fields = row_data(turn,summary)
                if deduplicate:
                    k = encoded(fields)
                    if k not in ids:
                        ids[k] = len(table)
                        table.append(fields)
                    payload.append(ids[k])
                else:
                    payload.append(fields)
            rows.append([task,payload])
        groups.append([x.l.SOURCES.index(name),rows])
    return encoded([1,int(summary),int(deduplicate),table,groups])


def restore_local(blob,summary,deduplicate):
    require(type(blob) is bytes and len(blob)<=LIMIT,"local data")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(blob,LIMIT+1)
    require(decoder.eof and not decoder.unused_data and len(raw)<=LIMIT,"local size")
    v,b,c,table,groups = json.loads(raw)
    require((v,b,c)==(1,int(summary),int(deduplicate)),"format")
    local,reused = defaultdict(list),{}
    for index,trials in groups:
        require(x.s.number(index,len(x.l.SOURCES)),"source")
        name = x.l.SOURCES[index]
        for task,payload in trials:
            require(x.s.number(task,256) and payload,"retained trial")
            turns = []
            for item in payload:
                if deduplicate:
                    require(x.s.number(item,len(table)),"row code")
                    if (task,item) not in reused:
                        reused[task,item] = restore(task,table[item],summary)
                    turn = reused[task,item]
                else:
                    turn = restore(task,item,summary)
                turns.append(turn)
            local[name].append(tuple(turns))
    return local
