"""Exact counts for intersections in a small typed fragment."""
import math
import re
from fractions import Fraction as F
if __package__:
    from .exact import (X,Y,A,O,need,Outside,parse,plus,num,const,real_count,remove,deriv,
                       univar,poly,checked)
else:
    from exact import (X,Y,A,O,need,Outside,parse,plus,num,const,real_count,remove,deriv,
                       univar,poly,checked)


def scalar(text):
    return num(parse(text,{}))


def finite(body):
    if r"\mid" in body or "|" in body:return None
    items=body.split(",")
    need(1<=len(items)<=64,"set_size")
    return set(map(scalar,items))


def predicates(s,arity):
    v,body=s.split(":",1)
    need(v==("x" if arity==1 else "(x,y)"),"set_variables")
    return body.split(",")


def holds(test,point):
    parts=re.split(r"(<=|>=|=|<|>|≠)",test)
    need(3<=len(parts)<=5 and len(parts)%2==1,"predicate_shape")
    values=[num(parse(t,{k:const(v) for k,v in point.items()})) for t in parts[::2]]
    comparisons=[a<=b if op=="<=" else a>=b if op==">=" else a<b if op=="<" else
                 a>b if op==">" else a!=b if op=="≠" else a==b
                 for a,b,op in zip(values,values[1:],parts[1::2])]
    return all(comparisons)


def contains(description,value):
    parts=predicates(description,1)
    if len(parts)==2 and parts[0].startswith("x=") and parts[1] in ("n∈N","n∈N+","n∈Z"):
        p=parse(parts[0][2:],{"n":X})
        need(not set(p)-{(0,0,0),(1,0,0)},"not_linear")
        b=p.get((0,0,0),F(0));k=p.get((1,0,0),F(0))
        need(k)
        v=(value-b)/k
        # N convention at zero varies across books. No hidden convention.
        if v==0 and parts[1]=="n∈N":raise Outside("ambiguous_naturals")
        return v.denominator==1 and (parts[1]=="n∈Z" or v>0)
    return all(holds(p,{"x":value}) for p in parts)


def count_pairs(clauses):
    names={}
    expressions=[]
    for c in clauses:
        for text in predicates(c,2):
            m=re.fullmatch(r"([xy])∈(N\+|Z)",text)
            if m:
                need(m[1] not in names,"duplicate_domain")
                names[m[1]]=m[2]
            else:expressions.append(text)
    if names:
        need(set(names)=={"x","y"},"incomplete_domain")
        # A radial cap or positive-index sum supplies a finite enumeration box.
        limit=None
        for t in expressions:
            s=t.replace("^{2}","^2")
            if re.fullmatch(r"(?:x\^2\+y\^2|y\^2\+x\^2)(?:<=|<|=)\d{1,5}",s):
                limit=math.isqrt(int(re.search(r"\d+$",s)[0]))
            if set(names.values())=={"N+"} and re.fullmatch(r"(?:x\+y|y\+x)(?:<=|<|=)\d{1,3}",s):
                limit=int(re.search(r"\d+$",s)[0])
        need(limit is not None and limit<=64,"need_bounded_lattice")
        table=[]
        for t in expressions:
            items=re.split(r"(>=|<=|=|<|>|≠)",t)
            need(len(items)==3,"lattice_predicate")
            terms=[]
            for s in items[::2]:
                p=parse(s,{"x":X,"y":Y})
                need(all(i>=0 and j>=0 and i.denominator==j.denominator==1 for i,j,k in p))
                terms.append([(int(i),int(j),w) for (i,j,k),w in p.items()])
            table.append((items[1],terms))
        count=0
        for x in range(1 if names["x"]=="N+" else -limit,limit+1):
            for y in range(1 if names["y"]=="N+" else -limit,limit+1):
                for op,(p,q) in table:
                    a,b=[sum(w*x**i*y**j for i,j,w in z) for z in (p,q)]
                    yes={"=":a==b,">":a>b,"<":a<b,">=":a>=b,"<=":a<=b,"≠":a!=b}[op]
                    if not yes:break
                else:count+=1
        return count
    # Eliminate y on a polynomial graph over the reals. Distinct x values = distinct pairs.
    need(len(expressions)==2 and all(t.count("=")==1 and not re.search("[<>≠]",t) for t in expressions))
    for i,t in enumerate(expressions):
        if (t.startswith("y=") or t.endswith("=y")) and t.count("y")==1:
            guards=[]
            fn=parse(t[2:] if t.startswith("y=") else t[:-2],{"x":A},guards)
            l,r=expressions[1-i].split("=")
            left=parse(l,{"x":A,"y":fn},guards)
            right=parse(r,{"x":A,"y":fn},guards)
            need(not guards,"graph_divisor")
            eq=univar(plus(left,right,-1))
            need(eq,"infinite_intersection")
            return real_count(remove(eq,deriv(eq)))
    raise Outside("need_real_graph")


def cardinality(t):
    t=re.sub(r"\\(?:leqslant|leq|le)(?![a-z])","<=",t)
    t=t.replace(r"\leqslant","<=").replace(r"\geqslant",">=").replace(r"\geq",">=").replace(r"\leq","<=")
    t=t.replace(r"\in","∈").replace("{N}^{*}","N+").replace("N^{*}","N+")
    t=t.replace("{Z}","Z").replace("{N}","N").replace("x,y∈N+","x∈N+,y∈N+")
    t=t.replace(r"\mid",":").replace("|",":")
    t=t.replace("集合","")
    parts=t.split("则")
    need(len(parts)==2,"set_scope")
    setup,request=parts
    setup=re.sub("^(?:已知|设|若)+","",setup)
    definitions={}
    while True:
        m=re.match(r"([A-Z])=\\\{(.+?)\\\}(?:,|$)",setup)
        if not m:break
        name,body=m.groups()
        need(name not in definitions,"duplicate_set")
        definitions[name]=body
        setup=setup[m.end():]
    if setup:
        m=re.fullmatch(r"([A-Z])=([A-Z](?:\\cap[A-Z])+),?",setup)
        need(m and m[1] not in definitions and request.startswith(m[1]),"unparsed_set")
        request=m[2]+request[1:]
    m=re.fullmatch(r"([A-Z](?:\\cap[A-Z])*)(?:中|的|中的)?(元素的个数|元素个数|子集共有)(?:为|是|等于|个)?",request)
    need(m,"set_query")
    keys=m[1].split(r"\cap")
    need(set(keys)==set(definitions) and len(keys)==len(definitions),"set_scope")
    bodies=[definitions[k] for k in keys]
    if all(s.startswith("(x,y):") for s in bodies):n=count_pairs(bodies)
    else:
        literals=[finite(x) for x in bodies if ":" not in x]
        need(literals,"need_finite_carrier")
        elems=set.intersection(*literals)
        n=sum(all(contains(u,x) for u in bodies if ":" in u) for x in elems)
    return F(2**n if m[2]=="子集共有" else n)
