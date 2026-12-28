"""Exact checkpoint words, rational logit enclosures and direct RN32; no scientific calls."""
import hashlib,json,math,struct
from fractions import Fraction as F
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def rat(x):
 need(isinstance(x,dict),"rational object")
 n,d=x["numerator"],x["denominator"];need(isinstance(n,str) and isinstance(d,str) and len(n)<=8000 and len(d)<=8000,"bounded rational")
 v=F(int(n),int(d));need(str(v.numerator)==n and str(v.denominator)==d,"canonical rational")
 return v
def clean(x):
 if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [clean(v) for v in x]
 return x
def pow2(k):return F(1<<k) if k>=0 else F(1,1<<(-k))
def floor_log2(v):
 need(v>0,"positive log2 argument")
 n,d=v.numerator,v.denominator;e=n.bit_length()-d.bit_length()
 if v<pow2(e):e-=1
 need(pow2(e)<=v<2*pow2(e),"exact binary exponent")
 return e
def ieee_word_fraction(word,exponent_bits,fraction_bits,bias):
 sign=-1 if word>>(exponent_bits+fraction_bits) else 1
 exponent=(word>>fraction_bits)&((1<<exponent_bits)-1)
 fraction=word&((1<<fraction_bits)-1)
 need(exponent!=(1<<exponent_bits)-1,"finite IEEE storage word")
 if exponent==0:return sign*F(fraction)*pow2(1-bias-fraction_bits)
 return sign*F((1<<fraction_bits)+fraction)*pow2(exponent-bias-fraction_bits)
def f64_values(raw):
 need(len(raw)%8==0,"whole binary64 words")
 return tuple(ieee_word_fraction(int.from_bytes(raw[k:k+8],"little"),11,52,1023) for k in range(0,len(raw),8))
def round_integer(n,d):
 need(n>=0 and d>0,"round integer domain")
 q,r=divmod(n,d)
 return q+int(2*r>d or (2*r==d and q%2==1))
def rn32(v):
 """Direct rational -> binary32 ties-to-even, without F64 intermediate."""
 v=F(v);negative=v<0;v=abs(v);sign=int(negative)<<31
 if not v:return struct.pack("<I",sign),F(0)
 e=floor_log2(v);need(e<=120,"candidate bounded away from overflow")
 if e< -126:
  w=v*pow2(149);q=round_integer(w.numerator,w.denominator)
  need(q<=1<<23,"subnormal carry");word=sign|q
 else:
  w=v*pow2(23-e);q=round_integer(w.numerator,w.denominator)
  if q==1<<24:q>>=1;e+=1
  need((1<<23)<=q<(1<<24) and -126<=e<=127,"normal encoding")
  word=sign|((e+127)<<23)|(q-(1<<23))
 raw=struct.pack("<I",word)
 return raw,ieee_word_fraction(word,8,23,127)
def rn32_error_bound(M):
 M=F(M);need(0<=M<pow2(120),"finite coordinate box")
 return F(0) if not M else pow2(max(floor_log2(M)-24,-150))
def tensors(b):
 need(len(b)==17592 and struct.unpack("<Q",b[:8])[0]==288,"checkpoint extent")
 h=json.loads(b[8:296]);spec={"network.w1":([48,85],0,16320),"network.b1":([48],16320,16512),
 "network.w2":([4,48],16512,17280),"network.b2":([4],17280,17296)}
 need(set(h)==set(spec),"four checkpoint tensors");words={}
 for k,(shape,lo,hi) in spec.items():
  need(h[k]=={"data_offsets":[lo,hi],"dtype":"F32","shape":shape},"tensor schema "+k)
  words[k]=b[296+lo:296+hi]
 w=tuple(ieee_word_fraction(int.from_bytes(words["network.w2"][j:j+4],"little"),8,23,127) for j in range(0,768,4))
 bias=tuple(ieee_word_fraction(int.from_bytes(words["network.b2"][j:j+4],"little"),8,23,127) for j in range(0,16,4))
 return tuple(w[48*k:48*(k+1)]+(bias[k],) for k in range(4)),words
def patch_b49(original,values):
 need(len(values)==49,"B49 count");pairs=[rn32(v) for v in values]
 changed=bytearray(original);changed[17384:17576]=b"".join(x[0] for x in pairs[:48]);changed[17588:17592]=pairs[48][0]
 out=bytes(changed);need(len(out)==len(original)==17592,"unchanged extent")
 allowed=set(range(17384,17576))|set(range(17588,17592))
 need(all(a==b for k,(a,b) in enumerate(zip(original,out)) if k not in allowed),"every non-B byte unchanged")
 head,_=tensors(out);need(head[3]==tuple(x[1] for x in pairs),"stored B49 reconstruction")
 return out,head[3]
def atanh_log_interval(m,N):
 need(1<=m<=2 and N==24,"fixed reduced log domain and precision")
 t=(m-1)/(m+1);need(0<=t<=F(1,3),"reduced t")
 square=t*t;power=t;total=F(0)
 for k in range(N):total+=power/(2*k+1);power*=square
 lo=2*total;tail=2*power/((2*N+1)*(1-square))
 return lo,lo+tail
def logit_interval(p,log2_bounds):
 p=F(p);need(0<p<1,"interior probability endpoint")
 need(max(p.numerator.bit_length(),p.denominator.bit_length())<=128,"fixed endpoint bit budget")
 r=p/(1-p);k=floor_log2(r);need(abs(k)<=128,"fixed range-reduction exponent")
 m=r/pow2(k);need(1<=m<2,"range reduction")
 lo,hi=atanh_log_interval(m,24);a,b=log2_bounds
 if k>=0:lo+=k*a;hi+=k*b
 else:lo+=k*b;hi+=k*a
 need(lo<=hi and hi-lo<=pow2(-64),"certified fixed logit precision")
 return {"probability":p,"lower":lo,"upper":hi,"range_reduction_k":k,"reduced_m":m,"N":24,"width":hi-lo}
