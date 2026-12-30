"""Typed two-source state machine and packed HIA V9 realization. No external effects."""
from math import prod
from functools import lru_cache
from tools.hcsn.grounded_stem_20261230 import hia_draft as d
from hepta import hia_program as vm

WAIT,PUT,ECHO,DROP,CLEAR,RESET,GET,ASK,YES,NO=range(10)
CAP=(1440,64,8)*2
Q=3
BASE=tuple(1+(Q+1)*v for v in CAP)
STRIDE=tuple(prod(BASE[:i]) for i in range(6))
COUNT=prod(BASE)
GUARDED=prod((1<<Q)*(1+v)+v*Q*(1<<(Q-1)) for v in CAP)
IDLE=(WAIT,0,0,0)


def need(ok,why):
    if not ok:
        raise ValueError(why)


def valid(e):
    need(len(e)==4 and all(type(x) is int for x in e),"integer event")
    op,j,v,t=e
    need(0<=op<10 and 0<=j<6 and 0<=v<=CAP[j] and 0<=t<=Q,"range")
    need((t>0)==(op in (ASK,YES)) and (op==YES or ((v>0)==(op in (PUT,ECHO)))),"payload")
    need((op!=CLEAR or j in (0,3)) and (op not in (RESET,WAIT) or j==0),"scope")


def pack(slots):
    return sum((1+4*(v-1)+t if v else 0)*k for (v,t),k in zip(slots,STRIDE,strict=True))


def unpack(word):
    return [(1+(s-1)//4,(s-1)%4) if s else (0,0)
            for s in (word//k%b for k,b in zip(STRIDE,BASE,strict=True))]


def oracle(events,guard=False):
    # Dictionary reference, explicit sets and high-level rules. Payload 0 denotes omission.
    values,asked,spent={},{},set()
    for e in events:
        valid(e)
        op,j,v,t=e
        show=emit=0
        if op in (PUT,ECHO):
            values[j]=v
            asked.pop(j,None)
        elif op in (DROP,CLEAR,RESET):
            targets=[j] if op==DROP else range(j,j+3) if op==CLEAR else range(6)
            for i in targets:
                values.pop(i,None)
                asked.pop(i,None)
        elif op==GET:
            show=values.get(j,0)
        elif op==ASK and (j,t) not in spent:
            if guard:
                spent.add((j,t))
            if j in values:
                asked[j]=t
        elif op in (YES,NO):
            old=asked.pop(j,None)
            if op==YES and old==t and (not v or v==values[j]):
                emit=values[j]
        word=pack([(values.get(i,0),asked.get(i,0)) for i in range(6)])
        yield word,sum(1<<(3*i+r-1) for i,r in spent),show,emit


def kernel(guard=False):
    B=d._Builder
    typed=d._typed
    names=("word","spent","op","address","value","ticket")
    params=[typed(x) for x in names]
    b=B()
    k,A,O,E,S=b.k,b.all,b.either,b.eq,b.mux
    x,j,v,t=names[2:]
    kind=[E(x,k(i)) for i in range(10)]
    def pick(b,key,vals):
        z=b.k(vals[-1])
        for i in range(len(vals)-2,-1,-1):
            z=b.mux(b.eq(key,b.k(i)),b.k(vals[i]),z)
        return z
    zero=E(j,k(0))
    not_=lambda q:b.emit("bool.not",q)
    ok=A(b.range_ok("word",COUNT-1),b.range_ok("spent",(1<<18)-1 if guard else 0),
         b.range_ok(x,9),b.range_ok(j,5),b.range_ok(v,max(CAP)),b.range_ok(t,3),
         b.emit("compare.ge",pick(b,j,CAP),v),
         O(kind[YES],E(b.emit("compare.gt",v,k(0)),O(kind[PUT],kind[ECHO]))),
         E(b.emit("compare.gt",t,k(0)),O(kind[ASK],kind[YES])),
         O(not_(kind[CLEAR]),O(zero,E(j,k(3)))),O(not_(O(kind[WAIT],kind[RESET])),zero))
    block=dict(id="entry",params=params,ops=b.ops,term={"op":"branch","cond":ok,
        "then":dict(target="go",args=list(names)),"else":dict(target="bad",args=[])})
    b=B("g")
    k,A,O,E,S,add=b.k,b.all,b.either,b.eq,b.mux,b.add
    w,h,x,j,v,t=("w","h","x","j","v","t")
    sub=lambda a,z:b.emit("int.sub.checked",a,z)
    mul=lambda a,z:b.emit("int.mul.checked",a,z)
    div=lambda a,z:b.emit("int.div.checked",a,z)
    rem=lambda a,z:b.emit("int.rem.checked",a,z)
    kind=[E(x,k(i)) for i in range(10)]
    stride=pick(b,j,STRIDE)
    old=rem(div(w,stride),pick(b,j,BASE))
    have=b.emit("compare.gt",old,k(0))
    index=sub(S(have,old,k(1)),k(1))
    present=add(div(index,k(4)),k(1))
    plain=add(mul(div(index,k(4)),k(4)),k(1))
    ask=kind[ASK]
    ledger=h
    if guard:
        # Burn each issued address/ticket once, even on empty drafts. No reset reuses a ticket.
        powers=[1<<i for i in range(18)]
        bit=pick(b,S(ask,sub(add(mul(j,k(3)),t),k(1)),k(0)),powers)
        ask=A(ask,E(rem(div(h,bit),k(2)),k(0)))
        ledger=add(h,S(ask,bit,k(0)))
    answer=A(have,kind[YES],E(rem(index,k(4)),t),O(E(v,k(0)),E(v,present)))
    emit=S(answer,present,k(0))
    show=S(A(have,kind[GET]),present,k(0))
    newer=add(mul(sub(v,k(1)),k(4)),k(1))
    cell=S(A(have,ask),add(plain,t),S(A(have,O(kind[YES],kind[NO])),plain,old))
    cell=S(kind[DROP],k(0),S(O(kind[PUT],kind[ECHO]),newer,cell))
    updated=add(w,mul(sub(cell,old),stride))
    lo=rem(w,k(STRIDE[3]))
    clear=S(E(j,k(0)),sub(w,lo),lo)
    final=S(kind[RESET],k(0),S(kind[CLEAR],clear,updated))
    go=dict(id="go",params=[typed(y) for y in (w,h,x,j,v,t)],ops=b.ops,
            term=dict(op="ret",values=[final,ledger,show,emit]))
    bad=dict(id="bad",params=[],ops=[],term=dict(op="trap",code="bounds"))
    return dict(name="clock",params=params,returns=["i64"]*4,effects=["trap"],entry="entry",
                blocks=[block,go,bad])


@lru_cache(maxsize=8)
def core(guard=False,n=0):
    funcs=[kernel(guard)]
    if n:
        names=["state","mask"]
        args=names.copy()
        ops,out=[],[]
        for i in range(n):
            inputs=[f"a{i}_{j}" for j in range(4)]
            names.extend(inputs)
            results=[f"y{i}_{j}" for j in range(4)]
            ops.append(dict(op="call",args=args+inputs,attrs=dict(function="clock"),
                            out=[d._typed(r) for r in results]))
            args=results[:2]
            out+=results
        params=[d._typed(y) for y in names]
        block=dict(id="entry",params=params,ops=ops,term=dict(op="ret",values=out))
        funcs.append(dict(name="stream",params=params,returns=["i64"]*len(out),
                          effects=["trap"],entry="entry",blocks=[block]))
    return vm.verify_program(dict(schema=vm.SCHEMA_V9,module="typed_clock",
        exports=[f["name"] for f in funcs],functions=funcs))


def transition(word,spent,event,guard=False):
    valid(event)
    return tuple(d._execute(core(guard),"clock",[word,spent,*event])["values"])


def stream(events,guard=False,n=32):
    program=core(guard,n)
    word=spent=steps=peak=0
    states=[]
    for start in range(0,len(events),n):
        seg=events[start:start+n]
        flat=[v for e in seg+[IDLE]*(n-len(seg)) for v in e]
        result=d._execute(program,"stream",[word,spent,*flat])
        steps+=result["steps"]
        peak=max(peak,result["steps"])
        values=result["values"]
        states.extend(tuple(values[i:i+4]) for i in range(0,4*len(seg),4))
        word,spent=states[-1][:2]
    return states,dict(ticks=steps,peak_ticks=peak,events=len(events),pad=(-len(events))%n)
