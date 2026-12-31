"""Independent saved arithmetic. Stdlib only; never imports training or Torch.
Positive/negative F32 words are exact integers in units of 2**-149. Square
sums use integers, not the producer's per-pixel Fraction implementation.
"""
import math,struct
from fractions import Fraction as Q
import pc_io as I

UNIT=1<<149
def word_integer(word):
 sign=word>>31;exp=(word>>23)&255;mantissa=word&0x7fffff
 I.require(exp!=255,'Finite F32 word')
 magnitude=mantissa if exp==0 else ((1<<23)|mantissa)<<(exp-1)
 return -magnitude if sign else magnitude

def words(raw):
 I.require(type(raw) is bytes and len(raw)%4==0,'Whole F32 extent')
 out=[x[0] for x in struct.iter_unpack('<I',raw)]
 for w in out:word_integer(w)
 return out

def integers(raw):return [word_integer(w) for w in words(raw)]
def wire(q):return [q.numerator,q.denominator]
def rational(x):
 I.require(type(x) is list and len(x)==2 and all(type(n) is int for n in x) and x[1]>0,'Strict rational pair')
 q=Q(*x);I.require([q.numerator,q.denominator]==x,'Reduced rational pair');return q

def round_scaled(n,power,negative_zero=False):
 """Exact round-to-nearest/ties-even of integer n times a power of two."""
 I.require(type(n) is int and type(power) is int,'Integer rounding operands')
 sign=n<0;n=abs(n)
 if n==0:return 0x80000000 if negative_zero else 0
 exponent=n.bit_length()-1+power;unit=max(-149,exponent-23);shift=unit-power
 if shift>0:
  k,r=divmod(n,1<<shift);half=1<<(shift-1)
  if r>half or (r==half and k&1):k+=1
 else:k=n<<(-shift)
 if k==0:return int(sign)<<31
 if unit==-149 and k<(1<<23):return (int(sign)<<31)|k
 if k==(1<<24):k>>=1;unit+=1
 I.require(1<<23<=k<1<<24 and -126<=unit+23<=127,'Finite normalized F32 rounding')
 return (int(sign)<<31)|((unit+150)<<23)|(k-(1<<23))

def update(before,gradient,delta,after):
 a,g,d,z=map(words,(before,gradient,delta,after))
 I.require(len(a)==len(g)==len(d)==len(z),'Complete SGD operands')
 nonzero=0
 for aw,gw,dw,zw in zip(a,g,d,z):
  gi=word_integer(gw);nonzero+=gi!=0;clipped=max(-UNIT,min(UNIT,gi))
  expected_delta=round_scaled(clipped,-155,negative_zero=(gi==0 and bool(gw>>31)))
  I.require(dw==expected_delta,'Actual separate clipped-gradient multiply by exact 1/64')
  result=word_integer(aw)-word_integer(dw)
  negative_zero=(aw==0x80000000 and dw==0)
  I.require(zw==round_scaled(result,-149,negative_zero=negative_zero),'Actual separate F32 subtraction/RNE')
 return nonzero

def quality(y,x):
 a,b=integers(y),integers(x)
 I.require(len(a)==len(b) and len(a)%784==0,'Full image/target extent')
 I.require(all(0<=v<=UNIT for v in (*a,*b)),'Bounded reconstruction pixels')
 return [-Q(sum((a[j]-b[j])**2 for j in range(i*784,(i+1)*784)),784*(1<<298)) for i in range(len(a)//784)]

def approximate_loss(raw,exact):
 w=words(raw);I.require(len(w)==1,'Single retained F32 loss')
 observed=Q(word_integer(w[0]),UNIT)
 I.require(abs(observed-exact)<=Q(1,1<<18),'Registered F32 reduction consistency tolerance')

def mean(values):return sum(values,Q(0))/len(values)

def head_scores(features,scores,weight,bias):
 """Independent exact-real affine relation plus a conservative registered F32
 arithmetic envelope. This does not rerun Torch or require a particular BLAS
 reduction order, and does not replace the actual word-based action rule.
 """
 x,y,w,b=map(integers,(features,scores,weight,bias))
 I.require(len(x)%130==0 and len(y)==2*(len(x)//130) and len(w)==260 and len(b)==2,'Whole shared-head operands')
 count=263;u=Q(1,1<<24);gamma=count*u/(1-count*u)
 tiny=Q(4*130+5,1<<126)
 for row in range(len(y)//2):
  for out in range(2):
   products=[x[row*130+j]*w[out*130+j] for j in range(130)]
   exact=Q(sum(products)+(b[out]<<149),1<<298)
   magnitude=Q(sum(abs(v) for v in products)+(abs(b[out])<<149),1<<298)
   observed=Q(y[2*row+out],UNIT)
   I.require(abs(observed-exact)<=gamma*magnitude+tiny,'Saved score agrees with the one shared visible affine head')

def tensor_bundle(bodies,name):
 meta=I.parse(bodies[name+'.json']);raw=bodies[name+'.raw']
 I.require(type(meta) is dict and set(meta)=={'schema','context','raw','fields'},'Exact tensor bundle schema')
 import pc_contract as C
 I.require(meta['schema']==C.SCHEMA+'.tensor-bundle' and I.exact(meta['raw'],dict(path=name+'.raw',**I.pin(raw))),'Raw bundle identity')
 I.require(type(meta['fields']) is list and len(meta['fields'])<=512 and len(raw)<=1<<20,'Tensor metadata bound')
 fields={};shapes={};offset=0
 for row in meta['fields']:
  I.require(type(row) is dict and set(row)=={'name','shape','dtype','offset','bytes','sha256'},'Exact field keys')
  n=row['name'];shape=row['shape']
  I.require(type(n) is str and n not in fields and type(shape) is list and all(type(v) is int and v>0 for v in shape),'Typed tensor name/shape')
  I.require(row['dtype']=='F32LE' and type(row['offset']) is int and row['offset']==offset and type(row['bytes']) is int and row['bytes']==4*math.prod(shape),'Contiguous complete tensor extent')
  part=raw[offset:offset+row['bytes']];I.require(I.exact(I.pin(part),{k:row[k] for k in ('bytes','sha256')}),'Every complete tensor word')
  words(part);fields[n]=part;shapes[n]=shape;offset+=len(part)
 I.require(offset==len(raw),'No unindexed tensor tail')
 return fields,shapes,meta['context']
