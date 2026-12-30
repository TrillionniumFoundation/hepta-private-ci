"""One draft for a host-selected service. No I/O. A returned minute is only a one-shot proposal."""
from functools import lru_cache

EMPTY=0
MISSING=1440
MAX_STATE=2880
EVENTS=("draft","ask","yes","repeat","reject","cancel","switch","idle","receipt_ok","receipt_fail")
REQUIRED=("draft","repeat")
OPTIONAL=("ask","yes")


def _check(ok,text):
    if not ok:
        raise ValueError(text)


def decode(state):
    """Return (minute or None, armed). There is no reusable approval after consumption."""
    _check(type(state) is int and 0<=state<=MAX_STATE,"invalid draft state")
    if state==EMPTY:
        return None,False
    minute,armed=divmod(state-1,2)
    return minute,bool(armed)


def _encode(minute,armed=False):
    return 0 if minute is None else 1+2*minute+int(armed)


def event_code(event,minute=None):
    """Return (event ID, minute or 1440). Public Python methods accept None for an omitted minute."""
    _check(type(event) is str and event in EVENTS,"invalid event")
    if minute is None:
        _check(event not in REQUIRED,"minute required")
    else:
        _check(type(minute) is int and 0<=minute<MISSING,"invalid minute")
        _check(event in REQUIRED+OPTIONAL,"unexpected minute")
    return EVENTS.index(event),MISSING if minute is None else minute


def step(state,event,minute=None):
    """Return (next_state, proposed_minute_or_None). Consume the new state before acting."""
    old,armed=decode(state)
    event_code(event,minute)
    if event=="draft":
        return _encode(minute),None
    if old is None or event in ("cancel","switch"):
        return EMPTY,None
    same=minute is None or minute==old
    if event=="ask":
        return _encode(old,same),None
    if event=="yes" and armed and same:
        return EMPTY,old
    if event in ("repeat","yes") and minute is not None:
        return _encode(minute),None
    return _encode(old),None


def _typed(name,t="i64"):
    return dict(name=name,type=t)


class _Builder:
    def __init__(self,prefix="r"):
        self.prefix=prefix
        self.ops=[]
        self.consts={}

    def emit(self,kind,*args,**attrs):
        reg=self.prefix+str(len(self.ops))
        t="bool" if kind.startswith(("bool.","compare.")) else "i64"
        self.ops.append(dict(op=kind,args=list(args),out=[_typed(reg,t)],attrs=attrs))
        return reg

    def k(self,n):
        if n not in self.consts:
            self.consts[n]=self.emit("const",value=n)
        return self.consts[n]

    def eq(self,x,y):
        return self.emit("compare.eq",x,y)

    def all(self,*args):
        x,*tail=args
        for y in tail:
            x=self.emit("bool.and",x,y)
        return x

    def either(self,a,b):
        return self.emit("bool.or",a,b)

    def mux(self,test,yes,no):
        return self.emit("select",test,yes,no)

    def add(self,a,b):
        return self.emit("int.add.checked",a,b)

    def range_ok(self,x,n):
        return self.all(self.emit("compare.ge",x,self.k(0)),self.emit("compare.ge",self.k(n),x))


def functions(prefix="draft"):
    """Embed the returned V9 functions. Call <prefix>_turn(state, event_id, minute_or_1440)."""
    _check(type(prefix) is str and prefix.isascii() and prefix.isidentifier(),"invalid prefix")
    b=_Builder()
    k,eq,A,O,sel,add=b.k,b.eq,b.all,b.either,b.mux,b.add
    names=[_typed(x) for x in ("state","event","minute")]
    valid=A(b.range_ok("state",MAX_STATE),b.range_ok("event",len(EVENTS)-1),b.range_ok("minute",MISSING))
    absent=eq("minute",k(MISSING))
    present=b.emit("compare.lt","minute",k(MISSING))
    requires=O(eq("event",k(0)),eq("event",k(3)))
    optional=O(eq("event",k(1)),eq("event",k(2)))
    other=b.emit("compare.ge","event",k(4))
    valid=A(valid,O(optional,O(A(requires,present),A(other,absent))))
    branch={"op":"branch","cond":valid,
            "then":dict(target="ok",args=["state","event","minute"]),
            "else":dict(target="invalid",args=[])}
    blocks=[dict(id="entry",params=names,ops=b.ops,term=branch)]
    b=_Builder("ok")
    k,eq,A,O,sel,add=b.k,b.eq,b.all,b.either,b.mux,b.add
    zero,one,none=k(0),k(1),k(MISSING)
    active=b.emit("compare.gt","s",zero)
    index=b.emit("int.sub.checked",sel(active,"s",one),one)
    old=b.emit("int.div.checked",index,k(2))
    unarmed=add(add(old,old),one)
    armed=eq("s",add(unarmed,one))
    draft,ask,yes,repeat,cancel,switch=[eq("e",k(i)) for i in (0,1,2,3,5,6)]
    same=O(eq("m",none),eq("m",old))
    consume=A(yes,armed,same)
    create=add(add("m","m"),one)
    modify=A(O(yes,repeat),b.emit("compare.lt","m",none))
    keep=sel(modify,create,sel(A(ask,same),add(unarmed,one),unarmed))
    keep=sel(active,keep,zero)
    nxt=sel(O(consume,O(cancel,switch)),zero,sel(draft,create,keep))
    proposed=sel(consume,old,none)
    blocks.extend([dict(id="ok",params=[_typed(k) for k in ("s","e","m")],ops=b.ops,
                        term=dict(op="ret",values=[nxt,proposed])),
                   dict(id="invalid",params=[],ops=[],term=dict(op="trap",code="bounds"))])
    return [dict(name=prefix+"_turn",params=names,returns=["i64","i64"],effects=["trap"],
                 entry="entry",blocks=blocks)]


def _many(size,stream):
    fields=[_typed("origin")] if stream else []
    ops=[]
    out=[]
    state="origin"
    for j in range(size):
        x=["e"+str(j),"m"+str(j)]
        if not stream:
            state="s"+str(j)
            fields.append(_typed(state))
        fields.extend(_typed(k) for k in x)
        reply=["v"+str(j),"p"+str(j)]
        ops.append(dict(op="call",args=[state]+x,attrs=dict(function="draft_turn"),
                        out=[_typed(k) for k in reply]))
        out+=reply
        state=reply[0]
    block=dict(id="entry",params=fields,ops=ops,term=dict(op="ret",values=out))
    return dict(name="stream" if stream else "batch",params=fields,returns=["i64"]*len(out),
                effects=["trap"],entry="entry",blocks=[block])


def graph(batch=0,stream=0):
    from hepta.hia_program import SCHEMA_V9
    routines=functions()
    for n,linked in ((batch,False),(stream,True)):
        _check(type(n) is int and 0<=n<=512,"batch limit")
        if n:
            routines.append(_many(n,linked))
    return dict(schema=SCHEMA_V9,module="hia_draft",exports=[x["name"] for x in routines],functions=routines)


@lru_cache(maxsize=4)
def _program(batch=0,stream=0):
    from hepta.hia_program import verify_program
    return verify_program(graph(batch,stream))


def _execute(program,name,data):
    from hepta.hia_program import execute_program
    r=execute_program(program,name,data)
    _check(r["status"]=="returned" and r["word_bits"]==64 and r["claims"]["finite_core_execution"],
           "HIA draft transition failed")
    return r


def vm_step(state,event,minute=None):
    """Same protocol as step, with both input guards and transition evaluated in HIA Core V9."""
    decode(state)
    x,y=_execute(_program(),"draft_turn",[state,*event_code(event,minute)])["values"]
    return x,None if y==MISSING else y


def vm_steps(state,events):
    """Evaluate a sequence of (event, minute_or_None) pairs. Return every (state, proposal) pair."""
    decode(state)
    output=[]
    chunk=[]
    def push():
        first=output[-1][0] if output else state
        raw=_execute(_program(0,64),"stream",[first]+chunk+[7,MISSING]*(64-len(chunk)//2))["values"]
        output.extend((raw[j],None if raw[j+1]==MISSING else raw[j+1]) for j in range(0,len(chunk),2))
        chunk.clear()
    for event,minute in events:
        chunk.extend(event_code(event,minute))
        if len(chunk)==128:
            push()
    if chunk:
        push()
    return output
