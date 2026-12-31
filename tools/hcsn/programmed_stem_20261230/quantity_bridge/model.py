"""Composition with the frozen symbolic parent. No data, answer or option access."""
import re
from fractions import Fraction as F
from quantity_symbolic.exact import Outside,need,checked,A,univar,plus,const
from quantity_symbolic.field import Bank
from .routes import image,Router,normalize,SIZE
from . import algebra as alg,objects as obj


def distance(t):
    eq=alg.parts(t,alg.REL)
    pair=[s for s in eq if "=" in s and "x" in s and "y" in s]
    need(len(pair)==2 and "c" in t)
    a,b=pair
    if "c" in b:a,b=b,a
    l,r=alg.sides(a)
    need(r=="c")
    u,v,w=alg.line(l,True)
    m,n,k=alg.line(b)
    need(u*n==m*v)
    mult=m/u if u else n/v
    need(mult and (u or v))
    gap=F(alg.only(re.findall(r"距离(?:为|等于|是)([0-9]+(?:\.\d+)?)",t)))
    size=alg.square_root(u*u+v*v)*gap
    tests=[s for s in eq if re.search("[<>≤≥]",s)]
    results=[]
    for c in (-k/mult+w+size,-k/mult+w-size):
        from quantity_symbolic.regions import holds
        if all(holds(v,{"c":c}) for v in tests):results.append(c)
    need(t.split(",")[-1].strip("则=?为何")=="c")
    return alg.one(results)


def ratio(t):
    m=alg.only(re.findall(r"([a-z](?::[a-z])+)=([0-9]+(?::[0-9]+)+)",t))
    variables=m[0].split(":")
    data=list(map(F,m[1].split(":")))
    need(len(data)==len(set(variables))==len(variables) and all(data))
    mapping={name:alg.mono(a=1,w=u) for name,u in zip(variables,data)}
    eq=alg.only(obj.formulae(t.replace(m[0]+"="+m[1],"")))
    z=alg.root(alg.univar(alg.equation(eq,mapping)))
    need(z)
    return alg.qvalue(t.split(",")[-1],{name:q*z for name,q in zip(variables,data)})


def route(op,text,bank):
    if op=="derivative":return obj.derivative_transfer(text)
    if op=="progression":return alg.progress(text,bank)
    if op=="coefficient_sum":return obj.coeff(text,bank)
    if op in ("linear_min","linear_max"):return alg.certified_lp(text,op=="linear_max")
    return {"triplet":alg.triple,"lattice":alg.integer_count,"quadratic_roots":obj.roots,
        "square":obj.completed,"critical":obj.critical,"factor":obj.factor,
        "residue":obj.residues,"slope":obj.slope_sum,"parallel":obj.parallel,
        "circle":obj.radius,"lines":obj.line_point,"graph":obj.graph,
        "function_pair":obj.pair_function,"constant":alg.direct4,"unknown":alg.unknown,
        "ratio":ratio,"line_distance":distance}[op](text)


def repaired(s,policy):
    # This is a notation convention, never a theorem about damaged text.
    if policy=="explicit":return s
    context=re.search(r"多项式|因式|二次|顶点|抛物线|圆|展开式|根|余式|不等式|配方",s)
    if policy=="guarded" and not context:return s
    return re.sub(r"(?<=[xyabkn)])([2-9])(?![0-9.])",r"^\1",s)


class Cell:
    def __init__(self,symbolic,payload,policy="guarded"):
        need(policy in ("guarded","explicit","permissive"))
        self.bank=Bank(symbolic)
        self.router=Router(payload)
        self.policy=policy
    def trace(self,q):
        try:
            t=normalize(q)
            s=repaired(t,self.policy)
            candidates=self.router.candidates(s)
        except Outside as exc:return None,(),(),str(exc),False
        rows=[];reasons=[]
        for op in candidates:
            try:
                v=checked(route(op,s,self.bank))
                need(abs(v)<=10**12 and v.denominator<=10**6,"bounds")
                rows.append((op,str(v)))
            except Outside as e:reasons.append(str(e))
            except (ValueError,ArithmeticError,RecursionError,IndexError,KeyError):reasons.append("invalid")
        vals={v for _,v in rows}
        status=("issued" if len(vals)==1 else "disagreement" if vals else
                reasons[0] if reasons else "unbound")
        return (vals.pop() if len(vals)==1 else None),candidates,tuple(op for op,_ in rows),status,t!=s
    def answer(self,q):return self.trace(q)[0]
