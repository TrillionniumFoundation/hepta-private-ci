"""Emit a table-consuming v9 integer HIA feedback primitive; do not execute it."""
import argparse
from pathlib import Path

if __package__:
    from .compile_field import (HEADER, TABLE_BYTES, N, SCALE, COORDINATE_OFFSET,
                               ENDPOINT_OFFSET, COEFFICIENT_OFFSET)
else:
    from compile_field import (HEADER, TABLE_BYTES, N, SCALE, COORDINATE_OFFSET,
                              ENDPOINT_OFFSET, COEFFICIENT_OFFSET)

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
fn encode_unsigned_q58(q:u64) -> (u64) effects(read,write,trap) entry(b0)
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
  bias:u64 = const() {"value":965}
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


def field_function():
    lines = ["fn field_q58(table:readbuf,x:u64) -> (u64) effects(read,write,trap) entry(b0)",
             "block b0(table:readbuf,x:u64)",
             "  size:usize = buffer.len(table)",
             f'  wanted:usize = const() {{"value":{TABLE_BYTES}}}',
             "  size_lower:usize = int.sub.checked(size,wanted)",
             "  size_upper:usize = int.sub.checked(wanted,size)",
             '  zero:u64 = const() {"value":0}']
    for i, word in enumerate(HEADER):
        lines += [f'  ho{i}:usize = const() {{"value":{8*i}}}',
                  f"  hv{i}:u64 = buffer.load.u64.le(table,ho{i})",
                  f'  he{i}:u64 = const() {{"value":{word}}}',
                  f"  hd{i}:u64 = bit.xor(hv{i},he{i})",
                  f"  hg{i}:u64 = int.sub.checked(zero,hd{i})"]
    lines += ['  sign_mask:u64 = const() {"value":9223372036854775808}',
              '  magnitude_mask:u64 = const() {"value":9223372036854775807}',
              "  sign:u64 = bit.and(x,sign_mask)",
              "  magnitude:u64 = bit.and(x,magnitude_mask)",
              "  negative:bool = compare.ne(sign,zero)",
              "  negative_magnitude:u64 = select(negative,magnitude,zero)",
              "  nonnegative:u64 = int.sub.checked(zero,negative_magnitude)",
              '  largest_finite:u64 = const() {"value":9218868437227405311}',
              "  finite:u64 = int.sub.checked(largest_finite,magnitude)",
              '  sixteen_bits:u64 = const() {"value":4625196817309499392}',
              "  saturated:bool = compare.ge(magnitude,sixteen_bits)",
              "  branch saturated tail(table) interior(table,magnitude)",
              "block tail(tt:readbuf)",
              f'  terminal_offset:usize = const() {{"value":{ENDPOINT_OFFSET+N*8}}}',
              "  terminal:u64 = buffer.load.u64.le(tt,terminal_offset)",
              "  ret(terminal)",
              "block interior(ti:readbuf,mag:u64)",
              '  argument:u64 = call(mag) {"function":"argument_q58"}',
              '  low0:u64 = const() {"value":0}',
              f'  high0:u64 = const() {{"value":{N}}}',
              '  one:u64 = const() {"value":1}',
              '  eight:u64 = const() {"value":8}',
              f'  coordinate_base:u64 = const() {{"value":{COORDINATE_OFFSET}}}']
    for i in range(8):
        lines += [f"  sum{i}:u64 = int.add.checked(low{i},high{i})",
                  f"  mid{i}:u64 = int.shr.checked(sum{i},one)",
                  f"  rel{i}:u64 = int.mul.checked(mid{i},eight)",
                  f"  addr{i}:u64 = int.add.checked(coordinate_base,rel{i})",
                  f'  offset{i}:usize = int.cast(addr{i}) {{"mode":"checked"}}',
                  f"  bound{i}:u64 = buffer.load.u64.le(ti,offset{i})",
                  f"  less{i}:bool = compare.lt(argument,bound{i})",
                  f"  low{i+1}:u64 = select(less{i},low{i},mid{i})",
                  f"  high{i+1}:u64 = select(less{i},mid{i},high{i})"]
    lines += ["  separation:u64 = int.sub.checked(high8,low8)",
              "  separation_lower:u64 = int.sub.checked(separation,one)",
              "  separation_upper:u64 = int.sub.checked(one,separation)",
              "  index_bytes:u64 = int.mul.checked(low8,eight)",
              "  left_address:u64 = int.add.checked(coordinate_base,index_bytes)",
              "  right_address:u64 = int.add.checked(left_address,eight)",
              '  left_offset:usize = int.cast(left_address) {"mode":"checked"}',
              '  right_offset:usize = int.cast(right_address) {"mode":"checked"}',
              "  left:u64 = buffer.load.u64.le(ti,left_offset)",
              "  right:u64 = buffer.load.u64.le(ti,right_offset)",
              "  width:u64 = int.sub.checked(right,left)",
              '  exponent:u64 = call(width) {"function":"highest_bit"}',
              "  expected_width:u64 = int.shl.checked(one,exponent)",
              "  width_lower:u64 = int.sub.checked(width,expected_width)",
              "  width_upper:u64 = int.sub.checked(expected_width,width)",
              '  fiftyeight:u64 = const() {"value":58}',
              "  shift:u64 = int.sub.checked(fiftyeight,exponent)",
              '  two:u64 = const() {"value":2}',
              '  seven:u64 = const() {"value":7}',
              "  shift_lower:u64 = int.sub.checked(shift,two)",
              "  shift_upper:u64 = int.sub.checked(seven,shift)",
              "  local:u64 = int.sub.checked(argument,left)",
              "  local_upper:u64 = int.sub.checked(right,argument)",
              "  s:u64 = int.shl.checked(local,shift)",
              f'  scale:u64 = const() {{"value":{SCALE}}}',
              "  remaining:u64 = int.sub.checked(scale,s)",
              f'  endpoint_base:u64 = const() {{"value":{ENDPOINT_OFFSET}}}',
              "  a_address:u64 = int.add.checked(endpoint_base,index_bytes)",
              "  b_address:u64 = int.add.checked(a_address,eight)",
              '  a_offset:usize = int.cast(a_address) {"mode":"checked"}',
              '  b_offset:usize = int.cast(b_address) {"mode":"checked"}',
              "  a:u64 = buffer.load.u64.le(ti,a_offset)",
              "  b:u64 = buffer.load.u64.le(ti,b_offset)",
              '  row_bytes:u64 = const() {"value":152}',
              "  row_relative:u64 = int.mul.checked(low8,row_bytes)",
              f'  coefficient_base:u64 = const() {{"value":{COEFFICIENT_OFFSET}}}',
              "  row_address:u64 = int.add.checked(coefficient_base,row_relative)"]
    for j in reversed(range(19)):
        lines += [f'  q_delta{j}:u64 = const() {{"value":{8*j}}}',
                  f"  q_address{j}:u64 = int.add.checked(row_address,q_delta{j})",
                  f'  q_offset{j}:usize = int.cast(q_address{j}) {{"mode":"checked"}}',
                  f"  q{j}:u64 = buffer.load.u64.le(ti,q_offset{j})"]
        if j == 18:
            current = "q18"
        else:
            lines += [f'  mul{j}:u64 = call({current},s) {{"function":"qmul"}}',
                      f"  p{j}:u64 = int.add.wrap(mul{j},q{j})"]
            current = f"p{j}"
    lines += ["  difference:u64 = int.sub.wrap(b,a)",
              '  linear:u64 = call(difference,s) {"function":"qmul"}',
              f'  first:u64 = call({current},s) {{"function":"qmul"}}',
              '  nonlinear:u64 = call(first,remaining) {"function":"qmul"}',
              "  chord:u64 = int.add.wrap(a,linear)",
              "  value:u64 = int.add.wrap(chord,nonlinear)",
              "  ret(value)", "end"]
    return "\n".join(lines)


SIGNED_ENCODER = r"""
fn signed_encode_q58(q:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(q:u64)
  magnitude:u64 = call(q) {"function":"signed_abs"}
  positive:u64 = call(magnitude) {"function":"encode_unsigned_q58"}
  mask:u64 = const() {"value":9223372036854775808}
  sign:u64 = bit.and(q,mask)
  result:u64 = bit.or(positive,sign)
  ret(result)
end
fn financial_feedback_g64(table:readbuf,out:mutbuf,x:u64) -> (u32) effects(read,write,trap) entry(b0)
block b0(table:readbuf,out:mutbuf,x:u64)
  count:usize = buffer.len(out)
  required:usize = const() {"value":8}
  lower:usize = int.sub.checked(count,required)
  upper:usize = int.sub.checked(required,count)
  value:u64 = call(table,x) {"function":"field_q58"}
  encoded:u64 = call(value) {"function":"signed_encode_q58"}
  offset:usize = const() {"value":0}
  buffer.store.u64.le(out,offset,encoded)
  ok:u32 = const() {"value":0}
  ret(ok)
end
"""


def source_text():
    parts = ["hia-asm.v1 hepta.hia.program.v9 hcsn_financial_feedback_q58_v1",
             "exports(financial_feedback_g64)", HELPERS.strip(),
             highest_bit(), field_function(), SIGNED_ENCODER.strip()]
    return "\n".join(parts)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as file:
        file.write(source_text())
