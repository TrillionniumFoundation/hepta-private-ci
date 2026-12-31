"""Synthetic exact checks, direct comparison and generated composition extrapolation."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from copy import deepcopy
from itertools import product
import json,math,sys,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_bridge import Cell,boundaries,image as bridge
from quantity_symbolic.field import image as symbolic
from quantity_chain import image,mute,verify,Chain,SIZE
from quantity_chain.page import ROW,NAMES,Reject,need

# English keys specify exact expected semantics independently of parser and checker.
OPS=[
 ("neg","的相反数",lambda x:-x),("inverse","的倒数",lambda x:1/x),
 ("times","的三倍",lambda x:3*x),("divide","，再除以2",lambda x:x/2),
 ("percent","的25%",lambda x:x/4),("plus","，再加上2",lambda x:x+2),
 ("minus","，然后减去2",lambda x:x-2),("rightsub","，再用2减去它",lambda x:2-x),
 ("rightdiv","，最后用3除以所得值",lambda x:3/x),
 ("square","的平方",lambda x:x*x),("cube","的立方",lambda x:x*x*x),
 ("power","的-2次方",lambda x:1/(x*x)),
 ("abs","的绝对值",abs),("sqrt","的算术平方根",None),
 ("floor","，最后向下取整",math.floor),("ceil","，接着向上取整",math.ceil),
]
def direct(x,actions):
    try:
        for name,tail,op in actions:
            if op is None:
                if x<0:return None
                a=F(math.isqrt(x.numerator),math.isqrt(x.denominator))
                if a*a!=x:return None
                x=a
            else:x=F(op(x))
        return str(x) if abs(x)<=10**12 and x.denominator<=10**6 else None
    except (ArithmeticError,ValueError):return None

def sentence(s,actions):
    for name,v,_ in actions:
        if v.startswith("的") and s[-1].isdigit():v="，所得值"+v
        s+=v
    return s+"？"

def cores():
    yield "series","等差数列首项为-8，公差为2，求第5项",F(0)
    yield "circle","圆 x^2+y^2=4 的半径",F(2)
    yield "pair","若 f(x)+g(x)=3x 且 f(x)-g(x)=x，求 f(2)+g(5) 的值",F(9)
    yield "linear","若 x≥0，y≥0，x+y≤3，求 f(x,y)=-x-y 的最小值",F(-3)
    yield "graph","函数 y=ax+4 的图形过点 (-2,5)，求 a 的值",F(-1,2)

def put(c,guess,true):
    c["n"]+=1
    if true is None:
        c["invalid"]+=1
        c["rejected" if guess is None else "unsafe"]+=1
    else:
        c["valid"]+=1
        c["hit" if guess==true else "abstain" if guess is None else "miss"]+=1
    c["net_on_valid"]=c["hit"]-4*c["miss"]

def suite(deployed=None):
    b,p,new=deployed or (symbolic(),bridge(),image())
    old=Cell(b,p)
    model=Chain(b,p,new)
    zero=Chain(b,p,bytes(SIZE))
    seen_before=Counter();seen_after=Counter()
    for op,s,a in boundaries.probes():
        for suffix,v in [("的相反数",-a),("的两倍",2*a),("的倒数",1/a)]:
            q=s+suffix+"。"
            put(seen_before,old.answer(q),str(v))
            put(seen_after,model.answer(q),str(v))
    need(seen_before["miss"]==seen_after["hit"]==60)
    fallback=Counter()
    seen=set()
    for op,s,a in boundaries.probes():
        for suffix in ("","为何？","是几？"):
            v=old.answer(s+suffix)
            need(model.apply(s+suffix,v)==v)
            fallback["unchanged"]+=1
    slot="求直线 2x+2y=10 的斜率与 y 轴截距之和"
    need(old.answer(slot)=="4")
    for action in OPS:
        q=sentence(slot,[action])
        y,reason,proof=model.prove(q)
        name,_,_=action
        need(y==direct(F(4),[action]) and y is not None and reason=="issued")
        need(verify(q,proof)==y)
        need(zero.answer(q) is None and Chain(b,p,mute(new,name)).answer(q) is None)
        seen.add(name)
    need(set(NAMES)==seen)

    negatives=["的倒数再除以0","再除以0，所得值的倒数","的1/0倍","的平方根","的立方根",
               "的倒数或其平方","的2倍再除以","再减去3的倒数","的倒数且不取整数",
               "的0.5次方","的10次方","的两倍加上4","的相反数的算术平方根","的倒数"*9,
               "再乘以0，所得值的0次方","再乘以0，所得值的-2次方","再减去4，所得值的倒数的倒数",
               "再加上2，所得值的算术平方根","再用4减去它，再用0除以它","的不可识别指令",
               "的6次方的9次方","再加上0.000001，再除以3","的相反数？再减去4？","的平均值"]
    for i,tail in enumerate(negatives):
        q=slot+tail
        need(model.answer(q) is None and model.apply(q,"4") is None,"negative "+str(i))
    q=slot+"再减去3，所得值的倒数的相反数"
    v,status,proof=model.prove(q)
    need(v=="-1" and verify(q,proof)==v)
    bad=0
    for path in [("op",),("span",),("value",),("operand",),("evidence",),("left","value"),
          ("left","left","value"),("left","left","operand"),("left","left","left","value")]:
        made=deepcopy(proof)
        node=made
        for x in path[:-1]:node=node[x]
        node[path[-1]]="tampered"
        need(verify(q,made) is None)
        bad+=1
    need(verify(q.replace("减去3","减去4"),proof) is None)
    # Valid-shaped but semantically wrong update: map negation to inverse.
    edited=bytearray(new)
    edited[:ROW.size]=new[ROW.size:2*ROW.size]
    altered=Chain(b,p,bytes(edited))
    need(altered.prove(slot+"的相反数")[1]=="failed_check")
    need(altered.prove(slot+"的倒数")[0]=="1/4")
    edited[:ROW.size]=new[:ROW.size]
    need(bytes(edited)==new and Chain(b,p,bytes(edited)).answer(slot+"的相反数")=="-4")
    return dict(prior=seen_before,now=seen_after,plain=fallback,independent_row_mutes=len(seen),
                malformed_or_invalid=len(negatives),evidence_changes_rejected=bad+1,
                wrong_update_blocked=True,rollback=True,bytes=SIZE,page=hashlib.sha256(new).hexdigest())

def direct_text(q):
    from quantity_chain.binding import normal,locate,parse
    try:
        s=normal(q)
        pos=locate(s)
        if pos is None:return None
        actions=parse(s,pos)
        leaf=Cell(None,None).answer(s[:pos])
        if leaf is None:return None
        x=F(leaf)
        for op,p,lo,hi in actions:
            if op=="inverse":x=1/x
            elif op=="neg":x=-x
            elif op=="times":x*=p
            elif op=="percent":x=x*p/100
            elif op=="plus":x+=p
            elif op=="minus":x-=p
            elif op=="rightsub":x=p-x
            elif op=="divide":x/=p
            elif op=="rightdiv":x=p/x
            elif op=="square":x*=x
            elif op=="cube":x=x*x*x
            elif op=="power":
                if p.denominator!=1 or abs(p)>9 or (not x and p<=0):return None
                x=x**int(p)
            elif op=="abs":x=abs(x)
            elif op=="sqrt":
                y=F(math.isqrt(x.numerator),math.isqrt(x.denominator))
                if y*y!=x:return None
                x=y
            elif op=="floor":x=F(math.floor(x))
            elif op=="ceil":x=F(math.ceil(x))
            else:return None
            if max(x.numerator.bit_length(),x.denominator.bit_length())>512:return None
        return str(x) if abs(x)<=10**12 and x.denominator<=10**6 else None
    except (ArithmeticError,ValueError):return None

def combinations(deployed=None):
    b,p,new=deployed or (symbolic(),bridge(),image())
    old=Cell(b,p)
    model=Chain(b,p,new)
    results={}
    total={k:Counter() for k in ("legacy","checked","formula")}
    for key,s,a in cores():
        need(old.answer(s)==str(a),"core "+key)
        c={k:Counter() for k in total}
        for i,j in product(OPS,repeat=2):
            q=sentence(s,[i,j])
            expected=direct(a,[i,j])
            v,status,tree=model.prove(q)
            if v is not None:need(verify(q,tree)==v)
            direct_y=direct_text(q)
            need(direct_y==v,"same-input disagreement")
            for k,y in (("legacy",old.answer(q)),("checked",v),("formula",direct_y)):
                put(c[k],y,expected)
                put(total[k],y,expected)
        results[key]=c
    return dict(groups=results,total=total,synthetic=True,ordered_pairs=len(OPS)**2)

if __name__=="__main__":
    fn={"basic":suite,"pairs":combinations}
    print(json.dumps(fn[sys.argv[1]](),indent=2,sort_keys=True))
