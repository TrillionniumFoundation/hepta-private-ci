"""Finite sign partition for the ten pinned, well-typed three-source price formulas.

Any positive leaf, even on an infeasible branch, gives UNKNOWN. No SMT frontend,
source translation, native decoding or execution authority is provided.
"""
from collections import namedtuple
from functools import lru_cache
from hashlib import sha256
from math import gcd
from pathlib import Path
import json
import re

HOME = Path(__file__).resolve().parent
N = 1 << 32
MAX = N-1
MASK = (1 << 64)-1
W = namedtuple("W","bits expr")
Stack = namedtuple("Stack","offset")
BASE = [
    ["assert",["bvuge","initial_rsp","#x0000000000004000"]],
    ["assert",["bvule","initial_rsp","#xfffffffffffffff0"]],
    ["assert",["=",["bvand","initial_rsp","#x000000000000000f"],"#x0000000000000008"]],
]
BV = ["_","BitVec","64"]
MEM = ["Array",BV,["_","BitVec","8"]]


def need(ok):
    if not ok:
        raise ValueError("unsupported input or unknown result")


def parse(text):
    todo = [[]]
    for token in re.findall(r"\(|\)|[^\s()]+",text):
        if token == "(":
            todo.append([])
        elif token == ")":
            need(len(todo)>1)
            expr = todo.pop()
            todo[-1].append(expr)
        else:
            todo[-1].append(token)
    need(len(todo)==1)
    return todo[0]


def expression(text):
    commands = parse(text)
    need(commands[-5:-2]==BASE and commands[-1]==["check-sat"])
    need(len(commands[-2])==2 and commands[-2][0]=="assert")
    env = {}
    dag,ids = [],{}

    def item(op,*args):
        key = (op,args)
        if key not in ids:
            ids[key] = len(dag)
            dag.append(key)
        return ids[key]

    for op,name,args,kind in commands[:-5]:
        need(op=="declare-fun" and not args and name not in env)
        if name=="initial_caller_bytes":
            need(kind==MEM)
        else:
            need(kind==BV and re.fullmatch(
                r"initial_rsp|abi_word_[0-5]|native_register_(3|5|12|13|14|15)",name))
        env[name] = item(name)
    need("initial_rsp" in env)

    def lower(e,names):
        if isinstance(e,str):
            if e in names:
                return names[e]
            need(e in ("false","true") or re.fullmatch(r"#x(?:[0-9a-f]{8}){1,2}",e))
            return item(e)
        op,*args = e
        if op=="let":
            pairs,body = args
            group = {}
            for alias,rhs in pairs:
                need(re.fullmatch(r"a![0-9]+",alias) and alias not in group)
                group[alias] = lower(rhs,names)
            return lower(body,{**names,**group})
        if isinstance(op,list):
            need(op in (["_","extract","31","0"],["_","extract","63","32"]) and len(args)==1)
            op = "lo" if op[3]=="0" else "hi"
        elif op in ("bvadd","or","and"):
            need(len(args)>0)
        else:
            arities = {"bvule":2,"=":2,"distinct":2,"bvmul":2,"concat":2,"bvand":2,"not":1,"ite":3}
            need(arities.get(op)==len(args))
        return item(op,*(lower(x,names) for x in args))

    root = lower(commands[-2][1],env)
    return dag,root


def const(c):
    return (c,0,0,0,0,0,0)


def shift(f,c):
    return (f[0]+c,)+f[1:]


def times(k,f):
    return tuple(k*x for x in f)


def minus(f,g):
    return tuple(x-y for x,y in zip(f,g))


def unit(i):
    return (0,)+tuple(int(j==i) for j in range(6))


@lru_cache(None)
def span(f):
    low = f[0]+MAX*sum(x for x in f[1:] if x<0)
    high = f[0]+MAX*sum(x for x in f[1:] if x>0)
    return low,high


def word(width,expr):
    modulus = 1 << width
    return W(width,tuple((x+modulus//2)%modulus-modulus//2 for x in expr))


class Split(Exception):
    pass


def run(dag,root,known):
    def sign(f):
        lo,hi = span(f)
        if lo>0 or hi<0 or lo==hi:
            return (lo>0)-(hi<0)
        d = gcd(*f)
        flip = 1 if next(x for x in f if x)>0 else -1
        key = tuple(flip*x//d for x in f)
        if key not in known:
            raise Split(key)
        return flip*known[key]

    def quotient(f,mod):
        lo,hi = span(f)
        a,b = lo//mod,hi//mod
        need(b-a<=2)
        for k in range(a+1,b+1):
            if sign(shift(f,-k*mod))<0:
                return k-1
        return b

    def unsigned(a):
        need(isinstance(a,W))
        m = 1 << a.bits
        return shift(a.expr,-quotient(a.expr,m)*m)

    def equal(a,b):
        if isinstance(a,W):
            need(isinstance(b,W) and a.bits==b.bits)
            f = minus(a.expr,b.expr)
            m = 1 << a.bits
            if max(map(abs,span(f)))>=m:
                f = minus(unsigned(a),unsigned(b))
            return sign(f)==0
        if type(a) is bool:
            need(type(b) is bool)
            return a==b
        need(type(a)==type(b) and a==b)
        return True

    def truth(x):
        need(type(x) is bool)
        return x

    def literal(a):
        need(isinstance(a,W) and not any(a.expr[1:]))
        return a.expr[0]

    @lru_cache(None)
    def visit(node):
        op,k = dag[node]
        if not k:
            if op.startswith("#x"):
                return word(4*(len(op)-2),const(int(op[2:],16)))
            if op in ("true","false"):
                return op=="true"
            return Stack(0) if op=="initial_rsp" else op
        if op=="ite":
            return visit(k[1] if truth(visit(k[0])) else k[2])
        if op=="not":
            return not truth(visit(k[0]))
        if op in ("or","and"):
            return (any if op=="or" else all)(truth(visit(i)) for i in k)
        args = [visit(i) for i in k]
        a = args[0]
        if op=="lo":
            need(isinstance(a,str) and a.startswith("abi_word_"))
            return word(32,unit(int(a[-1])))
        if op=="hi":
            need(a.bits==64 and 0<=span(a.expr)[0]<=span(a.expr)[1]<=MASK)
            return word(32,const(quotient(a.expr,N)))
        if op=="bvadd":
            stacks = [v for v in args if isinstance(v,Stack)]
            if stacks:
                need(len(stacks)==1)
                others = [v for v in args if not isinstance(v,Stack)]
                need(all(v.bits==64 for v in others))
                return Stack((stacks[0].offset+sum(map(literal,others)))&MASK)
            need(all(v.bits==a.bits for v in args))
            return word(a.bits,tuple(map(sum,zip(*(v.expr for v in args)))))
        a,b = args
        if op=="bvand":
            need(isinstance(a,Stack) and b.bits==64 and literal(b)==15)
            return word(64,const((a.offset+8)&15))
        if op=="concat":
            need(a.bits==b.bits==32 and literal(a)==0)
            return word(64,unsigned(b))
        if op=="bvmul":
            need(a.bits==b.bits)
            return word(a.bits,times(literal(a),b.expr))
        if op=="bvule":
            need(a.bits==b.bits)
            return sign(minus(unsigned(a),unsigned(b)))<=0
        need(op in ("=","distinct"))
        return equal(a,b)==(op=="=")

    try:
        return truth(visit(root))
    finally:
        visit.cache_clear()


def prove(text,witness=False):
    dag,root = expression(text)
    if witness:
        # All three fixed assumptions hold; no register or array constraint remains.
        need(dag[root]==("true",()))
        return dict(result="sat",rsp=0x4008,nodes=len(dag))
    states = [{}]
    stats = dict(nodes=len(dag),splits=0,negative=0,max_depth=0)
    while states:
        signs = states.pop()
        stats["max_depth"] = max(stats["max_depth"],len(signs))
        try:
            answer = run(dag,root,signs)
        except Split as split:
            key, = split.args
            need(key not in signs)
            stats["splits"] += 1
            for s in (-1,0,1):
                states.append({**signs,key:s})
        else:
            need(answer is False)
            stats["negative"] += 1
    need(stats["negative"]==1+2*stats["splits"])
    return dict(result="unsat",**stats)


def suite(directory=HOME):
    frozen = json.loads((directory/"price_query_pins.json").read_bytes())
    run_record = json.loads((directory/"price_run.json").read_bytes())["direct"]
    output = {}
    for code,key,source in (("base","baseline","price_reference.hia"),("fast","candidate","price_fast.hia")):
        pinned = frozen[code]
        obj = run_record[key]
        for field in ("core_sha256","elf_sha256","source_sha256"):
            need(obj[field]==pinned[field])
        need(sha256((directory/source).read_bytes()).hexdigest()==obj["source_sha256"])
        results = []
        for i in range(5):
            data = (directory/f"price_{code}_{i}.smt2").read_bytes()
            need(sha256(data).hexdigest()==pinned["queries"][i])
            results.append(prove(data.decode("ascii"),i==0))
        output[code] = results
    return output


if __name__=="__main__":
    print(json.dumps(suite(),sort_keys=True,separators=(",",":")))
