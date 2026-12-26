"""Emit two small HIA programs for the sealed 32-call policy. No labels in the selector."""
from hashlib import sha256
from pathlib import Path
from native_head import check,compile_head

HERE = Path(__file__).resolve().parent
READ = "91e9242f838e6fe0174c5f60e86322dc013d13c897bdefab0b14a8d23dd5b3e2"
ASK = int.from_bytes(b"Q32A","little")
POST = int.from_bytes(b"Q32F","little")


def start(kind,n,m,fields):
    raw = f"""hia-asm.v1 hepta.hia.program.v8 hepta_limit_{kind}_v1
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  size:usize = buffer.len(input)
  cap:usize = buffer.len(output)
  length:usize = const() {{"value":{n}}}
  room:usize = const() {{"value":{m}}}
  correct:bool = compare.{"eq" if kind=="ask" else "ge"}(size,length)
  space:bool = compare.{"eq" if kind=="ask" else "ge"}(cap,room)
  shape:bool = bool.and(correct,space)
  branch shape parse(input,output) bad_size()
block parse(hi:readbuf,ho:mutbuf)
  width:usize = const() {{"value":4}}
"""
    for t,key in enumerate(fields):
        raw += (f'  at{t}:usize = const() {{"value":{t*4}}}\n'
                f'  {key}:u64 = call(hi,at{t},width) {{"function":"hr_read"}}\n')
    return raw


def checks(prefix,tests):
    raw = ""
    last = None
    for i,(op,x,y) in enumerate(tests):
        if isinstance(y,int):
            raw += f'  {prefix}num{i}:u64 = const() {{"value":{y}}}\n'
            y = f"{prefix}num{i}"
        name = f"{prefix}ok{i}"
        raw += f"  {name}:bool = compare.{op}({x},{y})\n"
        if last:
            raw += f"  {prefix}all{i}:bool = bool.and({last},{name})\n"
            last = f"{prefix}all{i}"
        else:
            last = name
    return raw+f"  branch {last} "


def finish(ack=False):
    lib = (HERE.parent/"hia_online"/"diagonal.hepta").read_bytes()
    check(sha256(lib).hexdigest()==READ,"helper")
    text = lib.decode()
    raw = ""
    for idx,why in enumerate(("size","header","value","account")[:4 if ack else 3],1):
        raw += (f"block bad_{why}()\n"
                f'  err{idx}:u32 = const() {{"value":{idx}}}\n  ret(err{idx})\n')
    return raw+"end\n\n"+text[text.index("fn hr_read("):]


def ask():
    code = start("ask",144,8,("magic","step","src","den","balance","cutoff"))
    code += checks("hdr",[("eq","magic",ASK),("ge","step",1),("le","step",500),
                          ("lt","src",10),("ge","den",1),("le","den",266000),
                          ("le","balance",408016),("le","cutoff",32)])
    code += """init(hi,ho,step,src,den,balance,cutoff) bad_header()
block init(ii:readbuf,io:mutbuf,round:u64,source:u64,d:u64,rem:u64,h:u64)
  zero:u64 = const() {"value":0}
  stop:u64 = const() {"value":10}
  offset:usize = const() {"value":24}
  shift:u64 = const() {"value":34}
  first:u64 = int.mul.wrap(shift,d)
  unit:u64 = const() {"value":1}
  jump scan(ii,io,round,source,d,rem,h,zero,offset,stop,first,unit)
block scan(si:readbuf,so:mutbuf,n:u64,i:u64,scale:u64,b:u64,z:u64,j:u64,pos:usize,w:u64,top:u64,bot:u64)
  stride:usize = const() {"value":4}
  cpos:usize = int.add.wrap(pos,stride)
  gpos:usize = int.add.wrap(cpos,stride)
  after:usize = int.add.wrap(gpos,stride)
  prior:u64 = call(si,pos,stride) {"function":"hr_read"}
  count:u64 = call(si,cpos,stride) {"function":"hr_read"}
  total:u64 = call(si,gpos,stride) {"function":"hr_read"}
  max:u64 = const() {"value":231}
  pmax:u64 = int.mul.wrap(max,scale)
  tmax:u64 = int.mul.wrap(max,count)
"""
    code += checks("lane",[("le","prior","pmax"),("le","count",125),("le","total","tmax")])
    code += """rate(si,so,n,i,scale,b,z,j,after,w,top,bot,prior,count,total) bad_value()
block rate(ri:readbuf,ro:mutbuf,rn:u64,rs:u64,rd:u64,rb:u64,rh:u64,rj:u64,rpos:usize,rw:u64,rt:u64,ru:u64,rp:u64,rc:u64,rg:u64)
  eight:u64 = const() {"value":8}
  numer1:u64 = int.mul.wrap(eight,rp)
  numer2:u64 = int.mul.wrap(rd,rg)
  numerator:u64 = int.add.wrap(numer1,numer2)
  denominator:u64 = int.add.wrap(eight,rc)
  left:u64 = int.mul.wrap(numerator,ru)
  right:u64 = int.mul.wrap(rt,denominator)
  better:bool = compare.gt(left,right)
  low:bool = compare.lt(rj,rs)
  high:bool = compare.gt(rj,rs)
  other:bool = bool.or(low,high)
  four:u64 = const() {"value":4}
  taken:u64 = int.mul.wrap(four,rc)
  available:bool = compare.lt(taken,rn)
  eligible:bool = bool.and(other,available)
  choose:bool = bool.and(eligible,better)
  branch choose more(ri,ro,rn,rs,rd,rb,rh,rj,rpos,rj,numerator,denominator) more(ri,ro,rn,rs,rd,rb,rh,rj,rpos,rw,rt,ru)
block more(mi:readbuf,mo:mutbuf,mn:u64,ms:u64,md:u64,mb:u64,mh:u64,mj:u64,mp:usize,mw:u64,mt:u64,mu:u64)
  one:u64 = const() {"value":1}
  ten:u64 = const() {"value":10}
  following:u64 = int.add.wrap(mj,one)
  done:bool = compare.eq(following,ten)
  branch done reserve(mo,mw,mb,mh,ten) scan(mi,mo,mn,ms,md,mb,mh,following,mp,mw,mt,mu)
block reserve(out:mutbuf,offer:u64,res:u64,q:u64,none:u64)
  twenty:u64 = const() {"value":20}
  saved:u64 = int.mul.wrap(q,twenty)
  hypothetical:u64 = int.add.wrap(res,saved)
  worst:u64 = const() {"value":776}
  ok:bool = compare.ge(hypothetical,worst)
  branch ok emit(out,offer,offer) emit(out,offer,none)
block emit(buf:mutbuf,before:u64,final:u64)
  p0:usize = const() {"value":0}
  p4:usize = const() {"value":4}
  first_out:u32 = call(buf,p0,before) {"function":"write32"}
  second_out:u32 = call(buf,p4,final) {"function":"write32"}
  ret(second_out)
"""
    return (code+finish()).encode()


def post():
    code = start("post",44,12,("magic","turn","echo","peer","reply","hit","expense",
                               "oldload","oldgain","funds","tail"))
    code += """  slots:u64 = const() {"value":231}
  ceiling:u64 = int.mul.wrap(slots,oldload)
  every:u64 = const() {"value":4}
  reserved:u64 = int.mul.wrap(every,oldload)
"""
    code += checks("hdr",[("eq","magic",POST),("ge","turn",1),("le","turn",500),
                          ("eq","echo","turn"),("lt","peer",10),("eq","reply","peer"),
                          ("le","hit",1),("ge","expense",1),("le","expense",32),
                          ("lt","reserved","turn"),("le","oldgain","ceiling"),
                          ("le","funds",408016)])
    code += """layout(hi,ho,tail,hit,expense,oldload,oldgain,funds,turn) bad_header()
block layout(li:readbuf,lo:mutbuf,lk:u64,ly:u64,lc:u64,ln:u64,lg:u64,lf:u64,lt:u64)
  short:u64 = const() {"value":15}
  long:u64 = const() {"value":25}
  k1:bool = compare.eq(lk,short)
  k2:bool = compare.eq(lk,long)
  known:bool = bool.or(k1,k2)
  twenty:u64 = const() {"value":20}
  horizon:u64 = int.mul.wrap(lk,twenty)
  inside:bool = compare.le(lt,horizon)
  allowed:bool = bool.and(known,inside)
  depth:usize = int.cast(lk) {"mode":"wrap"}
  word:usize = const() {"value":4}
  tbytes:usize = int.mul.wrap(depth,word)
  ahead:usize = const() {"value":44}
  ohead:usize = const() {"value":12}
  ib:usize = int.add.wrap(ahead,tbytes)
  ob:usize = int.add.wrap(ohead,tbytes)
  actual:usize = buffer.len(li)
  room2:usize = buffer.len(lo)
  aok:bool = compare.eq(actual,ib)
  bok:bool = compare.eq(room2,ob)
  fits:bool = bool.and(aok,bok)
  correct2:bool = bool.and(fits,allowed)
  branch correct2 prep(li,lo,ahead,ohead,ib,ly,lc,ln,lg,lf) bad_size()
block prep(pi:readbuf,po:mutbuf,ip:usize,op:usize,endpos:usize,y:u64,c:u64,count:u64,gain:u64,balance:u64)
  full:u64 = const() {"value":32}
  one:u64 = const() {"value":1}
  failed:u64 = int.sub.wrap(one,y)
  insert:u64 = int.mul.wrap(c,failed)
  reward:u64 = const() {"value":200}
  bonus:u64 = int.mul.wrap(reward,y)
  left:u64 = int.sub.wrap(full,c)
  stepgain:u64 = int.add.wrap(left,bonus)
  newgain:u64 = int.add.wrap(gain,stepgain)
  newcount:u64 = int.add.wrap(count,one)
  four:u64 = const() {"value":4}
  fourbonus:u64 = int.mul.wrap(bonus,four)
  credit:u64 = int.add.wrap(balance,fourbonus)
  fourcost:u64 = int.mul.wrap(c,four)
  fee:u64 = const() {"value":8}
  debit:u64 = int.add.wrap(fourcost,fee)
  jump scan(pi,po,ip,op,endpos,balance,credit,debit,insert,insert,full,newcount,newgain)
block scan(si:readbuf,so:mutbuf,at:usize,to:usize,last:usize,b:u64,add:u64,sub:u64,origin:u64,carry:u64,prev:u64,n:u64,g:u64)
  size4:usize = const() {"value":4}
  v:u64 = call(si,at,size4) {"function":"hr_read"}
  valid:bool = compare.le(v,prev)
  branch valid sort(si,so,at,to,last,b,add,sub,origin,carry,v,n,g) bad_value()
block sort(ai:readbuf,ao:mutbuf,ax:usize,ay:usize,az:usize,ab:u64,aa:u64,asub:u64,ar:u64,ac:u64,av:u64,an:u64,ag:u64)
  take:bool = compare.ge(ac,av)
  branch take save(ai,ao,ax,ay,az,ab,aa,asub,ar,av,av,an,ag,ac) save(ai,ao,ax,ay,az,ab,aa,asub,ar,ac,av,an,ag,av)
block save(wi:readbuf,wo:mutbuf,wx:usize,wy:usize,wz:usize,wb:u64,wa:u64,ws:u64,wr:u64,wc:u64,wv:u64,wn:u64,wg:u64,outval:u64)
  wrote:u32 = call(wo,wy,outval) {"function":"write32"}
  stride:usize = const() {"value":4}
  nx:usize = int.add.wrap(wx,stride)
  ny:usize = int.add.wrap(wy,stride)
  done:bool = compare.eq(nx,wz)
  branch done settle(wo,wb,wa,ws,wr,wc,wv,wn,wg) scan(wi,wo,nx,ny,wz,wb,wa,ws,wr,wc,wv,wn,wg)
block settle(qo:mutbuf,qb:u64,qa:u64,qs:u64,qr:u64,qc:u64,qv:u64,qn:u64,qg:u64)
  mult:u64 = const() {"value":20}
  margin:u64 = int.mul.wrap(qv,mult)
  possible:u64 = int.add.wrap(qb,margin)
  limit:u64 = const() {"value":776}
  solvent:bool = compare.ge(possible,limit)
  increase:u64 = int.sub.wrap(qr,qc)
  penalty:u64 = int.mul.wrap(increase,mult)
  due:u64 = int.add.wrap(qs,penalty)
  actual_ok:bool = compare.ge(qa,due)
  accepted:bool = bool.and(solvent,actual_ok)
  total:u64 = int.sub.wrap(qa,due)
  branch accepted commit(qo,qn,qg,total) bad_account()
block commit(out:mutbuf,load2:u64,gain2:u64,funds2:u64)
  p0:usize = const() {"value":0}
  p4:usize = const() {"value":4}
  p8:usize = const() {"value":8}
  sent_n:u32 = call(out,p0,load2) {"function":"write32"}
  sent_g:u32 = call(out,p4,gain2) {"function":"write32"}
  sent_b:u32 = call(out,p8,funds2) {"function":"write32"}
  ret(sent_b)
"""
    return (code+finish(True)).encode()
