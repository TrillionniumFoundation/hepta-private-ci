"""Bounded exact arithmetic for saved data; no model code."""
import re,struct
from fractions import Fraction
COUNTS={}
MAX_BITS=65536
DYADIC_EXP=1074
DYADIC_LIMIT=4352
def count(k,n=1):COUNTS[k]=COUNTS.get(k,0)+n
class Unsupported(ArithmeticError):
 def __init__(self,op,args):
  super().__init__('unsupported bounded rational operation: '+op)
  self.witness={'operation':op,'operands':args,'max_bits':MAX_BITS}
def check(x):
 if abs(x.numerator).bit_length()>MAX_BITS or x.denominator.bit_length()>MAX_BITS:
  raise Unsupported('result',[str(x)])
 return x
def parse(s):
 count('fraction_parses')
 if not isinstance(s,str) or len(s)>40001 or re.fullmatch(r'-?[0-9]+(?:/[0-9]+)?',s) is None:
  raise Unsupported('parse',[str(s)[:40002]])
 if any(len(v)>20000 for v in s.lstrip('-').split('/')):raise Unsupported('component length',[s])
 return check(Fraction(s))
def add(x,y):
 count('bounded_fraction_adds')
 if not x:return check(y)
 if not y:return check(x)
 nx,ny=abs(x.numerator).bit_length(),abs(y.numerator).bit_length()
 dx,dy=x.denominator.bit_length(),y.denominator.bit_length()
 if max(nx+dy,ny+dx)+1>MAX_BITS or dx+dy>MAX_BITS:raise Unsupported('add preflight',[str(x),str(y)])
 return check(x+y)
def sub(x,y):return add(x,-y)
def mul(x,y):
 count('bounded_fraction_multiplies')
 if not x or not y:return Fraction(0)
 if abs(x.numerator).bit_length()+abs(y.numerator).bit_length()>MAX_BITS or x.denominator.bit_length()+y.denominator.bit_length()>MAX_BITS:
  raise Unsupported('multiply preflight',[str(x),str(y)])
 return check(x*y)
def disp(x):
 try:return float(x)
 except OverflowError:return None
def record(x):return {'exact':str(x),'display':disp(x)}
def units(word):
 count('dyadic_words_decoded')
 exponent=(word>>52)&2047;mantissa=word&((1<<52)-1)
 if exponent==2047:raise ValueError('nonfinite saved F64 word')
 result=mantissa if exponent==0 else ((1<<52)|mantissa)<<(exponent-1)
 return -result if word>>63 else result
def raw_words(raw,columns,rows):
 if len(raw)!=columns*rows*8:raise ValueError('stored F64 shape')
 return list(struct.iter_unpack('<'+'Q'*columns,raw))
def fraction_units(x):return Fraction(x,1<<DYADIC_EXP)
def dyadic_record(x,exponent=DYADIC_EXP):
 if abs(x).bit_length()>DYADIC_LIMIT:raise Unsupported('dyadic accumulator',[hex(x)])
 return {'numerator_hex':hex(x),'denominator_power_of_two':exponent,'display':disp(Fraction(x,1<<exponent))}
class SSE:
 def __init__(self):
  self.square=0;self.absolute=0;self.max_absolute=0;self.rows=0;self.positive=0;self.negative=0
 def put(self,actual,target):
  e=actual-target;s=e*e
  if max(s.bit_length(),self.square.bit_length())+1>DYADIC_LIMIT:raise Unsupported('SSE preflight',[hex(self.square),hex(e)])
  self.square+=s;self.absolute+=abs(e);self.max_absolute=max(self.max_absolute,abs(e));self.rows+=1
  self.positive+=e>0;self.negative+=e<0;count('dyadic_SSE_terms')
  return s
 def output(self):
  return {'rows':self.rows,'positive_residuals':self.positive,'negative_residuals':self.negative,
   'SSE':dyadic_record(self.square,2*DYADIC_EXP),'absolute_sum':dyadic_record(self.absolute),'max_absolute':dyadic_record(self.max_absolute),
   'half_MSE_head_quarter_weight':record(Fraction(self.square,(1<<(2*DYADIC_EXP))*8*self.rows)) if self.rows else record(Fraction(0))}
def first_legal(q,mask):
 valid=[i for i,v in enumerate(mask) if v]
 if not valid:raise ValueError('empty legal mask')
 best=valid[0]
 for i in valid[1:]:
  count('argmax_comparisons')
  if q[i]>q[best]:best=i
 return best
def sign_saved_rational(s):
 if not isinstance(s,str) or len(s)>100001 or re.fullmatch(r'-?[0-9]+(?:/[0-9]+)?',s) is None:raise ValueError('saved rational sign syntax')
 pieces=s.split('/');num=pieces[0]
 if len(pieces)==2 and (len(pieces[1])>50000 or not pieces[1].strip('0')):raise ValueError('saved denominator')
 if len(num.lstrip('-'))>50000:raise ValueError('saved numerator cap')
 if not num.lstrip('-').strip('0'):return 0
 return -1 if num.startswith('-') else 1
