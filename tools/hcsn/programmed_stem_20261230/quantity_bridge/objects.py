"""Polynomial prompts, roots and analytic geometry. All answers require a typed target."""
import re,itertools
from fractions import Fraction as F
from quantity_symbolic.exact import (A,B,O,X,Y,Outside,need,poly,parse,const,mono,minus,
    plus,mul,num,univar,deriv,evaluate,unique_ratio,square_root,divmod1,checked,add,prod)
from .algebra import (u,Eq,only,one,parts,qvalue,REL,OP,quote,equation,root,
                      quadratic,line,intersection,numeric,sides)


def formulae(s):
    return [x for x in parts(s,REL) if "=" in x and x[-1]!="=" and not x.startswith("=")]


def target(s):
    sep=list(re.finditer(r"则|试求|求出|求|试问",s))
    need(sep,"target")
    at=sep[-1]
    return s[:at.start()],s[at.end():]


def coeff(s,bank):
    need(not re.search(r"奇数|偶数|非零|常数项|第|绝对值|正项|负项|二次项|一次项|所有正|平方和",s))
    t,rest=s.split("展开",1)
    v=only([x for x in parts(t) if "x" in x])
    need(not re.search("[a-z]",rest),"specific_coefficient")
    guards=[]
    f=univar(parse(v,{"x":A},guards,bank.raise_to))
    need(all(not set(p)-{B} and p for p in guards),"symbolic_divisor")
    return evaluate(f,1)


def roots(s):
    need(not re.search(r"异于|小于|大于|某根|重根|同号|异号|相同|相等|非实|范围|复数|有几",s))
    need(len(formulae(s))==1 and not re.search("[<>≤≥]",re.sub("[ab][<>][ab]","",s)))
    eq=only([v for v in formulae(s) if "x" in v])
    p=Eq(eq)
    r=quadratic(p)
    need(len(r)==2 and "a" in s and "b" in s)
    if "整数" in s:need(all(k.denominator==1 for k in r))
    expression=s.split("则")[-1]
    if expression==s:expression=s.split(",")[-1]
    values=[]
    for a,b in (r,r[::-1]):
        if re.search("a>b|b<a",s) and a<=b:continue
        if re.search("a<b|b>a",s) and a>=b:continue
        values.append(qvalue(expression,dict(a=a,b=b)))
    return one(values)


def completed(s):
    original,goal=target(s)
    eqs=formulae(original)
    need(len(eqs)==2 and "x" in eqs[0] and not any(k in eqs[0] for k in "ab"),"square_form")
    p=Eq(eqs[0])
    need(len(p)==3)
    l,r=sides(eqs[1])
    m=re.fullmatch(r"\(x([+-])a\)\^(?:2|\{2\})",l)
    need(m and "x" not in r)
    c,b,a=p
    shift=b/(2*a)
    av=shift if m[1]=="+" else -shift
    eq=plus(quote(r,{"b":A}),const(shift*shift-c/a),-1)
    bv=root(univar(eq))
    if "整数" in s:need(av.denominator==bv.denominator==1)
    return qvalue(goal,dict(a=av,b=bv))


def critical(s):
    if "整数" in s and "开口" in s:
        eq=only(formulae(s))
        l,r=sides(eq)
        need(l in ("f(x)","y") and "n" in r and re.search(r"几个|多少|个数",s))
        p=quote(r,{"x":X,"n":A})
        need(max(k[0] for k in p)==2)
        a=univar(poly({(0,0,k):v for (i,j,k),v in p.items() if i==2}))
        need("向下" in s and len(a)==3 and a[-1]>0)
        from .algebra import integer_count
        t="".join(("+" if c>=0 else "")+str(c.numerator)+("*x^"+str(i) if i else "")
                  for i,c in enumerate(a) if c)
        need(all(y.denominator==1 for y in a))
        return integer_count(t+"<0的整数有几个")
    prefix,goal=target(s)
    expr=only([sides(x)[1] for x in formulae(prefix) if x.startswith(("f(x)=","y="))])
    need("顶点" in prefix and not re.search("[<>≤≥]|区间|范围",s))
    h,k=only(re.findall(r"\(([+-]?\d+|[a-z]),([+-]?\d+|[a-z])\)",prefix))
    param=set(re.findall("[a-wyz]",expr))
    if param:
        var=only(list(param))
        need(re.fullmatch(r"[+-]?\d+",h))
        t=quote(expr,{"x":X,var:A})
        relation={}
        for (i,j,z),v in t.items():
            if i:
                need(1<=i<=2)
                relation=plus(relation,mono(a=z,w=v*i*F(h)**(int(i)-1)))
        val=root(univar(relation))
        p=univar(quote(expr,{"x":A,var:const(val)}))
    else:p=u(expr)
    need(len(p)==3)
    c,b,a=p
    xv=-b/(2*a);yv=evaluate(p,xv)
    sym={}
    for name,expected in [(h,xv),(k,yv)]:
        if name.isalpha():
            need(name not in sym or sym[name]==expected)
            sym[name]=expected
        else:need(F(name)==expected)
    if "最小" in goal:need(a>0 and "最大" not in goal);return yv
    if "最大" in goal:need(a<0);return yv
    return qvalue(goal,sym)


def factor(s):
    need("整数" in s and not re.search("正整数|不同|[<>]|负整数",s))
    pieces=[v for v in parts(s) if "x" in v]
    need(len(pieces)==2,"factor_scope")
    lhs,rhs=pieces
    p=u(lhs)
    shape=re.fullmatch(r"\(([0-9]*)x([+-])a\)\(bx[+-]c\)",rhs)
    need(len(p)==3 and shape,"factor_form")
    scale=F(shape[1] or "1")
    need(scale)
    a_sign=1 if shape[2]=="+" else -1
    c_sign=1 if rhs[-3]=="+" else -1
    goal=s.split("则")[-1] if "则" in s else s.split(",")[-1]
    if goal==s:
        target_text=only([x for x in parts(s) if "a" in x and "x" not in x])
    else:target_text=goal
    results=[]
    for rt in quadratic(p):
        a=-scale*a_sign*rt
        b=p[2]/scale
        c=c_sign*(p[1]-a*a_sign*b)/scale
        if any(x.denominator!=1 for x in (a,b,c)):continue
        need(univar(quote(rhs,{"x":A,"a":const(a),"b":const(b),"c":const(c)}))==p)
        results.append(qvalue(target_text,dict(a=a,b=b,c=c)))
    return one(results)


def residues(s):
    # Explicit dividend or previous congruence mod Q may be reduced mod H if H divides Q.
    expressions=parts(s,REL)
    p=None
    definition=[f for f in expressions if f.startswith("f(x)=")]
    if definition:p=u(sides(only(definition))[1])
    divisors=re.findall(r"除以([0-9x^()+*\-/{.}]+)",s)
    need(divisors,"division_scope")
    requested=u(divisors[-1].rstrip("."))
    need(len(requested)>=2)
    if p is None and len(divisors)==2:
        q=u(divisors[0].rstrip("."))
        r=only(re.findall(r"余式(?:为|是)([0-9x+^()*\-./{}]+)",s))
        r=u(r.rstrip("."))
        need(len(r)<len(q),"remainder_degree")
        if "商式" in s:
            quotient=u(only(re.findall(r"商式(?:为|是)([0-9x+^()*\-./{}]+)",s)))
            p=add(prod(q,quotient),r)
        else:
            need(not divmod1(q,requested)[1],"nondividing_modulus")
            p=r
    if p is not None:
        need(not definition or len(divisors)==1)
        q,r=divmod1(p,requested)
        need(add(prod(q,requested),r)==p)
        if "ax+b" in s:
            need(len(r)<=2)
            b,a=(r+(F(0),F(0)))[:2]
            return qvalue(s.split("则")[-1],dict(a=a,b=b))
        need(len(r)<=1 and not re.search("系数|商式|之和",s))
        return r[0] if r else F(0)
    if len(requested)==2:
        point=root(requested)
        main=s.split("除以")[0]
        if re.search(r"f\([^)]*x[^)]*\)",main):
            # A remainder mod x-t gives a linear observation of function values at t.
            stem=only([x for x in parts(main) if "f(" in x])
            observations={}
            def value(m):
                loc=evaluate(u(m[1]),point)
                name=observations.setdefault(loc,chr(117+len(observations)))
                need(len(observations)<=2,"many_taps")
                return name
            f=re.sub(r"f\(([^()]+)\)",value,stem)
            observed=only(re.findall(r"余式(?:是|为|=)([+\-]?[0-9]+(?:/[0-9]+)?)",s))
            ask=F(only(re.findall(r"f\(([+\-]?\d+)\)",s.split("除以")[-1])))
            need(ask in observations)
            rel=equation(f+"="+observed,{"x":const(point),observations[ask]:A})
            return root(univar(rel))
        known={}
        for term in expressions:
            if term.count("=")<1:continue
            chain=term.split("=")
            if not re.fullmatch("[+-]?[0-9]+",chain[-1]):continue
            for name in chain[:-1]:
                m=re.fullmatch(r"f\(([+-]?\d+)\)",name)
                need(m,"nonconstant_constraint")
                at=F(m[1])
                value=F(chain[-1])
                need(at not in known or known[at]==value)
                known[at]=value
        need(point in known and "余式" in s and "商式" not in s,"unbound_value")
        return known[point]
    # Reduce an affine-in-parameters dividend coefficient-by-coefficient.
    if all(c in s for c in ("a","b")) and len(divisors)==1:
        dividend=only([v for v in parts(s.split("除以")[0]) if "x" in v])
        p=quote(dividend,{"x":X,"a":Y,"b":A})
        r=u(only(re.findall(r"余式(?:为|是)([0-9x+^()*\-./{}]+)",s)))
        need(len(r)<len(requested))
        constraints=[(F(0),F(0),-(r[j] if j<len(r) else F(0))) for j in range(len(requested)-1)]
        for (i,j,k),value in p.items():
            need(i.denominator==1 and i>=0 and (j,k) in ((0,0),(1,0),(0,1)))
            rem=divmod1((F(0),)*int(i)+(F(1),),requested)[1]
            for row,weight in enumerate(rem):
                a,b,c=constraints[row]
                c+=weight*value if not (j or k) else 0
                constraints[row]=(a+weight*value*j,b+weight*value*k,c)
        for left,right in itertools.combinations(constraints,2):
            if left[0]*right[1]==left[1]*right[0]:continue
            a,b=intersection(left,right)
            need(all(v*a+w*b+c==0 for v,w,c in constraints),"inconsistent")
            return qvalue(s.split("则")[-1],dict(a=a,b=b))
    raise Outside("no_dividend")


def pair_function(s):
    prefix,goal=target(s)
    fs=formulae(prefix)
    need(len(fs)==2)
    lower={}
    for eq in fs:
        l,r=sides(eq)
        need(l in ("f(x)+g(x)","f(x)-g(x)"))
        lower[l[4]]=u(r)
    need(set(lower)=={"+","-"})
    def at(m):
        a,b=evaluate(lower["+"],F(m[2])),evaluate(lower["-"],F(m[2]))
        return "("+str((a+b if m[1]=="f" else a-b)/2)+")"
    term=only([x for x in parts(goal) if "f" in x or "g" in x])
    return numeric(re.sub(r"([fg])\(([+-]?[0-9]+)\)",at,term))


def radius(s):
    need(not re.search("最|面积|半圆|弧|平行|圆周长|切|两圆",s))
    v=only([v for v in formulae(s) if "x" in v and "y" in v])
    p=equation(v,{"x":X,"y":Y})
    need(not set(p)-{(2,0,0),(0,2,0),(1,0,0),(0,1,0),B})
    a=p.get((2,0,0));b=p.get((0,2,0));need(a and a==b)
    h=-p.get((1,0,0),F(0))/(2*a)
    k=-p.get((0,1,0),F(0))/(2*a)
    r=square_root(h*h+k*k-p.get(B,F(0))/a)
    need(r>0)
    need(not ("直径" in s and "半径" in s))
    if "直径" in s:return 2*r
    if "半径" in s:return r
    raise Outside("circle_goal")


def slope_sum(s):
    need("和" in s and re.search(r"y(?:轴)?截距",s))
    eq=only(formulae(s))
    u,v,c=line(eq)
    need(v)
    return -(u+c)/v


def graph(s):
    need(not re.search(r"[<>≤≥]|最大|最小|不存在|另一个",s))
    need(re.search(r"过|图形上|图形.*点|通过",s),"no_passage")
    x,y=only(re.findall(r"\(([+-]?\d+),([+-]?\d+)\)",s))
    eq=only(formulae(s))
    var=only(list(set(re.findall("[abck]",eq))))
    p=univar(equation(eq,{"x":const(F(x)),"y":const(F(y)),var:A}))
    goal=s.split(",")[-1]
    return qvalue(goal,{var:root(p)})


def line_point(s):
    need("交点" in s or "经过" in s or "通过" in s or "交于" in s)
    x,y=only(re.findall(r"\(([a-z]|[+-]?\d+),([a-z]|[+-]?\d+)\)",s))
    eqs=formulae(s)
    need(len(eqs)==2)
    names=sorted(set(re.findall("[abck]",s)))
    need(len(names)==2)
    a,b=names
    coeff={a:X,b:Y}
    need(all(t in coeff or not t.isalpha() for t in (x,y)))
    ax,ay=[coeff[t] if t.isalpha() else const(F(t)) for t in (x,y)]
    mapping={"x":ax,"y":ay,**coeff}
    p,q=[equation(eq,mapping) for eq in eqs]
    for r in (p,q):need(not set(r)-{B,(1,0,0),(0,1,0)})
    def entries(z):return tuple(z.get(k,F(0)) for k in ((1,0,0),(0,1,0),B))
    first,second=intersection(entries(p),entries(q))
    need(not "整数" in s or first.denominator==second.denominator==1)
    return qvalue(s.split(",")[-1],{a:first,b:second})


def parallel(s):
    points=re.findall(r"\(([+-]?[a0-9]+),([+-]?[a0-9]+)\)",s)
    need(len(points)==2)
    eq=only(formulae(s))
    need(eq.startswith("y="))
    coords=[[quote(t,{"a":A}) for t in pt] for pt in points]
    dx,dy=[plus(coords[1][i],coords[0][i],-1) for i in range(2)]
    fn=quote(sides(eq)[1],{"x":X,"a":A})
    need(all(i<=1 for i,j,k in fn))
    slope=poly({(0,0,k):v for (i,j,k),v in fn.items() if i==1})
    rel=univar(plus(dy,mul(dx,slope),-1))
    need(s.split(",")[-1].strip("则=?为何")=="a","goal")
    a=root(rel)
    need(evaluate(univar(dx),a))
    first=evaluate(univar(quote(sides(eq)[1],{"x":coords[0][0],"a":A})),a)
    need(first!=evaluate(univar(coords[0][1]),a),"same_line")
    return a


def derivative_transfer(s):
    given=only(re.findall(r"([fgh])'\(([+\-]?[0-9]+)\)=([+\-]?[0-9]+)",s))
    reference,loc,v=given
    output,position=only(re.findall(r"([fgh])'\(([+\-]?[0-9]+)\)=(?![+\-0-9])",s))
    need(loc==position and output!=reference)
    relation=only([v for v in formulae(s) if v.startswith(output+"(x)=")])
    expr=sides(relation)[1].replace(reference+"(x)","u")
    p=quote(expr,{"x":X,"u":Y})
    # Need a known derivative only, so no u-dependent coefficient in the x derivative.
    total=F(0)
    for (i,j,k),w in p.items():
        need(not k and j in (0,1) and i>=0 and i.denominator==1 and i*j==0)
        if i:total+=w*i*F(loc)**(int(i)-1)
        if j:total+=w*F(v)
    return total
