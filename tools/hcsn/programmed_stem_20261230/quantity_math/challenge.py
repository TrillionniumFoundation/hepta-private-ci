"""Independent deterministic generator. No model, tokenizer, evaluator, or real data imports."""
from pathlib import Path
from fractions import Fraction as F
import random,json,hashlib,sys
D=Path(__file__).resolve().parent

def sha(b):return hashlib.sha256(b).hexdigest()
def pack(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
def literal(x):return str(x) if x>=0 else "("+str(x)+")"

def node(rng,depth):
    if depth==0 or rng.randrange(9)==0:
        v=rng.randint(-8,9)
        return literal(v),F(v)
    op=rng.randrange(9)
    l,x=node(rng,depth-1)
    l="("+l+")"
    if op==5:return l+"^{2}",None if x is None else x*x
    if op==6:return "-"+l,None if x is None else -x
    if op==7:return "\\sqrt{"+l+"^2}",None if x is None else abs(x)
    if op==8:return "|"+l+"|",None if x is None else abs(x)
    r,y=node(rng,depth-1)
    r="("+r+")"
    s=[l+"+"+r,l+"-"+r,l+"\\times"+r,l+"\\div"+r,"\\frac{"+l+"}{"+r+"}"][op]
    if x is None or y is None or op>=3 and not y:return s,None
    if op==0:return s,x+y
    if op==1:return s,x-y
    if op==2:return s,x*y
    return s,x/y

def algebra(rng):
    for i in range(512):
        depth=1+(i%4)
        s,x=node(rng,depth)
        if x is not None and (abs(x)>10**12 or x.denominator>10**6):x=None
        yield "expression_depth_"+str(depth),"计算 $$"+s+"$$ = ?",x
    for _ in range(192):
        a,b,c,d=[rng.randint(1,11) for _ in range(4)]
        if a*d==b*c:d+=1
        x,y=[rng.randint(-18,18) for _ in range(2)]
        m,n=a*x+b*y,c*x+d*y
        yield "full_rank",f"若 {a}x+{b}y={m} 且 {c}x+{d}y={n}，那么 x-2y 的值是？",F(x-2*y)
    for i in range(128):
        a,b=rng.randint(1,11),rng.randint(1,10)
        k=rng.randint(-13,14)
        premise=f"{a}x+{b}y={k}"
        query=f"{2*a}x+{2*b}y" if i%2 else "x-y"
        yield "rank_one","已知 "+premise+"，则 "+query+" 的值为？",F(2*k) if i%2 else None
    for i in range(192):
        a=rng.randrange(1,40)
        mode=i%4
        # Both roots are feasible unless eliminated by an original premise.
        if mode==0:
            yield "two_roots",f"已知 x^2={a*a}，求 x+1。",None
        if mode==1:
            yield "two_roots",f"已知 x^2={a*a}，求 x^4。",F(a**4)
        if mode==2:
            yield "query_hole",f"已知 x^2={a*a}，求 (x-{a})/(x-{a})。",None
        if mode==3:
            yield "premise_hole",f"已知 (x^2-{a*a})/(x-{a})=0，求 x。",F(-a)
    for i in range(128):
        s=rng.choice([2,3,5,6,7,10,11,13])
        a=rng.randint(1,10)
        x=str(a)+"+\\sqrt{"+str(s)+"}"
        goal="u" if i%2 else "u^2-"+str(2*a)+"u"
        yield "surd","若 u="+x+"，求 "+goal+"。",None if i%2 else F(s-a*a)

def build(work,plan):
    need=sha((D/"PLAN.sha256").read_bytes())
    if need!=plan:raise ValueError("registration")
    key=sha(("quantity_math.generative.v1/"+plan).encode())
    rng=random.Random(int(key[:16],16))
    generated=list(algebra(rng))
    rng.shuffle(generated)
    text=pack([t for _,t,_ in generated])
    goals=pack([[k,None if v is None else str(v)] for k,t,v in generated])
    dest=work/"quantity_math/private"
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    for name,v in [("queries.json",text),("goals.json",goals)]:
        f=dest/name
        if not f.exists():
            with f.open("xb") as out:out.write(v)
        if f.read_bytes()!=v:raise ValueError("repeat")
    return dict(plan=plan,seed_input_digest=key,n=len(generated),distinct=len(set(t for _,t,_ in generated)),
                questions=sha(text),goals=sha(goals),synthetic=True)

if __name__=="__main__":
    _,w,pin=sys.argv
    print(json.dumps(build(Path(w).resolve(),pin),sort_keys=True,indent=2))
