"""Specialize the finite-product HIA program, retaining complete gradual underflow."""

from pathlib import Path
from float_source import source


def program():
    header, body = source().split("block entry(a:u64,b:u64)\n")
    header = header.replace("(a:u64,b:u64)", "(x0:u64,x1:u64)")
    return header + """block entry(x0:u64,x1:u64)
  fmask:u64 = const() {"value":255}
  fbits:u64 = const() {"value":23}
  fzero:u64 = const() {"value":0}
  fmin:u64 = const() {"value":128}
  fbound:u64 = const() {"value":4294967296}
  stk:u64 = int.shr.checked(x0,fbits)
  snd:u64 = int.shr.checked(x1,fbits)
  xa:u64 = bit.and(stk,fmask)
  xb:u64 = bit.and(snd,fmask)
  sum:u64 = int.add.checked(xa,xb)
  ok0:bool = compare.lt(x0,fbound)
  ok1:bool = compare.lt(x1,fbound)
  ok2:bool = compare.lt(fzero,xa)
  ok3:bool = compare.lt(fzero,xb)
  ok4:bool = compare.lt(xa,fmask)
  ok5:bool = compare.lt(xb,fmask)
  ok6:bool = compare.le(fmin,sum)
  word:bool = bool.and(ok0,ok1)
  positive:bool = bool.and(ok2,ok3)
  finite:bool = bool.and(ok4,ok5)
  inputs:bool = bool.and(word,positive)
  result:bool = bool.and(finite,ok6)
  common:bool = bool.and(inputs,result)
  branch common ordinary(x0,x1,sum) fallback(x0,x1)
block ordinary(p:u64,q:u64,t:u64)
  unit:u64 = const() {"value":1}
  mask:u64 = const() {"value":8388607}
  hidden:u64 = const() {"value":8388608}
  power:u64 = const() {"value":23}
  sig:u64 = const() {"value":2147483648}
  top:u64 = const() {"value":47}
  maxexp:u64 = const() {"value":2139095040}
  offset:u64 = const() {"value":128}
  both:u64 = bit.xor(p,q)
  sign:u64 = bit.and(both,sig)
  fractionp:u64 = bit.and(p,mask)
  fractionq:u64 = bit.and(q,mask)
  mantp:u64 = bit.or(fractionp,hidden)
  mantq:u64 = bit.or(fractionq,hidden)
  product:u64 = int.mul.checked(mantp,mantq)
  carry:u64 = int.shr.checked(product,top)
  shift:u64 = int.add.checked(power,carry)
  lower:u64 = int.sub.checked(shift,unit)
  half:u64 = int.shl.checked(unit,lower)
  prev:u64 = int.sub.checked(half,unit)
  unrounded:u64 = int.shr.checked(product,shift)
  odd:u64 = bit.and(unrounded,unit)
  bias:u64 = int.add.checked(prev,odd)
  biased:u64 = int.add.checked(product,bias)
  rounded:u64 = int.shr.checked(biased,shift)
  total:u64 = int.add.checked(t,carry)
  base:u64 = int.sub.checked(total,offset)
  exp:u64 = int.shl.checked(base,power)
  mag:u64 = int.add.checked(exp,rounded)
  below:bool = compare.lt(mag,maxexp)
  absval:u64 = select(below,mag,maxexp)
  value:u64 = bit.or(sign,absval)
  ret(value)
block fallback(a:u64,b:u64)
""" + body


if __name__ == "__main__":
    Path(__file__).with_name("mul_normal.hepta").write_text(program())
