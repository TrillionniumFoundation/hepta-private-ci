"""Fixed, externally framed code over the two symbols 1 and 4. Never an authorization."""
from functools import lru_cache
from itertools import combinations
from hepta import hia_program as vm
from tools.hcsn.grounded_stem_20261230 import hia_draft as d

SHAPE=(3,4,5,3,3,3)
MAX_DIGITS=21
PAIRS=tuple(combinations(range(5),2))
WEIGHTS=tuple(tuple(1 if j in pair else -1 for j in range(5)) for pair in PAIRS)
THRESHOLDS={1:10000,4:100000}
SCALE=1000000
BAD=-1


def need(valid,why):
    if not valid:
        raise ValueError(why)


def _fn(name,names,b,ret):
    params=[d._typed(x) for x in names]
    block=dict(id="entry",params=params,ops=b.ops,term=dict(op="ret",values=ret))
    return dict(name=name,params=params,returns=["i64"]*len(ret),effects=["trap"],
                entry="entry",blocks=[block])


def _digit():
    b=d._Builder()
    k=b.k
    match=[b.eq("digit",k(i)) for i in range(10)]
    valid=b.range_ok("digit",9)
    out=[]
    for row in zip(*WEIGHTS,strict=True):
        code=k(1)
        for test,weight in zip(match,row,strict=True):
            if weight==1:
                code=b.mux(test,k(4),code)
        out.append(b.mux(valid,code,k(BAD)))
    return _fn("emit_digit",["digit"],b,out)


def _decode():
    # For signed input x and pair (u,v), dot(row,x) = 2(x[u]+x[v]) - sum(x).
    # A score of 5 means zero mismatches. A malformed symbol disqualifies every row.
    b=d._Builder()
    k=b.k
    fields=[f"s{i}" for i in range(5)]
    four=[b.eq(s,k(4)) for s in fields]
    valid=b.all(*(b.either(b.eq(s,k(1)),z) for s,z in zip(fields,four,strict=True)))
    x=[b.mux(z,k(1),k(-1)) for z in four]
    total=x[0]
    for y in x[1:]:
        total=b.add(total,y)
    out=k(BAD)
    for digit,(u,v) in enumerate(PAIRS):
        plus=b.add(x[u],x[v])
        score=b.emit("int.sub.checked",b.add(plus,plus),total)
        out=b.mux(b.eq(score,k(5)),k(digit),out)
    return _fn("read_digit",fields,b,[b.mux(valid,out,k(BAD))])


def _symbol():
    b=d._Builder()
    out=b.k(BAD)
    for token,threshold in THRESHOLDS.items():
        ok=b.all(b.eq("label",b.k(token)),b.emit("compare.ge","margin",b.k(threshold)),
                 b.range_ok("margin",SCALE))
        out=b.mux(ok,b.k(token),out)
    return _fn("symbol",["label","margin"],b,[out])


def _call(b,name,inputs,size):
    out=[f"z{len(b.ops)}_{j}" for j in range(size)]
    b.ops.append(dict(op="call",args=inputs,attrs=dict(function=name),
                      out=[d._typed(x) for x in out]))
    return out


def _row(n,check,encode):
    b=d._Builder()
    fields=[f"a{i}" for i in range(n if encode else 5*(n+int(check)))]
    if encode:
        seq=list(fields)
    else:
        seq=[_call(b,"read_digit",fields[j:j+5],1)[0] for j in range(0,len(fields),5)]
    flags=[b.range_ok(x,9) for x in seq]
    valid=b.all(*flags)
    if check:
        # Bound checked arithmetic even on malformed raw i64 input.
        total=b.k(0)
        for ok,x in zip(flags[:n],seq[:n],strict=True):
            total=b.add(total,b.mux(ok,x,b.k(0)))
        checksum=b.emit("int.rem.checked",total,b.k(10))
        if encode:
            seq.append(checksum)
        else:
            valid=b.all(valid,b.eq(seq.pop(),checksum))
    values=[y for x in seq for y in _call(b,"emit_digit",[x],5)] if encode else seq
    out=[b.mux(valid,x,b.k(BAD)) for x in values]
    return _fn("emit" if encode else "read",fields,b,out)


@lru_cache(maxsize=16,typed=True)
def core(n=21,check=False):
    need(type(n) is int and 1<=n<=MAX_DIGITS and type(check) is bool,"count or check")
    fns=[_digit(),_decode(),_symbol(),_row(n,check,True),_row(n,check,False)]
    return vm.verify_program(dict(schema=vm.SCHEMA_V9,module="pulse_word",
        exports=[f["name"] for f in fns],functions=fns))


def run(program,name,data):
    return d._execute(program,name,data)


def emit(digits,check=False):
    """Emit 5*N symbols, or 5*(N+1) when check=True. ASCII digits, 1 <= N <= 21."""
    need(type(digits) is str and digits.isascii() and digits.isdecimal(),"decimal digits")
    program=core(len(digits),check)
    values=run(program,"emit",[int(x) for x in digits])["values"]
    need(all(x in (1,4) for x in values),"emission")
    return "".join(map(str,values))


def read(symbols,count=21,check=False):
    """Return exactly count digits or None. Framing is checked before the fixed-arity VM call."""
    need(type(count) is int and 1<=count<=MAX_DIGITS and type(check) is bool,"count or check")
    if type(symbols) is not str or len(symbols)!=5*(count+int(check)):
        return None
    data=[1 if x=="1" else 4 if x=="4" else BAD for x in symbols]
    values=run(core(count,check),"read",data)["values"]
    if BAD in values:
        need(all(x==BAD for x in values),"partial output")
        return None
    need(all(0<=x<=9 for x in values),"invalid alphabet")
    return "".join(map(str,values))


def fields(digits):
    need(type(digits) is str and len(digits)==sum(SHAPE) and digits.isascii() and digits.isdecimal(),
         "21 digits")
    return [digits[sum(SHAPE[:i]):sum(SHAPE[:i+1])] for i in range(len(SHAPE))]
