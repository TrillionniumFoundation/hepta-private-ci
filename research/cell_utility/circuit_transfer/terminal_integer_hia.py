"""Generate a bounded integer sign computation for real binary64 terminal inputs."""
import ctypes as C
from hashlib import sha256
from native_head import check,compile_head
from registered_native import SOURCE_SHA

BINS = 68
WORK = BINS*8
CAP = 256

ENTRY = '''hia-asm.v1 hepta.hia.program.v8 exact_terminal_sign_v1
fn f0(input:readbuf,out:mutbuf,work:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,out:mutbuf,work:mutbuf)
  n:usize = buffer.len(out)
  w:usize = buffer.len(work)
  size:usize = const() {"value":544}
  cap:usize = const() {"value":2048}
  mask:usize = const() {"value":7}
  zero:usize = const() {"value":0}
  rem:usize = bit.and(n,mask)
  enough:bool = compare.eq(w,size)
  group:bool = compare.eq(rem,zero)
  some:bool = compare.gt(n,zero)
  small:bool = compare.le(n,cap)
  a1:bool = bool.and(enough,group)
  a2:bool = bool.and(some,small)
  ok:bool = bool.and(a1,a2)
  branch ok extent(input,out,work,n) bad()
block extent(d:readbuf,b:mutbuf,m:mutbuf,sz:usize)
  ni:usize = buffer.len(d)
  three:usize = const() {"value":3}
  required:usize = int.mul.checked(sz,three)
  zeroi:usize = const() {"value":0}
  shape:bool = compare.eq(ni,required)
  branch shape scan(d,b,m,ni,zeroi) bad()
block scan(rd:readbuf,wr:mutbuf,mem:mutbuf,endpos:usize,cur:usize)
  pending:bool = compare.lt(cur,endpos)
  z0:usize = const() {"value":0}
  branch pending validate(rd,wr,mem,endpos,cur) emit(rd,wr,mem,endpos,z0,z0)
block validate(vd:readbuf,vo:mutbuf,vm:mutbuf,vn:usize,vi:usize)
  eight:usize = const() {"value":8}
  i1:usize = int.add.checked(vi,eight)
  i2:usize = int.add.checked(i1,eight)
  i3:usize = int.add.checked(i2,eight)
  p:u64 = call(vd,vi) {"function":"load64ro"}
  c:u64 = call(vd,i1) {"function":"load64ro"}
  t:u64 = call(vd,i2) {"function":"load64ro"}
  nz:u64 = const() {"value":9223372036854775808}
  maxp:u64 = const() {"value":4607182418800017408}
  maxc:u64 = const() {"value":4611686018427387904}
  maxt:u64 = const() {"value":4613937818241073152}
  absmask:u64 = const() {"value":9223372036854775807}
  p1:bool = compare.le(p,maxp)
  p2:bool = compare.eq(p,nz)
  pc:bool = bool.or(p1,p2)
  c1:bool = compare.le(c,maxc)
  c2:bool = compare.eq(c,nz)
  cc:bool = bool.or(c1,c2)
  t1:bool = compare.le(t,maxt)
  tabs:u64 = bit.and(t,absmask)
  t2:bool = compare.le(tabs,maxp)
  tc:bool = bool.or(t1,t2)
  both:bool = bool.and(pc,cc)
  good:bool = bool.and(both,tc)
  branch good scan(vd,vo,vm,vn,i3) rejected()
block emit(di:readbuf,doe:mutbuf,aux:mutbuf,limit:usize,index:usize,dst:usize)
  left:bool = compare.lt(index,limit)
  branch left decide(di,doe,aux,limit,index,dst) done()
block decide(din:readbuf,dout:mutbuf,tmp:mutbuf,stop:usize,at:usize,pos:usize)
  width:usize = const() {"value":8}
  nxt:usize = int.add.checked(pos,width)
  ci:usize = int.add.checked(at,width)
  ti:usize = int.add.checked(ci,width)
  after:usize = int.add.checked(ti,width)
  rp:u64 = call(din,at) {"function":"load64ro"}
  rc:u64 = call(din,ci) {"function":"load64ro"}
  rt:u64 = call(din,ti) {"function":"load64ro"}
  action:u64 = call(tmp,rp,rc,rt) {"function":"choose"}
  saved:u32 = call(dout,pos,action) {"function":"store64"}
  jump emit(din,dout,tmp,stop,after,nxt)
block done()
  passcode:u32 = const() {"value":0}
  ret(passcode)
block bad()
  err:u32 = const() {"value":1}
  ret(err)
block rejected()
  error:u32 = const() {"value":2}
  ret(error)
end
'''

CHOOSE = '''fn choose(b:mutbuf,rp:u64,rc:u64,t:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(b:mutbuf,rp:u64,rc:u64,t:u64)
  clear:u8 = const() {"value":0}
  _ = buffer.fill(b,clear)
  mask:u64 = const() {"value":9223372036854775807}
  sign:u64 = const() {"value":9223372036854775808}
  p:u64 = bit.and(rp,mask)
  c:u64 = bit.and(rc,mask)
  h:u64 = bit.and(t,mask)
  negative:bool = compare.ge(t,sign)
  cflags:bool = compare.ge(c,h)
  right:bool = bool.or(negative,cflags)
  half:u64 = const() {"value":4602678819172646912}
  one:u64 = const() {"value":4607182418800017408}
  upper:bool = compare.gt(p,half)
  nonhalf:bool = compare.ne(p,half)
  lower:bool = bool.not(upper)
  extra:bool = compare.ne(right,upper)
  nt:bool = compare.ne(negative,upper)
  npt:bool = bool.not(nt)
  z:u64 = const() {"value":0}
  a:u64 = const() {"value":1}
  k:u64 = const() {"value":5}
  s:u64 = const() {"value":6}
  r:u64 = const() {"value":7}
  fixed:u64 = select(upper,s,a)
  cond:u64 = select(extra,k,z)
  r1:u32 = call(b,one,one,fixed,upper) {"function":"term"}
  r2:u32 = call(b,p,one,r,lower) {"function":"term"}
  r3:u32 = call(b,p,c,k,lower) {"function":"term"}
  r4:u32 = call(b,p,h,k,nt) {"function":"term"}
  r5:u32 = call(b,c,one,cond,upper) {"function":"term"}
  r6:u32 = call(b,h,one,cond,npt) {"function":"term"}
  wins:bool = call(b) {"function":"positive"}
  submit:bool = bool.and(nonhalf,wins)
  put:u64 = const() {"value":4}
  take:u64 = const() {"value":5}
  side:u64 = select(upper,take,put)
  picked:u64 = select(submit,side,z)
  ret(picked)
end
'''


def multiply():
    code = '''fn term(b:mutbuf,x:u64,y:u64,k:u64,neg:bool) -> (u32) effects(read,write,trap) entry(entry)
block entry(b:mutbuf,x:u64,y:u64,k:u64,neg:bool)
  zero:u64 = const() {"value":0}
  px:bool = compare.ne(x,zero)
  py:bool = compare.ne(y,zero)
  pk:bool = compare.ne(k,zero)
  xy:bool = bool.and(px,py)
  active:bool = bool.and(xy,pk)
  branch active expand(b,x,y,k,neg) skip()
block expand(buf:mutbuf,u:u64,v:u64,mul:u64,ns:bool)
  z:u64 = const() {"value":0}
  one:u64 = const() {"value":1}
  mant:u64 = const() {"value":52}
  hidden:u64 = const() {"value":4503599627370496}
  mask:u64 = const() {"value":4503599627370495}
  split:u64 = const() {"value":27}
  low:u64 = const() {"value":134217727}
'''
    for key in ("u","v"):
        code += f'''  e{key}:u64 = int.shr.checked({key},mant)
  f{key}:u64 = bit.and({key},mask)
  normal{key}:bool = compare.ne(e{key},z)
  add{key}:u64 = select(normal{key},hidden,z)
  m{key}:u64 = bit.or(f{key},add{key})
  max{key}:u64 = select(normal{key},e{key},one)
  pow{key}:u64 = int.sub.checked(max{key},one)
  {key}0:u64 = bit.and(m{key},low)
  {key}1:u64 = int.shr.checked(m{key},split)
'''
    code += '''  base:u64 = int.add.checked(powu,powv)
  middle:u64 = int.add.checked(base,split)
  top:u64 = int.add.checked(middle,split)
'''
    for label,ex in (("00","base"),("01","middle"),("10","middle"),("11","top")):
        code += f'''  piece{label}:u64 = int.mul.checked(u{label[0]},v{label[1]})
  times{label}:u64 = int.mul.checked(piece{label},mul)
  saved{label}:u32 = call(buf,times{label},{ex},ns) {{"function":"shifted"}}
'''
    return code+'''  ret(saved11)
block skip()
  none:u32 = const() {"value":0}
  ret(none)
end
'''

SUM = '''fn shifted(b:mutbuf,v:u64,e:u64,neg:bool) -> (u32) effects(read,write,trap) entry(entry)
block entry(b:mutbuf,v:u64,e:u64,neg:bool)
  five:u64 = const() {"value":5}
  p:u64 = const() {"value":31}
  w:u64 = const() {"value":32}
  eight:u64 = const() {"value":8}
  mask:u64 = const() {"value":4294967295}
  i:u64 = int.shr.checked(e,five)
  byte:u64 = int.mul.checked(i,eight)
  r:u64 = bit.and(e,p)
  back:u64 = int.sub.checked(w,r)
  low:u64 = bit.and(v,mask)
  head:u64 = int.shl.checked(low,r)
  first:u64 = bit.and(head,mask)
  tail:u64 = int.shr.checked(v,back)
  second:u64 = bit.and(tail,mask)
  third:u64 = int.shr.checked(tail,w)
  width:usize = const() {"value":8}
  x:usize = int.cast(byte) {"mode":"wrap"}
  y:usize = int.add.checked(x,width)
  z:usize = int.add.checked(y,width)
  a:u32 = call(b,x,first,neg) {"function":"acc"}
  c:u32 = call(b,y,second,neg) {"function":"acc"}
  d:u32 = call(b,z,third,neg) {"function":"acc"}
  ret(d)
end
fn acc(b:mutbuf,i:usize,d:u64,neg:bool) -> (u32) effects(read,write,trap) entry(entry)
block entry(b:mutbuf,i:usize,d:u64,neg:bool)
  zero:u64 = const() {"value":0}
  minus:u64 = int.sub.wrap(zero,d)
  step:u64 = select(neg,minus,d)
  prev:u64 = call(b,i) {"function":"load64rw"}
  now:u64 = int.add.wrap(prev,step)
  saved:u32 = call(b,i,now) {"function":"store64"}
  ret(saved)
end
fn positive(data:mutbuf) -> (bool) effects(read,trap) entry(entry)
block entry(data:mutbuf)
  pos:usize = const() {"value":0}
  amount:u64 = const() {"value":0}
  jump scan(data,pos,amount,amount)
block scan(b:mutbuf,i:usize,carry:u64,any:u64)
  slot:u64 = call(b,i) {"function":"load64rw"}
  raw:u64 = int.add.wrap(slot,carry)
  mask:u64 = const() {"value":4294967295}
  digit:u64 = bit.and(raw,mask)
  used:u64 = bit.or(any,digit)
  limit:u64 = const() {"value":9223372036854775808}
  neg:bool = compare.ge(raw,limit)
  width:u64 = const() {"value":32}
  upper:u64 = int.shr.checked(raw,width)
  fill:u64 = const() {"value":18446744069414584320}
  ext:u64 = bit.or(upper,fill)
  c:u64 = select(neg,ext,upper)
  stride:usize = const() {"value":8}
  endpos:usize = const() {"value":544}
  after:usize = int.add.checked(i,stride)
  more:bool = compare.lt(after,endpos)
  branch more scan(b,after,c,used) result(c,used)
block result(top:u64,low:u64)
  z:u64 = const() {"value":0}
  nonnegative:bool = compare.eq(top,z)
  nonzero:bool = compare.ne(low,z)
  yes:bool = bool.and(nonnegative,nonzero)
  ret(yes)
end
'''


def generate(patch):
    check(sha256(patch).hexdigest()==SOURCE_SHA,"word helper identity")
    raw = patch.decode()
    helpers = raw[raw.index("fn load64ro("):raw.index("fn patch_head147_f64(")]
    return (ENTRY+CHOOSE+multiply()+SUM+helpers).encode()


def build(hia,compiler,path,work):
    raw = generate(path.read_bytes())
    return compile_head(hia,compiler,work,68,generator=lambda _:raw)


def batch(kernel,frame,capacity=None,workspace=WORK):
    if capacity is None:
        capacity = (len(frame)//24)*8
    check(0<=capacity<=4104 and 0<=workspace<=WORK+8,"host bounds")
    guard = b"\xd4"*32
    def alloc(x):
        raw = guard+x+guard
        b = C.create_string_buffer(raw,len(raw))
        return b,C.byref(b,len(guard))
    src,x = alloc(frame)
    out,y = alloc(b"\xa5"*capacity)
    tmp,t = alloc(b"\xff"*workspace)
    status = kernel.invoke(x,len(frame),y,capacity,t,workspace)
    check(src.raw == guard+frame+guard,"source")
    for item in (out,tmp):
        check(item.raw[:32]==item.raw[-32:]==guard,"boundary")
    if status:
        check(out.raw[32:-32]==b"\xa5"*capacity and
              tmp.raw[32:-32]==b"\xff"*workspace,"reject mutation")
    return status,out.raw[32:-32]
