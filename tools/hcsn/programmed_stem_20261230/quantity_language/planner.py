"""A bounded host transducer. All quantity arithmetic, conversions, and inverse steps go to HIA."""
import re,sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'quantity_equations')]
from lex import Field,image,need,Stop,AXES,ROLES
from equation_cell import EquationCell,from_layers
from dataclasses import dataclass
from evidence import validate

def dim(a):
    return tuple(int(v==('M' if a=='V' else a)) for v in AXES)
def has(tags,possible):return bool(set(tags).intersection(possible.split()))
def first(tags,options):
    return next((t for t in tags if t in options.split()),None)
@dataclass
class Piece:
    x:int
    axis:str
    role:str
    kind:str
    t:object
    unit:object=None

class Graph:
    def __init__(self):
        self.facts=[];self.values={};self.dims={};self.i=0
    def unknown(self,axis=None):
        self.i+=1
        if axis is not None:self.dims[self.i]=dim(axis)
        return self.i
    def put(self,v,a='R'):
        k=self.unknown()
        self.values[k]=(v,dim(a))
        return k
    def op(self,rel,x,y):
        k=self.unknown()
        self.facts.append((rel,x,y,k))
        return k
    def same(self,x,y,axis):
        self.facts.append((0,x,self.put('0',axis),y))
    def scale(self,v,a,f):
        x=self.put(v,a)
        return x if f=='1' else self.op(14,x,self.put(f))
    def output(self,x,axis,f):
        k=self.unknown(axis)
        self.same(x,k,axis)
        if f!='1':k=self.op(3,k,self.put(f))
        return k

class Planner:
    def __init__(self,f):self.f=f
    def units(self,s):
        groups=[]
        for m in self.f.units.finditer(s):
            a,b=self.f.unit[m[0]]
            if m[0]=='分' and not re.search(r'(几|多少|\d|用|以|按)分',s):continue
            if m[0]=='时' and not re.search(r'(几|多少|\d|小|每)时',s):continue
            if m[0]=='日' and not re.search(r'(几|多少|\d|每)日',s):continue
            groups.append((a,self.f.scale(b)))
        return groups
    def denominator(self,t):
        # Prefer a quantity-local preposition. Never take the next explicit numeric argument as a unit.
        before=re.search(r'每\s*([^,，。.；\d]{1,8})$',t.lead)
        after=re.search(r'(?:\bper\s+|\beach\s+|/|每|\ban?\s+)([a-z\u4e00-\u9fff]+)',t.tail)
        for m in (after,before):
            if m:
                u=self.f.units.match(m[1])
                if u:
                    a,b=self.f.unit[u[0]]
                    return a,self.f.scale(b)
        if 'RATE' in t.prior and '时速' in t.lead:return 'T',self.f.scale('3600')
        for word,scale in [('hourly','3600'),('daily','86400'),('weekly','604800')]:
            if re.search(r'\b'+word+r'\b',t.tail+' '+t.lead):return 'T',self.f.scale(scale)
        return None
    def wrap(self,t):
        x=self.g.scale(t.value,t.axis,t.scale)
        near=tuple(t.prior)+tuple(t.post)
        kind='item'
        den=self.denominator(t)
        if den:kind='rate'
        elif 'GROUP' in t.post or 'PEOPLE' in t.post:kind='group'
        elif t.pct:kind='percent'
        elif t.axis=='C' and has(near,'EACH PRICE'):kind='price'
        elif has(near,'EACH') and ('每' in t.lead or 'each' in t.lead or 'each' in t.tail or 'per' in t.tail):kind='each'
        return Piece(x,t.axis,t.role,kind,t,den)
    def times(self,p,b,den=None):
        den=den or (b.axis,'1')
        need(b.axis==den[0],'rate_axis')
        k=self.g.put(den[1],b.axis)
        rate=self.g.op(7,p.x,k)
        x=self.g.op(6,rate,b.x)
        role=first((b.role,p.role),'IN OUT SELL BUY USED FREE PLUS MINUS') or 'UNK'
        if p.axis=='C' and b.axis!='C':role={'SELL':'IN','BUY':'OUT'}.get(role,role)
        return Piece(x,p.axis,role,'reduced',p.t)
    def collapse_rates(self,z):
        while len(z)>1:
            candidates=[]
            for i,p in enumerate(z):
                if p.kind!='rate':continue
                for j in (i-1,i+1):
                    if not (0<=j<len(z)):continue
                    b=z[j]
                    if b.axis!=p.unit[0] or b.kind in ('rate','percent'):continue
                    candidates.append((i,j))
            if not candidates:break
            i,j=candidates[0];a,b=sorted((i,j))
            z[a:b+1]=[self.times(z[i],z[j],z[i].unit)]
    def collapse_groups(self,z):
        while len(z)>1:
            pair=None
            for i in range(len(z)-1):
                a,b=z[i:i+2]
                for p,n in ((b,a),(a,b)):
                    if n.axis!='N' or n.kind=='reduced':continue
                    if p.kind in ('price','each') and n.kind in ('group','item'):pair=p,n;break
                    if p.kind=='item' and n.kind=='group' and 'EACH' in self.tags and p is b:
                        pair=p,n;break
                if pair:break
            if pair is None:break
            z[i:i+2]=[self.times(*pair)]
    def add(self,x,y):return self.g.op(4,x,y)
    def sub(self,x,y):return self.g.op(5,x,y)
    def sum(self,z):
        x=z[0].x
        for p in z[1:]:x=self.add(x,p.x)
        return x
    def goal(self):
        asked=self.query
        asks=[m for m in self.f.words.finditer(asked) if self.f.lex[m[0]]=='ASK']
        post=asked[asks[-1].end():] if asks else asked
        a=self.units(post)
        prefix=self.units(asked[:asks[-1].start()]) if asks else []
        if 'RATIO' in self.q:return 'R','1'
        if 'PRICE' in self.q or '多少钱' in asked or re.search(r'\bmoney\b',asked):
            return next((v for v in a+prefix if v[0]=='C'),('C','1'))
        if a:return a[0]
        if prefix and not has(self.q,'EACH PERIOD'):return prefix[-1]
        if re.search(r'how long|多久',asked):return 'T',None
        if re.search(r'how many|多少个|几[包袋本只人箱个张件瓶]',asked):return 'N','1'
        return None,None
    def select_scale(self,axis):
        if self.want==axis and self.factor:return self.factor
        choices={t.scale for t in self.terms if t.axis==axis}
        need(len(choices)<=1,'output_unit')
        return next(iter(choices),'1')
    def final(self,x,a,kind,unit=None):
        self.path=kind
        self.answer_axis=a
        need(self.want is None or self.want==a,'answer_axis')
        k=self.g.output(x,a,self.select_scale(a) if unit is None else unit)
        return self.g.values,self.g.facts,k,self.g.dims
    def percent(self,z):
        need(sum(p.kind=='percent' for p in z)==1,'percent_count')
        r=next(i for i,p in enumerate(z) if p.kind=='percent')
        need(len(z)==2 or (r==1 and len(z)==3),'percent_arity')
        p=z[r];b=z[1 if r==0 else 0]
        inc=has(self.tags,'PLUS INC');dec=has(self.tags,'DISC MINUS')
        need(not (inc and dec),'percent_sign')
        portion=self.g.op(2,b.x,p.x)
        if 'START' in self.q:
            need((inc or dec) and len(z)==2,'inverse_percent')
            k=self.g.unknown(b.axis)
            # k +/- (k * p) is coupled. Use a known multiplicative factor.
            one=self.g.put('1')
            factor=(self.add if inc else self.sub)(one,p.x)
            self.g.facts.append((2,k,factor,b.x))
            return self.final(k,b.axis,'inverse_percent')
        take=has(self.q,'DISC INC') and not has(self.q,'END LEFT PRICE TOTAL')
        if take or not (inc or dec or 'LEFT' in self.q or 'OUT' in self.tags):x=portion
        else:x=(self.add if inc else self.sub)(b.x,portion)
        if len(z)==3:
            need(z[2].axis==b.axis and z[2].role in ('IN','OUT'),'percent_tail')
            x=(self.add if z[2].role=='IN' else self.sub)(x,z[2].x)
        return self.final(x,b.axis,'percent')
    def divide(self,p,n,label):
        # Solve unknown quotient * denominator = total, use the requested counting unit.
        den=n.x if n.axis=='N' else self.g.op(3,n.x,self.g.put(self.select_scale(n.axis),n.axis))
        # A count in the divisor is a scalar after stripping its explicit unit.
        if n.axis=='N':den=self.g.op(3,den,self.g.put('1','N'))
        x=self.g.unknown(p.axis)
        self.g.facts.append((6,x,den,p.x))
        return self.final(x,p.axis,label)
    def two(self,z):
        a,b=z
        for p,t in ((a,b),(b,a)):
            if p.kind=='rate' and t.axis==p.axis and self.want==p.unit[0]:
                need(p.unit[0]!=p.axis,'ambiguous_rate')
                rate=self.g.op(7,p.x,self.g.put(p.unit[1],p.unit[0]))
                x=self.g.unknown(p.unit[0])
                self.g.facts.append((6,rate,x,t.x))
                return self.final(x,p.unit[0],'inverse_rate',self.factor or p.unit[1])
        if has(self.q,'EACH RATE PERIOD') or has(self.tags,'EVEN'):
            if a.axis!=b.axis and b.axis==self.want:a,b=b,a
            if b.axis in ('T','N') and a.axis!='T' and not ('TOTAL' in self.q and 'EVEN' not in self.tags):
                if a.kind=='group' and b.kind!='group':a,b=b,a
                if b.axis=='T':
                    units=self.units(self.query)
                    asked=next((s for u,s in units if u=='T'),None)
                    if asked is None:
                        m=re.search(r'每(秒|分钟|小时|天)|\bper (\w+)',self.query)
                        if m:
                            name=m[1] or m[2]
                            if name in self.f.unit:asked=self.f.scale(self.f.unit[name][1])
                    if asked:
                        b=Piece(self.g.op(3,b.x,self.g.put(asked,'T')),'N','UNK','converted',b.t)
                        b.x=self.g.op(2,b.x,self.g.put('1','N'))
                return self.divide(a,b,'equal_share')
        if a.axis==b.axis:
            if self.want=='R':
                k=self.g.op(3,b.x,a.x)
                return self.final(self.g.op(2,k,self.g.put('100')),'R','percent_query','1')
            if self.want=='N' and a.axis!='N' and has(self.tags,'EACH GROUP PRICE'):
                return self.final(self.g.op(2,self.g.op(3,a.x,b.x),self.g.put('1','N')),'N','count')
            if has(self.q,'DIFF') or (has(self.q,'PLUS MINUS') and 'THAN' in self.q):
                self.absolute=True
                return self.final(self.sub(a.x,b.x),a.axis,'difference')
            if has(self.tags,'TIMES'):
                need(a.axis=='N' and not has(self.q,'TIMES'),'times')
                x=self.times(a,b).x
                return self.final(self.add(x,a.x) if 'TOTAL' in self.q else x,a.axis,'multiple')
        if a.axis!=b.axis:
            if a.axis=='N' and b.axis!='N':a,b=b,a
            if b.axis=='N' and has(self.tags,'EACH PRICE GROUP') and not has(self.q,'EACH'):
                return self.final(self.times(a,b).x,a.axis,'scaled')
            raise Stop('no_alignment')
        return None
    def history(self,z):
        axis=z[0].axis
        self.aligned=[t.role for t in z]
        need(all(p.axis==axis for p in z),'heterogeneous')
        need(not any(p.kind=='rate' for p in z),'unbound_rate')
        start='START' in self.q or 'before' in self.query
        combined=has(self.q,'TOTAL BOTH') or 'TOTAL' in self.tags
        compared='THAN' in self.tags and 'THAN' not in self.q
        cap=has(self.tags,'CAP FREE USED')
        if axis!='B' and not has(self.tags,'FREE USED'):cap=False
        if len(z)==2 and axis=='C' and 'CHANGE' in self.q:
            if z[0].kind=='reduced':return self.final(self.sub(z[1].x,z[0].x),axis,'change')
            return self.final(self.sub(z[0].x,z[1].x),axis,'change')
        moves=[self.f.change(p.role,axis,cap,combined,compared,not i and not start) for i,p in enumerate(z)]
        if start:
            # Inverse inventory narratives require a clear measured end state.
            boundary=[i for i,(p,m) in enumerate(zip(z,moves)) if m==3 or 'END' in p.t.prior]
            need(len(boundary)==1,'no_endpoint')
            b=boundary[0]
            k=self.g.unknown(axis);x=k
            for i,m in enumerate(moves):
                if i==b:continue
                need(m in (1,2),'invalid_inverse')
                x=(self.add if m==1 else self.sub)(x,z[i].x)
            self.g.same(x,z[b].x,axis)
            return self.final(k,axis,'initial')
        x=z[0].x
        if len(z)==2 and compared and moves[1] in (5,6):
            y=(self.add if moves[1]==5 else self.sub)(x,z[1].x)
            return self.final(self.add(x,y) if combined else y,axis,'comparison')
        if len(z)==2 and has(self.tags,'TOTAL') and has(self.q,'REST LEFT NEED') and z[1].role in ('HAVE','UNK'):
            return self.final(self.sub(x,z[1].x),axis,'complement')
        if len(z)==2 and z[0].role in ('NEED','CAP') and z[1].role in ('HAVE','UNK','USED','LEFT','FREE'):
            return self.final(self.sub(x,z[1].x),axis,'capacity')
        if len(z)==2 and has(self.q,'NEED') and 'NEED' in z[1].t.prior:
            return self.final(self.sub(z[1].x,x),axis,'deficit')
        if len(z)==2 and moves[1]==3 and not 'CHECK' in self.tags and has(self.q,'IN OUT SELL BUY USED'):
            if 'LEFT' in self.q:raise Stop('ambiguous_end')
            direction=first(self.q,'IN OUT SELL BUY USED')
            k=self.g.unknown(axis)
            self.g.facts.append((4 if direction in ('IN','BUY') else 5,x,k,z[1].x))
            return self.final(k,axis,'missing_change')
        used=0
        for j,p in enumerate(z[1:],1):
            m=moves[j]
            if m==3 and used and not j<len(z)-1:
                self.g.same(x,p.x,axis)
                continue
            if m==0 and 'THEN' in self.tags and z[0].role in ('IN','OUT') and 'TOTAL' in self.q:m=1
            need(m in (1,2),'unclear_change')
            op=self.add if m==1 else self.sub
            if combined and not has(self.q,'LEFT END FREE'):
                if z[0].role==p.role and p.role in ('OUT','SELL','BUY','IN'):op=self.add
            x=op(x,p.x);used+=1
        need(used,'no_step')
        return self.final(x,axis,'history')
    def plan(self,text):
        self.g=Graph();self.absolute=False;self.path='decline'
        self.s,self.terms,self.tags,self.query,self.q=self.f.parse(text)
        self.want,self.factor=self.goal()
        need('NEG' not in self.tags,'uncertain')
        need(not ('CHECK' in self.tags and sum(t.role in ('HAVE','UNK','START','CAP') for t in self.terms)>1),'multiple_reports')
        need(self.s.count('?')<=1,'multiple_questions')
        need(not re.search(r'(?:\d{1,2}[:/]\d{1,2}[:/]\d+)|\b(?:twice|half|double|third|quarter|dozen)\b|一半|两倍|一共.*各有|几分之',self.s),'implicit')
        need(not re.search(r'\d[\s]*(?:am|pm|a\.m\.|p\.m\.)',self.s),'clock')
        z=[self.wrap(t) for t in self.terms]
        if len(z)==1:
            p=z[0]
            need(self.want==p.axis and self.factor and self.factor!=p.t.scale and p.kind!='rate','single')
            return self.final(p.x,p.axis,'conversion')
        self.collapse_rates(z)
        if any(p.kind=='percent' for p in z):return self.percent(z)
        if len(z)==2 and (has(self.tags,'EVEN') or has(self.q,'EACH RATE PERIOD') or
                          (z[0].axis==z[1].axis and self.want and self.want!=z[0].axis)):
            k=self.two(z)
            if k is not None:return k
        self.collapse_groups(z)
        if len(z)==1:return self.final(z[0].x,z[0].axis,'product')
        if len(z)==2:
            k=self.two(z)
            if k is not None:return k
        return self.history(z)
    def answer(self,text,h):
        self.status='ok'
        try:
            args=self.plan(text)
            result=h.solve(*args)
            need(result is not None,'cell_'+h.last_status)
            v=result[0]
            if v.startswith('-'):
                need(self.absolute,'negative')
                v=v[1:]
            validate(self,v)
            return v
        except Stop as exc:
            self.status=str(exc)
            return None
