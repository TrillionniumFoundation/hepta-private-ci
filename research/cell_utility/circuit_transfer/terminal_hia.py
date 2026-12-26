"""HIA v8 binary64 terminal scores for the bounded conditional decision."""
from hashlib import sha256
from native_head import check, compile_head

PIN = "1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2"


def wrap(primitives):
    check(sha256(primitives).hexdigest() == PIN, "arithmetic identity")
    body = primitives.decode().split("\n",1)[1].split("fn f64_add_rne(",1)[0]
    text = '''hia-asm.v1 hepta.hia.program.v8 conditional_terminal_48
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  nin:usize = buffer.len(input)
  nout:usize = buffer.len(output)
  isize:usize = const() {"value":24}
  osize:usize = const() {"value":48}
  ni:bool = compare.eq(nin,isize)
  no:bool = compare.eq(nout,osize)
  fit:bool = bool.and(ni,no)
  branch fit readin(input,output) extent()
block readin(d:readbuf,b:mutbuf)
  i0:usize = const() {"value":0}
  i1:usize = const() {"value":8}
  i2:usize = const() {"value":16}
  rp:u64 = call(d,i0) {"function":"load_word64"}
  rc:u64 = call(d,i1) {"function":"load_word64"}
  rt:u64 = call(d,i2) {"function":"load_word64"}
  negzero:u64 = const() {"value":9223372036854775808}
  maxp:u64 = const() {"value":4607182418800017408}
  maxc:u64 = const() {"value":4611686018427387904}
  maxt:u64 = const() {"value":4613937818241073152}
  mask:u64 = const() {"value":9223372036854775807}
  p1:bool = compare.le(rp,maxp)
  p2:bool = compare.eq(rp,negzero)
  pc:bool = bool.or(p1,p2)
  c1:bool = compare.le(rc,maxc)
  c2:bool = compare.eq(rc,negzero)
  cc:bool = bool.or(c1,c2)
  t1:bool = compare.le(rt,maxt)
  tabs:u64 = bit.and(rt,mask)
  t2:bool = compare.le(tabs,maxp)
  tc:bool = bool.or(t1,t2)
  ok2:bool = bool.and(pc,cc)
  ok3:bool = bool.and(ok2,tc)
  branch ok3 compute(b,rp,rc,rt) invalid()
block compute(out:mutbuf,p:u64,c:u64,t:u64)
  zero:u64 = const() {"value":0}
  sign:u64 = const() {"value":9223372036854775808}
  absbits:u64 = const() {"value":9223372036854775807}
  one:u64 = const() {"value":4607182418800017408}
  two:u64 = const() {"value":4611686018427387904}
  gain:u64 = const() {"value":4612811918334230528}
  negone:u64 = bit.xor(one,sign)
  negt:u64 = bit.xor(t,sign)
  x:u64 = call(c,negt) {"function":"f64_add_word"}
  xp:u64 = call(x,one) {"function":"f64_add_word"}
  xm:u64 = call(x,negone) {"function":"f64_add_word"}
  bp:bool = compare.lt(xp,sign)
  bm:bool = compare.lt(xm,sign)
  plus:u64 = select(bp,xp,zero)
  minus:u64 = select(bm,xm,zero)
  nminus:u64 = bit.xor(minus,sign)
  diff:u64 = call(plus,nminus) {"function":"f64_add_word"}
  scale:u64 = call(gain,diff) {"function":"f64_mul_word"}
  a:u64 = call(one,scale) {"function":"f64_add_word"}
  nxabs:u64 = bit.or(x,sign)
  remain:u64 = call(one,nxabs) {"function":"f64_add_word"}
  active:bool = compare.lt(remain,sign)
  pos:u64 = select(active,remain,zero)
  rho:u64 = call(gain,pos) {"function":"f64_mul_word"}
  nr:u64 = bit.xor(rho,sign)
  twice:u64 = call(two,p) {"function":"f64_mul_word"}
  belief:u64 = call(twice,negone) {"function":"f64_add_word"}
  z:u64 = call(a,belief) {"function":"f64_mul_word"}
  nz:u64 = bit.xor(z,sign)
  put:u64 = call(nz,nr) {"function":"f64_add_word"}
  take:u64 = call(z,nr) {"function":"f64_add_word"}
  putabs:u64 = bit.and(put,absbits)
  putnz:bool = compare.gt(putabs,zero)
  putpos:bool = compare.lt(put,sign)
  useput:bool = bool.and(putnz,putpos)
  takeabs:u64 = bit.and(take,absbits)
  takenz:bool = compare.gt(takeabs,zero)
  takepos:bool = compare.lt(take,sign)
  usetake:bool = bool.and(takenz,takepos)
  four:u64 = const() {"value":4}
  five:u64 = const() {"value":5}
  partial:u64 = select(usetake,five,zero)
  choice:u64 = select(useput,four,partial)
'''
    for j, word in enumerate(("a","rho","zero","put","take","choice")):
        text += f'  at{j}:usize = const() {{"value":{8*j}}}\n'
        text += f'  wrote{j}:u32 = call(out,at{j},{word}) {{"function":"saveword"}}\n'
    text += '''  ok:u32 = const() {"value":0}
  ret(ok)
block extent()
  wrong:u32 = const() {"value":1}
  ret(wrong)
block invalid()
  outside:u32 = const() {"value":2}
  ret(outside)
end
fn saveword(dst:mutbuf,offset:usize,val:u64) -> (u32) effects(write,trap) entry(entry)
block entry(dst:mutbuf,offset:usize,val:u64)
'''
    for j in range(8):
        text += f'''  delta{j}:usize = const() {{"value":{j}}}
  where{j}:usize = int.add.checked(offset,delta{j})
  by{j}:u64 = const() {{"value":{8*j}}}
  part{j}:u64 = int.shr.checked(val,by{j})
  byte{j}:u8 = int.cast(part{j}) {{"mode":"wrap"}}
  _ = buffer.store(dst,where{j},byte{j})
'''
    return (text + '  done:u32 = const() {"value":0}\n  ret(done)\nend\n' + body).encode()


def build(hia, cc, prims, work):
    raw = wrap(prims.read_bytes())
    return compile_head(hia, cc, work, 48, generator=lambda _: raw)
