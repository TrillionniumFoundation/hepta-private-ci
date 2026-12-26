"""A Q30 sign filter with exact HIA fallback. Diagnostics have a separate binary."""
from native_head import check,compile_head
from terminal_integer_hia import generate as original

S = 1 << 30
TOL = 44*S
UNCERTAIN = 3

FILTER = '''fn quick(b:mutbuf,x:u64,y:u64,v:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(b:mutbuf,x:u64,y:u64,v:u64)
  mask:u64 = const() {"value":9223372036854775807}
  idp:u64 = bit.and(x,mask)
  idc:u64 = bit.and(y,mask)
  idt:u64 = bit.and(v,mask)
  p:u64 = call(idp) {"function":"shift30"}
  c:u64 = call(idc) {"function":"shift30"}
  t:u64 = call(idt) {"function":"shift30"}
  neg:bool = compare.ne(v,idt)
  unit:u64 = const() {"value":1073741824}
  twice:u64 = const() {"value":2147483648}
  three:u64 = const() {"value":3221225472}
  four:u64 = const() {"value":4294967296}
  eight:u64 = const() {"value":8589934592}
  gain:u64 = const() {"value":5}
  center:u64 = int.add.checked(c,three)
  plus:u64 = int.add.checked(center,t)
  minus:u64 = int.sub.checked(center,t)
  arg:u64 = select(neg,plus,minus)
  left:bool = compare.lt(arg,twice)
  right:bool = compare.gt(arg,four)
  low:u64 = select(left,twice,arg)
  k:u64 = select(right,four,low)
  over:u64 = int.mul.checked(k,gain)
  coeff:u64 = int.sub.checked(over,eight)
  inv:u64 = int.sub.checked(unit,p)
  up:bool = compare.gt(p,inv)
  small:u64 = select(up,inv,p)
  pair:u64 = int.add.checked(small,small)
  q:u64 = int.sub.checked(unit,pair)
  a:u64 = int.mul.checked(q,coeff)
  lo:u64 = int.sub.checked(k,twice)
  hi:u64 = int.sub.checked(four,k)
  first:bool = compare.lt(lo,hi)
  rest:u64 = select(first,lo,hi)
  scaled:u64 = int.mul.checked(rest,gain)
  r:u64 = int.mul.checked(scaled,unit)
  guard:u64 = const() {"value":47244640256}
  lowcut:u64 = int.add.checked(a,guard)
  highcut:u64 = int.add.checked(r,guard)
  win:bool = compare.gt(a,highcut)
  loses:bool = compare.le(lowcut,r)
  half:u64 = const() {"value":4602678819172646912}
  equal:bool = compare.eq(idp,half)
  above:bool = compare.gt(idp,half)
  stop:bool = bool.or(loses,equal)
  clear:bool = bool.or(win,stop)
  z:u64 = const() {"value":0}
  put:u64 = const() {"value":4}
  take:u64 = const() {"value":5}
  submit:u64 = select(above,take,put)
  act:u64 = select(stop,z,submit)
  branch clear finish(act) exact(b,x,y,v)
block finish(answer:u64)
  ret(answer)
block exact(tmp:mutbuf,x1:u64,y1:u64,v1:u64)
  result:u64 = call(tmp,x1,y1,v1) {"function":"choose"}
  ret(result)
end
fn shift30(w:u64) -> (u64) effects(trap) entry(entry)
block entry(w:u64)
  mant:u64 = const() {"value":52}
  mask:u64 = const() {"value":4503599627370495}
  hidden:u64 = const() {"value":4503599627370496}
  e:u64 = int.shr.checked(w,mant)
  f:u64 = bit.and(w,mask)
  m:u64 = bit.or(f,hidden)
  off:u64 = const() {"value":1045}
  maxd:u64 = const() {"value":53}
  count:u64 = int.sub.checked(off,e)
  tiny:bool = compare.ge(count,maxd)
  d:u64 = select(tiny,maxd,count)
  val:u64 = int.shr.checked(m,d)
  ret(val)
end
'''


def generate(source,diagnostic=False):
    raw = original(source).decode()
    check(raw.count('{"function":"choose"}')==1,"expected single choice site")
    body = raw.replace('{"function":"choose"}','{"function":"quick"}')
    body = body.replace("exact_terminal_sign_v1","interval_terminal_sign_v1")
    filter_text = FILTER
    if diagnostic:
        # Distinct artifact. Resolve the same control branch to a marker.
        filter_text = FILTER.replace('call(tmp,x1,y1,v1) {"function":"choose"}',
                                     'const() {"value":3}')
        body = body.replace("interval_terminal_sign_v1","interval_terminal_marks_v1")
        start = body.index("fn choose(")
        body = body[:start]+body[body.index("fn load64ro(",start):]
        j = body.index("fn load64rw(")
        body = body[:j]+body[body.index("fn store64(",j):]
    return (body+filter_text).encode()


def build(hia,cc,path,work,diagnostic=False):
    raw = generate(path.read_bytes(),diagnostic=diagnostic)
    return compile_head(hia,cc,work,31 if diagnostic else 30,generator=lambda _:raw)
