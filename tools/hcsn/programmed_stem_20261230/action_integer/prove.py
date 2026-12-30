"""Check the straight-line HIA listings symbolically on every u32 argument.
Only this subset of operators and these conditional patterns are supported.
Unsupported forms fail closed. No SMT or floating point arithmetic."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from make_hia import HERE, check
from reader import descriptors
from split import PARTS, produce

U = 2**32-1


def terms(d):
    return tuple(sorted((k,v) for k,v in d.items() if v))


def linear(a,b,factor=1):
    c=Counter(dict(a))
    for var,m in b:
        c[var]+=factor*m
    return terms(c)


def bits(lane,start=0,width=32):
    return terms({(lane,i+start):1<<i for i in range(width)})


def lit(x):
    return terms({("",0):x})


@dataclass(frozen=True)
class Expr:
    # Linear form required only under needs. lo,hi hold unconditionally.
    form:tuple
    lo:int
    hi:int
    needs:frozenset=frozenset()

    def __post_init__(self):
        check(0<=self.lo<=self.hi<=U,"unsafe unsigned arithmetic")

    def constant(self):
        check(self.lo==self.hi and self.form==lit(self.lo) and not self.needs,"constant")
        return self.lo


def atom(kind,form,rhs):
    return (kind,form,rhs)


def select(conditions, x, y):
    check(type(conditions) is frozenset and isinstance(x,Expr),"conditional")
    if len(conditions)>1:
        # Dispatch guard. All guarded expressions are evaluated eagerly.
        check(x.needs<=conditions,"clamp not guarded")
        if isinstance(y,Expr):
            check(y.constant()==0,"zero refusal")
            y=()
        return ((conditions,x.form),)+y
    (op, f, value),=conditions
    if op=="compare.le":
        # Clamp before multiplication to keep every eager result in range.
        check(f==x.form and not x.needs and y.constant()==0,"clamp")
        return Expr(x.form,0,value,conditions)
    check(op=="compare.eq" and value==0 and len(f)==1,"single-bit test")
    (bit,scale),=f
    check(bit[0]=="flags" and scale==1<<bit[1],"bit mask")
    delta=linear(y.form,x.form,-1)
    check(len(delta)==1 and delta[0][0]==("",0),"linear conditional")
    return Expr(linear(x.form,((bit,delta[0][1]),)),min(x.lo,y.lo),max(x.hi,y.hi),x.needs|y.needs)


def arithmetic(op,args):
    a,b=args
    if op=="int.add.checked":
        return Expr(linear(a.form,b.form),a.lo+b.lo,a.hi+b.hi,a.needs|b.needs)
    if op=="int.sub.checked":
        return Expr(linear(a.form,b.form,-1),a.lo-b.hi,a.hi-b.lo,a.needs|b.needs)
    m=b.constant()
    if op in ("int.mul.checked","int.mul.wrap"):
        return Expr(linear((),a.form,m),a.lo*m,a.hi*m,a.needs)
    if op in ("int.shr.checked","bit.and"):
        check(not a.needs and (op!="int.shr.checked" or m<32),"safe shift")
        used=set()
        out={}
        for key,v in a.form:
            check(key[0] in ("flags","counts") and v>0 and v&(v-1)==0 and v not in used,"disjoint bits")
            used.add(v)
            out[key]=(v>>m if op=="int.shr.checked" else v&m)
        return Expr(terms(out),0,sum(out.values()))
    if op in ("compare.eq","compare.le","compare.lt"):
        check(not a.needs,"no hidden guard")
        return frozenset([atom(op,a.form,m)])
    raise ValueError(op)


def closed_form(program,split):
    fn,=program["functions"]
    block,=fn["blocks"]
    names=["role","tag","flags"]+(["first","second"] if split else ["counts"])
    params=[dict(name=k,type="u32") for k in names]
    check(fn["params"]==block["params"]==params and fn["returns"]==["u32"] and
          fn["effects"]==["trap"] and fn["entry"]==block["id"],"signature")
    env={}
    for k in names:
        form=bits(k) if k in ("flags","counts") else (((k,0),1),)
        env[k]=Expr(form,0,U)
    for row in block["ops"]:
        slot,=row["out"]
        op=row["op"]
        args=[env[var] for var in row["args"]]
        check(row["attrs"]=={} or op=="const","attributes")
        if op=="const":
            n=row["attrs"]["value"]
            check(type(n) is int and not args,"literal")
            x=Expr(lit(n),n,n)
        elif op=="bool.and":
            a,b=args
            x=a|b
        elif op=="select":
            x=select(*args)
        else:
            x=arithmetic(op,args)
        typ="bool" if type(x) is frozenset else "u32"
        check(slot["type"]==typ and slot["name"] not in env,"unique typed assignment")
        env[slot["name"]]=x
    ret,=block["term"]["values"]
    check(block["term"]["op"]=="ret","return")
    return env[ret]


def expected(spec,part):
    # Independent layouts; spell Android and web separately.
    k=spec["index"]
    w=spec["weights"]
    tag=spec["tag"]
    if part in ("x","y"):
        tag=int(sha256(bytes.fromhex(spec["digest"])+part.encode()).hexdigest()[:8],16)
    def single(name):
        return (((name,0),1),)
    guards={atom("compare.eq",single("role"),k),atom("compare.eq",single("tag"),tag)}
    coeff=Counter({("",0):12289})
    if k!=6:
        pos=[*range(15),16,17]
        limits=(63,0)
        extra=(15,None)
    elif part=="x":
        pos=[0,3,4,5,6]
        limits=(100,100)
        extra=(1,2)
    elif part=="y":
        pos=[7,8,9,11,12]
        limits=(3,92)
        extra=(10,13)
    else:
        pos=[0,3,4,5,6,7,8,9,11,12]
    guards.add(atom("compare.lt",bits("flags"),1<<len(pos)))
    for i,j in enumerate(pos):
        coeff[("flags",i)]=w[j]
    if part:
        for name,m,j in zip(("first","second"),limits,extra):
            guards.add(atom("compare.le",single(name),m))
            coeff[(name,0)]=w[j] if j is not None else 0
    else:
        packed=((1,0,7),(2,7,7),(10,14,2),(13,16,7)) if k==6 else ((15,0,6),)
        guards.add(atom("compare.lt",bits("counts"),1<<(23 if k==6 else 6)))
        for index,start,width in packed:
            if k==6 and index!=10:
                guards.add(atom("compare.le",bits("counts",start,width),92 if index==13 else 100))
            for i in range(width):
                coeff[("counts",start+i)]=w[index]*(1<<i)
    return frozenset(guards),terms(coeff)


def proof():
    specs=descriptors()
    parts=produce()
    results={}
    for part in ("",*PARTS):
        relevant=[specs[min(PARTS.index(part),6)]] if part else specs[::-1]
        target=tuple(expected(s,part) for s in relevant)
        for mode in ("base","shared"):
            b=parts[part+mode].encode() if part else (HERE/(mode+".json")).read_bytes()
            p=json.loads(b)
            check(closed_form(p,bool(part))==target,"wrong affine form or guard")
            results[part+mode]=dict(program=sha256(b).hexdigest(),guards=len(target),
                                    argument_bits=160 if part else 128)
    return results


if __name__=="__main__":
    print(json.dumps(proof(),indent=2))
