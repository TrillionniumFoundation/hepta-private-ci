"""Turn one observed question into a verifiable, bounded expression program."""
import re
from quantity_symbolic.exact import need,checked,Outside,univar,plus,mul
from .field import Page,CONFIGURATION
from .syntax import tokens,pratt,stack,name
from .frames import read
from .kernel import run,scalar
from .reduce import BASES,solve,ident

class Program:
    def __init__(self,page):
        self.page=page
        self.cfg=CONFIGURATION if page is None else page.cfg
        self.variables={}
        self.log=[]

    def term(self,expr):
        lex=tokens(expr,self.cfg)
        code=stack(lex) if self.page is None else pratt(lex,self.page)
        return self.polynomial(code)

    def polynomial(self,code):
        need(len(code)<=self.cfg[9],"nodes")
        for v in code:
            if name(v) and v not in self.variables:
                need(len(self.variables)<self.cfg[4],"variables")
                self.variables[v]=BASES[len(self.variables)]
        y=run(code,self.variables,self.page,self.cfg)
        self.log.append(dict(program=list(code),n=ident(y.n),d=ident(y.d),holes=list(map(ident,y.poles))))
        return y

    def numeric(self,expr):
        z=self.term(expr)
        need(not self.variables,"unbound_variable")
        return scalar(z)

    def equations(self,left,right,kind):
        parts=re.split(r",?(?:并且|且满足|且|满足|同时),?|,",left)
        need(1<=len(parts)<=self.cfg[5] and all(parts),"clause_count")
        polynomials=[]
        guards=[]
        for clause in parts:
            terms=clause.split("=")
            need(2<=len(terms)<=4 and all(terms),"equation")
            if len(terms)==2 and terms[-1]=="0":
                from .zero import branches
                lex=tokens(terms[0],self.cfg)
                code=stack(lex) if self.page is None else pratt(lex,self.page)
                need(len(code)<=self.cfg[9],"nodes")
                pieces=branches(code,self.page)
                if pieces:
                    self.log.append(dict(sum_zero=list(code),components=len(pieces)))
                    for part in pieces:
                        v=self.polynomial(part)
                        polynomials.append(v.n)
                        guards.extend(v.poles)
                    continue
            vals=[self.term(x) for x in terms]
            for a,b in zip(vals,vals[1:]):
                polynomials.append(plus(mul(a.n,b.d),mul(a.d,b.n),-1))
            for v in vals:guards.extend(v.poles)
        if not right:
            need(len(self.variables)==1,"missing_query")
            right=next(iter(self.variables))
        previous=len(self.variables)
        expr=self.term(right)
        need(len(self.variables)==previous>0,"fresh_variable")
        return solve(polynomials,guards,expr,tuple(self.variables.values()),kind,self.cfg)

    def roots(self,left,right,kind):
        need(right and "相等" not in left and "不同" not in left,"root_scope")
        prefix=re.fullmatch(r"([a-zαβ])[和与,]([a-zαβ])(?:是|为)(?:一元二次)?方程([^一-龥]+?)(?:的)?(?:两个根|两根|两个实根|两个解)",left)
        if prefix:left=prefix[3]+"的两根为"+prefix[1]+","+prefix[2]
        m=re.fullmatch(r"(?:一元二次)?(?:方程)?([^一-龥]+?)(?:的)?(?:两根|两个根|两个实根|两个解)(?:为|是)?([a-zαβ])[和与,]([a-zαβ])",left)
        need(m and m[2]!=m[3],"root_form")
        eq=m[1]
        need(eq.count("=")==1)
        lhs,rhs=[self.term(z) for z in eq.split("=")]
        need(len(self.variables)==1 and not lhs.poles and not rhs.poles)
        poly=univar(plus(mul(lhs.n,rhs.d),mul(lhs.d,rhs.n),-1),0)
        need(len(poly)==3,"quadratic")
        c,b,a=poly
        need(b*b>=4*a*c,"complex")
        self.variables={}
        r,s=m[2],m[3]
        facts=r+"+"+s+"="+str(-b/a)+","+r+"*"+s+"="+str(c/a)
        return self.equations(facts,right,kind)

    def function(self,left,right):
        m=re.fullmatch(r"(?:函数)?([fgh])\(([a-z])\)=([^一-龥=,]+)",left)
        need(m and right,"function_form")
        name,letter,fn=m.groups()
        need(len(fn)<=100 and name!=letter and not re.search(name+r"\(",fn),"nesting")
        self.term(fn)
        need(set(self.variables)<={letter},"free_argument")
        self.variables={}
        def at(call):
            arg=self.numeric(call[1])
            return "("+re.sub(r"\\[A-Za-z]+|"+letter,lambda x:"("+str(arg)+")" if x[0]==letter else x[0],fn)+")"
        result,count=re.subn(name+r"\(([^()]+)\)",at,right)
        need(1<=count<=6,"function_calls")
        return self.numeric(result)

    def series(self,s):
        need(re.match("等差(?:级数|数列)",s),"ellipsis_unknown")
        s=re.sub("^等差(?:级数|数列)[:]?","",s)
        s=re.sub("(?:的和|之和)$","",s)
        m=re.fullmatch(r"(\d+)\+(\d+)\+(\d+)\+…\+(\d+)",s)
        need(m,"progression_shape")
        a,b,c,end=(self.numeric(t) for t in m.groups())
        delta=b-a
        need(b-a==c-b and delta>0 and end>c and not (end-a)%delta)
        return (1+(end-a)/delta)*(a+end)/2

    def evaluate(self,q):
        frame=read(q,self.page,self.cfg)
        try:return self.core(frame)
        except Outside as reason:
            if frame.tag not in ('system','expr') or str(reason) not in ('not_rational','not_a_scalar'):raise
            from .radicals import assignments
            try:return assignments(frame,self.page,self.cfg)
            except Outside:raise reason

    def core(self,frame):
        mode,l,r=frame.tag,frame.left,frame.right
        detail={}
        if mode=="expr":answer=self.numeric(l)
        elif mode=="unknown":
            need(l.count("□")==1 and not r)
            answer,detail=self.equations(l.replace("□","z"),"z","real")
        elif mode=="system":answer,detail=self.equations(l,r,frame.kind)
        elif mode=="vieta":answer,detail=self.roots(l,r,frame.kind)
        elif mode=="function":answer=self.function(l,r)
        elif mode=="mod":
            m=re.fullmatch(r"([^一-龥]+)除以([^一-龥]+)(?:的)?余数",l)
            need(m,"remainder_form")
            dividend,divisor=[self.numeric(s) for s in m.groups()]
            need(dividend.denominator==divisor.denominator==1 and dividend>=0 and divisor>0)
            answer=dividend%divisor
        elif mode=="series":answer=self.series(l)
        else:raise Outside("route")
        y=checked(answer)
        need(abs(y)<=10**12 and y.denominator<=10**6,"output_limit")
        return dict(frame=mode,domain=frame.kind,terms=self.log,detail=detail,value=str(y))

FAILURES=(ValueError,ArithmeticError,IndexError,KeyError,TypeError,RecursionError)
def verify(q,evidence):
    try:
        reference=Program(None).evaluate(q)
        need(reference==evidence,"mismatch")
        return reference["value"]
    except FAILURES:return None

class Machine:
    def __init__(self,weights):
        self.page=None if weights is None else Page(weights)
    def prove(self,q,check=True):
        try:
            proof=Program(self.page).evaluate(q)
            if check and self.page is not None:need(verify(q,proof)==proof["value"],"verification")
            return proof["value"],"issued",proof
        except Outside as why:return None,str(why),None
        except FAILURES:return None,"invalid",None
    def answer(self,q):return self.prove(q)[0]
    def protect(self,q,past):return past if past is not None else self.answer(q)
