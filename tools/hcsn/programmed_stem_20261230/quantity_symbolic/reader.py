"""Controlled symbol binding. Mathematical fragments are consumed by exact.Reader."""
import re
import unicodedata
from fractions import Fraction as F
if __package__:
    from .exact import (X,Y,A,B,O,Outside,parse,plus,prod,num,poly,const,need,univar,
                       project,unique_ratio,deriv,mul,power)
    from .field import Bank,image
    from .regions import cardinality
else:
    from exact import (X,Y,A,B,O,Outside,parse,plus,prod,num,poly,const,need,univar,
                       project,unique_ratio,deriv,mul,power)
    from field import Bank,image
    from regions import cardinality


def clean(text):
    need(type(text) is str and 1<=len(text)<=1400,"size")
    need(not re.search("[⁰¹²³⁴⁵⁶⁷⁸⁹]",text),"superscript")
    q=unicodedata.normalize("NFKC",text).replace("−","-").replace("×","*").replace("÷","/")
    need(not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]",q),"control")
    need(q.count("$")%2==0,"math_delimiters")
    q=re.sub(r"^\s*\(\s*\d+\s*分\s*\)\s*","",q)
    q=re.sub(r"\\(?:left|right|quad|qquad|[,;! ])","",q)
    q=re.sub(r"\\(?:mathrm|mathbf|boldsymbol)\{([^{}]+)\}",r"{\1}",q)
    q=re.sub(r"\\(?:times|cdot)","*",q)
    q=re.sub(r"\\(?:dfrac|tfrac)",r"\\frac",q)
    q=re.sub(r"\\(?:neq|ne)(?![a-zA-Z])","≠",q)
    need(not re.search(r"\d\s+\d",q),"adjacent_numbers")
    q=re.sub(r"[\s$]","",q)
    need(q.count("(")==q.count(")") and q.count("{")==q.count("}"),"delimiter")
    q=q.replace("{}^","^")
    q=re.sub(r"\{([a-zA-Z])\}(?=[_^])",r"\1",q)
    q=re.sub(r"_\{([a-zA-Z]|\d+)\}",r"_\1",q)
    q=re.sub(r"\((?:请)?用数字(?:填写答案|作答|填空)\)[。.]*$","",q)
    q=q.rstrip("。.、,_").removesuffix("()").rstrip("。.、,_")
    return q


def category(t):
    if "展开式" in t:return "coefficient"
    if "数列" in t or "公比" in t or "公差" in t:return "sequence"
    if re.search(r"概率|随机|抽取|任选|分配|排成|种不同",t):return "stochastic_or_counting"
    if "集合" in t:return "set"
    if re.search(r"抛物线|焦点|双曲线|椭圆|直线|圆锥|坐标系",t):return "geometry"
    if re.search(r"向量|\\vec|\\overrightarrow",t):return "vector"
    if re.search(r"函数|图象|切线|导数",t):return "function"
    if re.search(r"\\(?:sin|cos|tan)|三角形",t):return "trigonometry"
    if re.search(r"虚数|复数",t):return "complex"
    return "other"


def scalar(s):
    return num(parse(s,{}))


def linear_goal(equations,goal="a",letter="a"):
    need(re.fullmatch("[a-zA-Z]",letter),"variable")
    p={letter:A}
    guards=[]
    rel=[]
    for eq in equations:
        need(eq.count("=")==1,"equality")
        l,r=eq.split("=")
        rel.append(univar(plus(parse(l,p,guards),parse(r,p,guards),-1)))
    goal=parse(goal,p,guards)
    return unique_ratio(rel,list(map(univar,guards)),univar(goal),(1,))


def split_target(s):
    m=re.fullmatch(r"\\frac\{([^{}]+)\}\{([^{}]+)\}",s)
    if m:return m[1],m[2]
    return s,"1"


def sequence(t,bank):
    ap="等差数列" in t
    gp="等比数列" in t
    need(ap!=gp,"sequence_type")
    need(not re.search(r"最[大小]|单调|正数|正项|负项|不为|不同|恒成立|取值|[<>]|\\(?:ge|le|ldots)",t),
         "sequence_domain")
    decl=re.findall(r"\\\{([a-z])_n\\\}",t)
    need(len(set(decl))<=1,"multiple_series")
    letter=decl[0] if decl else "a"
    need(letter not in "qd","term_symbol")
    t=t.replace("\\{"+letter+"_n\\}","")
    t=t.replace("的前","前")
    t=re.sub(r"前(\d+)项(?:的)?和(?:为|是)",r"S_\1=",t)
    t=re.sub(r"前(\d+)项(?:的)?和",r"S_\1",t)
    t=t.replace("首项为",letter+"_1=").replace("首项是",letter+"_1=")
    t=t.replace("公差为","d=").replace("公比为","q=")
    t=t.replace("公比q","q").replace("公差d","d")
    t=t.replace("公比","q").replace("公差","d")
    t=t.replace("等于","=")
    # Explicitly consume declarations. A generic free-index condition is not an observation.
    t=t.replace("S_n","").replace("等差数列","").replace("等比数列","")
    t=t.replace("前n项和","")
    t=re.sub(r"(?<=[0-9a-z}])\.(?=[\u4e00-\u9fff])",",",t)
    t=re.sub(r"(?<=[0-9}])(?:且|又|若|已知|满足|则|求)(?=[a-zA-Z0-9\\{])",",",t)
    pieces=[x.strip(".") for x in re.split(r"[,。:、;]|若|则|已知|且|求|满足",t)]
    chunks=[]
    for s in pieces:
        s=re.sub(r"^(?:记|设|中|为|的|是|有|若|则|在|其|已知)*","",s)
        s=re.sub(r"(?:的值|为|是|的)$","",s)
        if not s:continue
        need(not re.search("[一-龥]",s),"sequence_prose")
        chunks.append(s)
    need(len(chunks)>=2,"sequence_scope")
    tail=chunks.pop().removesuffix("=")
    need("=" not in tail,"multiple_targets")
    symbols={"q" if gp else "d":Y}
    for token in set(re.findall(r"[a-zA-Z]_\d+",t)):
        w,i=token.split("_")
        need(w in (letter,"S"),"term_letter")
        symbols[token]=bank.entry(gp,w=="S",int(i))
    def value(s):
        guards=[]
        v=parse(s,symbols,guards,bank.raise_to)
        need(all(not set(g)-{B} for g in guards),"variable_denominator")
        return v
    rel=[];guards=[]
    for s in chunks:
        op="≠" if "≠" in s else "="
        need(s.count(op)==1,"sequence_statement")
        l,r=s.split(op)
        (guards if op=="≠" else rel).append(plus(value(l),value(r),-1))
    n,d=split_target(tail)
    return project(rel,guards,value(n),value(d),gp)


def coefficient(t,bank):
    need(not re.search(r"最大|最小|正整数|范围|绝对值|相同|所有实数|各不相|不同",t),"coefficient_scope")
    t=re.sub(r"^(?:已知|设|若|在|二项式|多项式)+","",t)
    need("展开式" in t,"not_expansion")
    base,spec=t.split("展开式",1)
    base=base.removesuffix("的")
    need("x" in base,"variable")
    guards=[]
    p=parse(base,{"x":X,"y":Y,"a":A},guards,bank.raise_to)
    need(not any(any(k[2]<0 for k in d) or any(k[2] for k in d) for d in guards),"parameter_denominator")
    def strip(w):
        w=re.sub(r"^(?:中|的|,|在|若|已知|该|展开式)+","",w)
        return w.rstrip("为是=的_。.")
    def coeff(w):
        w=strip(w)
        check=None
        if w=="常数项":
            check=lambda i,j:i==j==0
        elif re.fullmatch(r"(?:各项|各项的|所有项的|所有项|各项的所有)?系数(?:之|的)?和",w):
            check=lambda i,j:True
        elif re.fullmatch(r"x(?:的)?奇数次幂项(?:的)?系数(?:之|的)?和",w):
            need("y" not in base and all(k[0].denominator==1 for k in p))
            check=lambda i,j:i%2==1
        else:
            need(w.endswith("系数"),"no_coefficient_target")
            s=w[:-2].removesuffix("的").removesuffix("项").removesuffix("的")
            m=parse(s,{"x":X,"y":Y})
            need(len(m)==1 and next(iter(m.values()))==1,"target_monomial")
            r,b,_=next(iter(m))
            check=lambda i,j:i==r and j==b
        z={}
        for (i,j,k),u in p.items():
            if check(i,j):z[(0,0,k)]=z.get((0,0,k),0)+u
        return poly(z)
    if "则" in spec:
        need(spec.count("则")==1,"coefficient_clauses")
        info,goal=spec.split("则")
        info=info.rstrip(",")
        relation=re.fullmatch(r"(.+?)(?:是|为|=)([^一-龥]+)",info)
        need(relation,"coefficient_condition")
        diff=plus(coeff(relation[1]),const(scalar(relation[2])),-1)
        goal=strip(goal)
        tar=A if goal=="a" else coeff(goal)
        return unique_ratio([univar(diff)],[],univar(tar),(1,))
    return num(coeff(spec))


class Solver:
    def __init__(self,bits=None):
        self.bank=Bank(bits)
    def trace(self,text):
        kind="unknown"
        try:
            t=clean(text)
            kind=category(t)
            if kind=="sequence":value=sequence(t,self.bank)
            elif kind=="coefficient":value=coefficient(t,self.bank)
            elif kind=="set":value=cardinality(t)
            elif re.fullmatch(r"(?:求解|解方程|解|求)?[0-9x+*/^={}().\-\\]+",t):
                kind="explicit"
                u=re.sub(r"^(求解|解方程|解|求)","",t)
                if "x" in u:
                    value=linear_goal([u],goal="x",letter="x")
                else:value=scalar(u.removesuffix("="))
            else:raise Outside("unsupported_family")
            need(abs(value)<=10**12 and value.denominator<=10**6,"response_limit")
            return str(value),kind,"issued"
        except Outside as e:return None,kind,str(e)
        except (ArithmeticError,ValueError,RecursionError):return None,kind,"invalid"
    def answer(self,text):return self.trace(text)[0]
