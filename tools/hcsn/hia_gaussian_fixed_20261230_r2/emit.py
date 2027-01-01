"""Emit the fixed-point Gaussian directly as admitted HIA integer assembly."""
import json
from pathlib import Path
import struct

HELPERS = r"""
fn signed_abs(x:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(x:u64)
  s:u64 = const() {"value":9223372036854775808}
  z:u64 = const() {"value":0}
  neg:bool = compare.ge(x,s)
  opposite:u64 = int.sub.wrap(z,x)
  result:u64 = select(neg,opposite,x)
  ret(result)
end
fn qmul(a:u64,b:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(a:u64,b:u64)
  aa:u64 = call(a) {"function":"signed_abs"}
  bb:u64 = call(b) {"function":"signed_abs"}
  mask:u64 = const() {"value":4294967295}
  shift:u64 = const() {"value":32}
  a0:u64 = bit.and(aa,mask)
  a1:u64 = int.shr.checked(aa,shift)
  b0v:u64 = bit.and(bb,mask)
  b1v:u64 = int.shr.checked(bb,shift)
  w0:u64 = int.mul.checked(a0,b0v)
  high0:u64 = int.shr.checked(w0,shift)
  cross1:u64 = int.mul.checked(a1,b0v)
  temp:u64 = int.add.checked(cross1,high0)
  w1:u64 = bit.and(temp,mask)
  w2:u64 = int.shr.checked(temp,shift)
  cross2:u64 = int.mul.checked(a0,b1v)
  temp2:u64 = int.add.checked(cross2,w1)
  carry:u64 = int.shr.checked(temp2,shift)
  highpart:u64 = int.mul.checked(a1,b1v)
  sumhigh:u64 = int.add.checked(highpart,w2)
  high:u64 = int.add.checked(sumhigh,carry)
  middle:u64 = bit.and(temp2,mask)
  lowhigh:u64 = int.shl.checked(middle,shift)
  lowlow:u64 = bit.and(w0,mask)
  low:u64 = bit.or(lowhigh,lowlow)
  six:u64 = const() {"value":6}
  fiftyeight:u64 = const() {"value":58}
  highshift:u64 = int.shl.checked(high,six)
  lowshift:u64 = int.shr.checked(low,fiftyeight)
  magnitude:u64 = bit.or(highshift,lowshift)
  xor:u64 = bit.xor(a,b)
  signmask:u64 = const() {"value":9223372036854775808}
  sign:u64 = bit.and(xor,signmask)
  zero:u64 = const() {"value":0}
  negative:bool = compare.ne(sign,zero)
  opposite:u64 = int.sub.wrap(zero,magnitude)
  answer:u64 = select(negative,opposite,magnitude)
  ret(answer)
end
fn argument_q58(x:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(x:u64)
  shift:u64 = const() {"value":52}
  exponent:u64 = int.shr.checked(x,shift)
  mask:u64 = const() {"value":4503599627370495}
  fraction:u64 = bit.and(x,mask)
  hidden:u64 = const() {"value":4503599627370496}
  mantissa:u64 = bit.or(fraction,hidden)
  pivot:u64 = const() {"value":1017}
  large:bool = compare.ge(exponent,pivot)
  branch large left(exponent,mantissa) small(exponent,mantissa)
block left(e:u64,m:u64)
  pivot2:u64 = const() {"value":1017}
  amount:u64 = int.sub.checked(e,pivot2)
  value:u64 = int.shl.checked(m,amount)
  ret(value)
block small(es:u64,ms:u64)
  minimum:u64 = const() {"value":965}
  nonzero:bool = compare.ge(es,minimum)
  branch nonzero right(es,ms) tiny()
block right(er:u64,mr:u64)
  pivot3:u64 = const() {"value":1017}
  amount2:u64 = int.sub.checked(pivot3,er)
  value2:u64 = int.shr.checked(mr,amount2)
  ret(value2)
block tiny()
  z:u64 = const() {"value":0}
  ret(z)
end
fn encode_q62(q:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(q:u64)
  zero:u64 = const() {"value":0}
  iszero:bool = compare.eq(q,zero)
  branch iszero empty() nonempty(q)
block empty()
  resultzero:u64 = const() {"value":0}
  ret(resultzero)
block nonempty(n:u64)
  exponent:u64 = call(n) {"function":"highest_bit"}
  fiftytwo:u64 = const() {"value":52}
  roundneeded:bool = compare.gt(exponent,fiftytwo)
  branch roundneeded round(n,exponent) exact(n,exponent)
block exact(ne:u64,ee:u64)
  width:u64 = const() {"value":52}
  left:u64 = int.sub.checked(width,ee)
  mantissa:u64 = int.shl.checked(ne,left)
  jump pack(mantissa,ee)
block round(nr:u64,er:u64)
  width2:u64 = const() {"value":52}
  right:u64 = int.sub.checked(er,width2)
  retained:u64 = int.shr.checked(nr,right)
  one:u64 = const() {"value":1}
  power:u64 = int.shl.checked(one,right)
  maskr:u64 = int.sub.checked(power,one)
  remainder:u64 = bit.and(nr,maskr)
  halfshift:u64 = int.sub.checked(right,one)
  half:u64 = int.shl.checked(one,halfshift)
  greater:bool = compare.gt(remainder,half)
  tie:bool = compare.eq(remainder,half)
  lowbit:u64 = bit.and(retained,one)
  zr:u64 = const() {"value":0}
  odd:bool = compare.ne(lowbit,zr)
  oddtie:bool = bool.and(tie,odd)
  up:bool = bool.or(greater,oddtie)
  increment:u64 = select(up,one,zr)
  rounded:u64 = int.add.checked(retained,increment)
  jump pack(rounded,er)
block pack(mant:u64,exp:u64)
  bias:u64 = const() {"value":961}
  biased:u64 = int.add.checked(exp,bias)
  bits:u64 = const() {"value":52}
  exponentbits:u64 = int.shl.checked(biased,bits)
  leading:u64 = const() {"value":4503599627370496}
  mantissabits:u64 = int.sub.checked(mant,leading)
  answer:u64 = int.add.checked(exponentbits,mantissabits)
  ret(answer)
end
"""


def highest_bit():
    lines=["fn highest_bit(n:u64) -> (u64) effects(read,write,trap) entry(b0)",
           "block b0(n:u64)", '  zero:u64 = const() {"value":0}']
    x,k="n","zero"
    for i,shift in enumerate((32,16,8,4,2,1)):
        lines += [f'  bound{i}:u64 = const() {{"value":{1<<shift}}}',
                  f'  shift{i}:u64 = const() {{"value":{shift}}}',
                  f'  ge{i}:bool = compare.ge({x},bound{i})',
                  f'  chosen{i}:u64 = select(ge{i},shift{i},zero)',
                  f'  x{i}:u64 = int.shr.checked({x},chosen{i})',
                  f'  k{i}:u64 = int.add.checked({k},chosen{i})']
        x,k=f"x{i}",f"k{i}"
    return "\n".join(lines+[f"  ret({k})","end"])


def source_text(table, derivative=False):
    prefix="density" if derivative else "tail"
    export="gaussian_cdf_derivative64" if derivative else "gaussian_cdf64"
    lines=["hia-asm.v1 hepta.hia.program.v8 hcsn_gaussian_q58_q62_v1",
           f"exports({export})", HELPERS.strip(),highest_bit()]
    field=("derivative" if derivative else "cdf")+"_coefficients_q62"
    for row in table["rows"]:
        coefficients=row[field]
        lines += [f"fn {prefix}_{row['index']}(q:u64) -> (u64) effects(read,write,trap) entry(b0)",
                  "block b0(q:u64)",
                  f'  center:u64 = const() {{"value":{row["center_q58"]}}}',
                  "  t:u64 = int.sub.wrap(q,center)",
                  f'  p0:u64 = const() {{"value":{coefficients[-1]%(1<<64)}}}']
        for j,coefficient in enumerate(reversed(coefficients[:-1]),1):
            lines += [f'  m{j}:u64 = call(p{j-1},t) {{"function":"qmul"}}',
                      f'  c{j}:u64 = const() {{"value":{coefficient%(1<<64)}}}',
                      f'  p{j}:u64 = int.add.wrap(m{j},c{j})']
        lines += [f"  ret(p{len(coefficients)-1})","end"]
    lines += [f"fn dispatch(q:u64) -> (u64) effects(read,write,trap) entry(b0)"]
    for i in range(8):
        argument="q" if i==0 else f"x{i}"
        lines += [f"block b{i}({argument}:u64)"]
        if i<7:
            lines += [f'  bound{i}:u64 = const() {{"value":{(i+1)<<58}}}',
                      f"  less{i}:bool = compare.lt({argument},bound{i})",
                      f"  branch less{i} r{i}({argument}) b{i+1}({argument})"]
        else:
            lines += [f"  jump r{i}({argument})"]
        lines += [f"block r{i}(y{i}:u64)",
                  f'  result{i}:u64 = call(y{i}) {{"function":"{prefix}_{i}"}}',
                  f"  ret(result{i})"]
    lines += ["end",f"fn {export}(x:u64) -> (u64) effects(read,write,trap) entry(b0)",
              "block b0(x:u64)",'  mask:u64 = const() {"value":9223372036854775807}',
              "  magnitude:u64 = bit.and(x,mask)",
              '  maxbits:u64 = const() {"value":4620693217682128896}',
              "  admitted:u64 = int.sub.checked(maxbits,magnitude)",
              '  argument:u64 = call(magnitude) {"function":"argument_q58"}',
              '  q:u64 = call(argument) {"function":"dispatch"}',
              '  one:u64 = const() {"value":4611686018427387904}',
              "  complement:u64 = int.sub.checked(one,q)"]
    if derivative:
        lines += ['  answer:u64 = call(q) {"function":"encode_q62"}',"  ret(answer)"]
    else:
        lines += ['  signmask:u64 = const() {"value":9223372036854775808}',
                  "  sign:u64 = bit.and(x,signmask)",'  zero:u64 = const() {"value":0}',
                  "  negative:bool = compare.ne(sign,zero)",
                  "  result:u64 = select(negative,q,complement)",
                  '  answer:u64 = call(result) {"function":"encode_q62"}',"  ret(answer)"]
    lines += ["end"]
    return "\n".join(lines)+"\n"
