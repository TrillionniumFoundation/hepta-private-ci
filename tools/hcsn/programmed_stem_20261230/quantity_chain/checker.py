"""Guarded certificate checking using rational equalities. Does not read action weights."""
from fractions import Fraction as F
from quantity_bridge import Cell
from .binding import normal,locate,parse
from .page import Reject,need,bound

def check_node(op,x,p,y,witness):
    """Prove the single value and every definedness condition, including lost poles."""
    if op in ("neg","inverse","times","percent","divide","plus","minus","rightsub","rightdiv"):
        need(len(witness)==6)
        a,b,c,d,n,h=witness
        need(n==a*x+b and h==c*x+d and h and n==h*y,"bad witness")
        # Independent mathematical target. A substituted row must still implement it.
        top,bottom={
            "neg":(-x,1),"inverse":(1,x),"times":(x*p,1),"percent":(x*p,100),
            "divide":(x,p),"plus":(x+p,1),"minus":(x-p,1),
            "rightsub":(p-x,1),"rightdiv":(p,x)
        }[op]
        need(bottom and top==bottom*y,"operator mismatch")
    elif op in ("power","square","cube"):
        n={"power":p,"square":2,"cube":3}[op]
        need(n.denominator==1 and -9<=n<=9 and witness==(n,))
        need(x or n>0,"undefined power")
        acc=F(1)
        for _ in range(abs(int(n))):acc*=x
        need(y*acc==1 if n<0 else y==acc)
    elif op=="abs":need(not witness and y>=0 and y*y==x*x)
    elif op=="sqrt":need(witness==(y,) and y>=0 and y*y==x)
    elif op=="floor":need(not witness and y.denominator==1 and y<=x<y+1)
    elif op=="ceil":need(not witness and y.denominator==1 and y-1<x<=y)
    else:raise Reject("unknown operator")

def number(s):
    need(type(s) is str and len(s)<=320,"size")
    q=bound(F(s))
    need(str(q)==s)
    return q

def verify(question,tree):
    """Return the certified value or None. Requires the original question, no gold."""
    try:
        s=normal(question)
        start=locate(s)
        actions=parse(s,start)
        need(actions)
        node=tree
        path=[]
        for op,v,i,j in reversed(actions):
            need(type(node) is dict and set(node)=={"left","operand","value","op","span","evidence"})
            need(node["op"]==op and node["span"]==[i,j] and number(node["operand"])==v)
            need(type(node["evidence"]) is list and len(node["evidence"])<=6)
            path.append((op,v,number(node["value"]),tuple(number(z) for z in node["evidence"])))
            node=node["left"]
        # This shares the core grammar. The leaf uses a direct, non-weighted implementation.
        leaf=Cell(None,None).answer(s[:start])
        need(leaf is not None and node=={"op":"core","span":[0,start],"value":leaf},"leaf")
        x=number(leaf)
        for op,v,y,w in reversed(path):
            check_node(op,x,v,y,w)
            x=y
        need(abs(x)<=10**12 and x.denominator<=10**6,"output_limit")
        return str(x)
    except (ValueError,ArithmeticError,TypeError,IndexError,KeyError,RecursionError):return None
