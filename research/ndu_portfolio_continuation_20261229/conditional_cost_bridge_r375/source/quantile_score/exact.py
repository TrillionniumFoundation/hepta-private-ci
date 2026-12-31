"""Explicit rational primitives charged to the unchanged P160 shared Work."""
from math import gcd
from enclosure.arithmetic import Work,MAX_INTEGER_BITS

INPUT_BITS=256

class DomainError(ValueError):
    def __init__(self,code):self.code=code;super().__init__(code)

def product_bound(a,b):
    if a and b and abs(a).bit_length()+abs(b).bit_length()>MAX_INTEGER_BITS:
        raise RuntimeError('exact product pre-bound')

class Q:
    __slots__=('n','d','work')
    def __setattr__(self,name,value):raise AttributeError('immutable rational value')
    def __init__(self,n,d,work):
        if type(n) is not int or type(d) is not int or d<=0 or type(work) is not Work:
            raise DomainError('rational_integer_positive_denominator')
        work.hit('q_normalize',n,d)
        divisor=gcd(abs(n),d);work.hit('q_gcd',divisor)
        object.__setattr__(self,'n',n//divisor);object.__setattr__(self,'d',d//divisor);object.__setattr__(self,'work',work)
    @classmethod
    def read(cls,value,work):
        if type(value) is not dict or set(value)!={'n','d'} or any(type(value[k]) is not str for k in value):
            raise DomainError('rational_wire_strings')
        if not 1<=len(value['n'])<=79 or not 1<=len(value['d'])<=78:
            raise DomainError('rational_input_text_bound')
        def integer(text,signed):
            body=text[1:] if signed and text.startswith('-') else text
            if not body or not body.isascii() or not body.isdigit() or (len(body)>1 and body[0]=='0'):
                raise DomainError('canonical_decimal_integer')
            out=int(text)
            if str(out)!=text:raise DomainError('canonical_decimal_integer')
            if abs(out).bit_length()>INPUT_BITS:raise DomainError('rational_input_bit_bound')
            return out
        return cls(integer(value['n'],True),integer(value['d'],False),work)
    def wire(self):
        self.work.hit('q_wire',self.n,self.d)
        return {'n':str(self.n),'d':str(self.d)}
    def key(self):return (self.n,self.d)
    def other(self,x):
        if type(x) is int:return Q(x,1,self.work)
        if type(x) is not Q or x.work is not self.work:raise DomainError('one_shared_work')
        return x
    def __neg__(self):
        self.work.hit('q_neg',self.n,self.d);return Q(-self.n,self.d,self.work)
    def __add__(self,x):
        x=self.other(x);self.work.hit('q_add_inputs',self.n,self.d,x.n,x.d)
        product_bound(self.n,x.d);product_bound(x.n,self.d);product_bound(self.d,x.d)
        a,b,d=self.n*x.d,x.n*self.d,self.d*x.d
        if max(abs(a).bit_length(),abs(b).bit_length())+1>MAX_INTEGER_BITS:raise RuntimeError('exact sum pre-bound')
        n=a+b;self.work.hit('q_add_result',n,d);return Q(n,d,self.work)
    __radd__=__add__
    def __sub__(self,x):return self+(-self.other(x))
    def __rsub__(self,x):return self.other(x)-self
    def __mul__(self,x):
        x=self.other(x);self.work.hit('q_mul_inputs',self.n,self.d,x.n,x.d)
        product_bound(self.n,x.n);product_bound(self.d,x.d)
        n,d=self.n*x.n,self.d*x.d;self.work.hit('q_mul_result',n,d);return Q(n,d,self.work)
    __rmul__=__mul__
    def __truediv__(self,x):
        x=self.other(x)
        if not x.n:raise DomainError('rational_division_by_zero')
        self.work.hit('q_div_inputs',self.n,self.d,x.n,x.d)
        product_bound(self.n,x.d);product_bound(self.d,x.n)
        n,d=self.n*x.d,self.d*x.n
        if d<0:n,d=-n,-d
        self.work.hit('q_div_result',n,d);return Q(n,d,self.work)
    def cmp(self,x):
        x=self.other(x);self.work.hit('q_compare_inputs',self.n,self.d,x.n,x.d)
        product_bound(self.n,x.d);product_bound(x.n,self.d)
        a,b=self.n*x.d,x.n*self.d;self.work.hit('q_compare_result',a,b)
        return (a>b)-(a<b)
    def __lt__(self,x):return self.cmp(x)<0
    def __le__(self,x):return self.cmp(x)<=0
    def __gt__(self,x):return self.cmp(x)>0
    def __ge__(self,x):return self.cmp(x)>=0
    def __eq__(self,x):return self.cmp(x)==0
    def __ne__(self,x):return self.cmp(x)!=0

def total(values,work):
    out=Q(0,1,work)
    for value in values:out=out+value
    return out

def dot(a,b,work):
    if len(a)!=len(b):raise DomainError('dot_shape')
    return total((x*y for x,y in zip(a,b)),work)
