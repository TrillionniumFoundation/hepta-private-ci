"""Independent exact domain and certificate checks for routed operators."""
from fractions import Fraction as F
import itertools,re
from quantity_symbolic.exact import (A,B,O,X,Y,Outside,need,poly,parse,const,mono,minus,
    plus,mul,num,univar,deriv,evaluate,unique_ratio,square_root,divmod1,checked)

LIM=4096
OP=r"[a-zA-Z0-9+\-./*|^(){}\\:'√]+"
REL=r"[a-zA-Z0-9+\-./*|^(){}\\='<≥≤>√]+"


def parts(s,pattern=OP):
    return [m.group(0).strip(".") for m in re.finditer(pattern,s) if m.group(0).strip(".")]

def only(xs):
    need(len(xs)==1,"not_single")
    return xs[0]

def one(xs):
    vs=set(xs)
    need(len(vs)==1,"not_unique")
    return vs.pop()

def qvalue(t,names,allow_number=False):
    candidates=[v for v in parts(t) if allow_number or any(k in v for k in names)]
    q=only(candidates)
    return num(parse(q,{k:const(v) for k,v in names.items()}))

def sides(s):
    need(s.count("=")==1,"equation")
    return s.split("=")

def equation(s,names):
    guards=[]
    l,r=sides(s)
    result=plus(parse(l,names,guards),parse(r,names,guards),-1)
    need(all(not set(p)-{B} and p for p in guards),"symbolic_divisor")
    return result

def numeric(s):
    if "√" in s:
        s=re.sub(r"√([0-9]+)",r"\\sqrt{\1}",s)
        need("√" not in s)
    return num(parse(s,{}))

def quote(s,names):
    guards=[]
    p=parse(s,names,guards)
    need(all(not set(v)-{B} and v for v in guards),"variable_domain")
    return p

def u(s,letter="x"):
    return univar(quote(s,{letter:A}))

def Eq(s,k="x"):
    return univar(equation(s,{k:A}))

def root(p):
    need(len(p)==2,"not_linear")
    return -p[0]/p[1]

def quadratic(p):
    if len(p)==2:return (root(p),)
    need(len(p)==3,"degree")
    c,b,a=p
    d=square_root(b*b-4*a*c)
    return tuple(sorted({(-b-d)/(2*a),(-b+d)/(2*a)}))

def direct4(q):
    # Evaluate literal magnitudes only, all visible numbers must belong to the same expression.
    def repl(m):return "("+str(abs(numeric(m[1])))+")"
    t=q.replace("[","(").replace("]",")")
    s=only([v for v in parts(t) if re.search("[0-9]",v)])
    need(not re.search("[a-zA-Z]",s) and len(re.findall("[0-9]",s))>=2,"literal")
    need(re.fullmatch(r"(?:计算|求|算式|试求|试问|求出|请问|算算|问|若|则|数值|已知|式子|算一算|多项式|[: ,])*",t.split(s,1)[0]),"prose")
    need(re.fullmatch(r"(?:计算|之|的|值|结果|为何|为|多少|是|等于|几|何|,)*",t.split(s,1)[1]),"prose")
    return numeric(re.sub(r"\|([^|]+)\|",repl,s))

def unknown(s):
    xs=parts(s,REL)
    left=only([x for x in xs if "=" in x])
    need(not re.search(r"无解|任意|范围|至少|至多|取值|因式|根|常数|最大|最小",s))
    letter=only(list(set(re.findall("[a-z]",left))))
    need(letter in "abckmn")
    exprs=[x for x in xs if x!=left]
    need(all(v==letter for v in exprs),"query")
    need(re.search(r"(?:求|若|设|使|试问|则)"+letter,s) or s.endswith(letter+"的值为何") or s.endswith(letter+"为何"))
    return unique_ratio([Eq(left,letter)],[],(F(0),F(1)),(F(1),))


def integer_count(text):
    statement=only([v for v in parts(text,REL) if re.search("[<≤>≥]",v)])
    need(not re.search(r"之和|的和|公因|几率|最小|最大|余数|每|奇数|偶数|自然数|非负|负整数|不同|区间",text),"integer_target")
    need("=" not in text and not re.search("并且|同时|或者|且|不等于",text),"multiple_constraints")
    need("整数" in text and re.search("几个|个数|多少|几|共有",text),"integer_target")
    split=re.split("([<≤>≥])",statement)
    need(3<=len(split)<=7)
    def criterion(p):
        if p.startswith("|") and p.endswith("|"):return (u(p[1:-1]),True)
        return (u(p),False)
    pieces=list(map(criterion,split[::2]))
    need(any(len(p)>1 for p,a in pieces))
    # Every sign and relation is constant off all roots of P_i, P_i+P_j and P_i-P_j.
    polys=[p for p,a in pieces]
    for (p,ap),(q,aq) in zip(pieces,pieces[1:]):
        for scale in (-1,1):
            z=[(p[j] if j<len(p) else 0)+scale*(q[j] if j<len(q) else 0) for j in range(max(len(p),len(q)))]
            while z and z[-1]==0:z.pop()
            polys.append(z)
    Bnd=max([0]+[abs(t/p[-1]) for p in polys if len(p)>1 for t in p[:-1]])
    limit=2+int(Bnd)
    need(limit<=LIM,"integer_budget")
    def ok(i):
        if "正整数" in text and i<=0:return False
        vals=[abs(evaluate(p,i)) if ap else evaluate(p,i) for p,ap in pieces]
        return all({"<":a<b,">":a>b,"≤":a<=b,"≥":a>=b}[c]
                   for a,b,c in zip(vals,vals[1:],split[1::2]))
    need(not ok(limit) and not ok(-limit),"unbounded")
    return F(sum(ok(i) for i in range(-limit+1,limit)))


def line(s,leftonly=False):
    p=quote(s,{"x":X,"y":Y}) if leftonly else equation(s,{"x":X,"y":Y})
    need(not set(p)-{B,(1,0,0),(0,1,0)},"nonlinear")
    return p.get((1,0,0),F(0)),p.get((0,1,0),F(0)),p.get(B,F(0))

def intersection(p,q):
    a,b,c=p
    u,v,w=q
    delta=a*v-b*u
    need(delta,"parallel")
    x=(b*w-c*v)/delta
    y=(u*c-a*w)/delta
    need(a*x+b*y+c==u*x+v*y+w==0)
    return x,y

def certified_lp(s,maximise):
    need(not re.search(r"整数|严格|[<>]|不同|或|分别|取值范围|区间|正数|非负|正实数|负数|最小.*最大|最大.*最小",s),"lp_domain")
    need(s.count("=")==1,"extra_equality")
    objective=only(re.findall(r"[fgh]\(x,y\)=([xy0-9+\-*/^.()]+)",s))
    a,b,k=line(objective,True)
    need(a or b)
    direction=1 if maximise else -1
    dx,dy=direction*a,direction*b
    constraints=[]
    for item in parts(s,REL):
        if "≤" not in item and "≥" not in item:continue
        tokens=re.split("([≤≥])",item)
        for f,rel,g in zip(tokens[::2],tokens[1::2],tokens[2::2]):
            l,r=(f,g) if rel=="≤" else (g,f)
            u,v,t=line(l+"="+r)
            constraints.append((u,v,-t))
    need(sum(s.count(c) for c in "≤≥")==len(constraints),"constraint_count")
    need("象限" not in s,"open_quadrant")
    need(2<=len(constraints)<=20,"lp_size")
    for (u,v,r),(m,n,t) in itertools.combinations(constraints,2):
        det=u*n-m*v
        if not det:continue
        x,y=intersection((u,v,-r),(m,n,-t))
        if any(l*x+w*y>z for l,w,z in constraints):continue
        c=(dx*n-dy*m)/det
        d=(dy*u-dx*v)/det
        if c<0 or d<0:continue
        need(c*u+d*m==dx and c*v+d*n==dy)
        val=a*x+b*y+k
        need(direction*(val-k)==c*r+d*t)
        return val
    raise Outside("no_dual_certificate")


def numbered(s):
    if re.fullmatch(r"\d{1,4}",s):return int(s)
    digits="零一二三四五六七八九"
    if len(s)==1 and s in digits:return digits.index(s)
    if re.fullmatch("[一二三四五六七八九]?十[一二三四五六七八九]?",s):
        a,b=s.split("十")
        return (digits.index(a) if a else 1)*10+(digits.index(b) if b else 0)
    raise Outside("ordinal")


def progress(s,bank):
    from quantity_symbolic.exact import project
    gp="等比" in s
    need(("等差" in s)!=gp and not re.search("正数|奇数|偶数|递|不同|最大|最小|有几项|相同|增加|省略",s))
    n=r"([0-9一二三四五六七八九十]+)"
    slot=r"(?:第"+n+r"项|前"+n+r"项(?:的|之)?和|首项|公差|公比)"
    def basis(m):
        if m[0] in ("公比","公差"):
            need(gp==(m[0]=="公比"))
            return Y
        return bank.entry(gp,bool(m[2]),numbered(m[1] or m[2] or "一"))
    pieces=list(re.finditer(slot,s))
    need(len(pieces)>=2,"ordinal")
    eqs=[]
    pending=[]
    last=0
    query=None
    for j,m in enumerate(pieces):
        interval=s[last:m.start()]
        need(not re.search(r"\d|[a-zA-Z]|之积|乘|差为|倍|比第|少|多",interval),"extra_quantity")
        p=basis(m)
        last=m.end()
        if j==len(pieces)-1:
            need(not pending and not re.search(r"[0-9]|[+*/-]|倍|之积",s[last:]))
            query=p
            break
        pending.append(p)
        gap=s[last:pieces[j+1].start()]
        rel=re.match(r"((?:的和|之和)?)(?:为|是|等于|=)([+-]?\d+(?:\.\d+)?(?:/\d+)?)",gap)
        if rel:
            need(len(pending)==1 or rel[1],"missing_sum")
            z={}
            for value in pending:z=plus(z,value)
            eqs.append(plus(z,const(F(rel[2])),-1))
            pending=[]
            last+=rel.end()
        else:need(gap in (",","及","和","与","+","与其"),"series_relation")
    need(query is not None and eqs and not pending,"series_scope")
    return project(eqs,[],query,O,gp)


def triple(s):
    need(not re.search("正数|整数|范围|皆|递增|递减|负数|任意",s))
    need("等比" in s and "等差" not in s and re.search(r"(?:之和|的和|和为|总和)",s))
    seq=re.findall(r"([a-z0-9+\-*/^]+),([a-z0-9+\-*/^]+),([a-z0-9+\-*/^]+)",s)
    raw=only(seq)
    need(len(re.findall(r"\d+",s))==sum(len(re.findall(r"\d+",t)) for t in raw))
    letter=only(list(set(re.findall("[a-z]","".join(raw)))))
    l,m,r=(quote(t,{letter:A}) for t in raw)
    return unique_ratio([univar(plus(mul(l,r),mul(m,m),-1))],
                        list(map(univar,[l,m,r])),univar(plus(l,plus(m,r))),(F(1),))
