"""Use the same logic inside a validated row-oriented HIA wrapper."""
from planes_hia import logic
from planes_read import parse


def args(prefix,n,dtype=""):
    return ",".join(f"{prefix}{i}{dtype}" for i in range(n))


def emit_rows(nodes):
    operations, bits, gates = logic(nodes)
    lines = ["""hia-asm.v1 hepta.hia.program.v8 six_fields_rows
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  size:usize = buffer.len(input)
  count:usize = buffer.len(output)
  width:usize = const() {"value":6}
  at_least:usize = const() {"value":1}
  at_most:usize = const() {"value":64}
  required:usize = int.mul.wrap(width,count)
  exact:bool = compare.eq(size,required)
  lower:bool = compare.ge(count,at_least)
  upper:bool = compare.le(count,at_most)
  valid:bool = bool.and(lower,upper)
  enough:bool = bool.and(valid,exact)
  z:usize = const() {"value":0}
  blank:u64 = const() {"value":0}""",
        '  branch enough collect(input,output,z,'+','.join(['blank']*12)+') bad()',
        'block collect(buf:readbuf,dst:mutbuf,j:usize,'+args('a',12,':u64')+')',
        '  stride:usize = const() {"value":6}',
        '  pos:usize = int.mul.wrap(j,stride)',
        '  shift:u64 = int.cast(j) {"mode":"wrap"}',
        '  unit:u64 = const() {"value":1}',
        '  limit:u8 = const() {"value":3}']
    for i in range(6):
        lines.extend([
            f'  d{i}:usize = const() {{"value":{i}}}',
            f'  p{i}:usize = int.add.wrap(pos,d{i})',
            f'  raw{i}:u8 = buffer.load(buf,p{i})',
            f'  small{i}:bool = compare.le(raw{i},limit)',
            f'  v{i}:u64 = int.cast(raw{i}) {{"mode":"wrap"}}',
            f'  r{2*i}:u64 = bit.and(v{i},unit)',
            f'  rhs{i}:u64 = int.shr.checked(v{i},unit)',
            f'  r{2*i+1}:u64 = bit.and(rhs{i},unit)'])
        if i:
            last = "small0" if i==1 else f"good{i-1}"
            lines.append(f'  good{i}:bool = bool.and({last},small{i})')
        for k in (2*i,2*i+1):
            lines.append(f'  b{k}:u64 = int.shl.checked(r{k},shift)')
            lines.append(f'  q{k}:u64 = bit.or(a{k},b{k})')
    lines.extend([
        '  inc:usize = const() {"value":1}',
        '  lane:usize = int.add.wrap(j,inc)',
        '  branch good5 next(buf,dst,lane,'+args("q",12)+') field_error()',
        'block next(ni:readbuf,no:mutbuf,nj:usize,'+args("c",12,":u64")+')',
        '  nn:usize = buffer.len(no)',
        '  done:bool = compare.eq(nj,nn)',
        '  branch done apply(no,nn,'+args("c",12)+') collect(ni,no,nj,'+args("c",12)+')',
        'block apply(out:mutbuf,rows:usize,'+args("x",12,":u64")+')',
        '  zero:u64 = const() {"value":0}',
        '  one:u64 = const() {"value":1}',
        '  full:u64 = int.sub.wrap(zero,one)',
        *operations,
        '  start:usize = const() {"value":0}',
        '  jump write(out,rows,start,'+','.join(bits)+')',
        'block write(wo:mutbuf,wn:usize,wj:usize,t0:u64,t1:u64,t2:u64)',
        '  step:usize = const() {"value":1}',
        '  half:u64 = const() {"value":1}',
        '  two:u64 = const() {"value":2}',
        '  bit0:u64 = bit.and(t0,half)',
        '  bit1:u64 = bit.and(t1,half)',
        '  bit2:u64 = bit.and(t2,half)',
        '  u1:u64 = int.shl.checked(bit1,half)',
        '  u2:u64 = int.shl.checked(bit2,two)',
        '  m:u64 = bit.or(bit0,u1)',
        '  id:u64 = bit.or(m,u2)',
        '  code:u8 = int.cast(id) {"mode":"wrap"}',
        '  _ = buffer.store(wo,wj,code)',
        '  t3:u64 = int.shr.checked(t0,half)',
        '  t4:u64 = int.shr.checked(t1,half)',
        '  t5:u64 = int.shr.checked(t2,half)',
        '  wi:usize = int.add.wrap(wj,step)',
        '  finished:bool = compare.eq(wi,wn)',
        '  branch finished success() write(wo,wn,wi,t3,t4,t5)',
        'block success()',
        '  ok:u32 = const() {"value":0}',
        '  ret(ok)',
        'block bad()',
        '  invalid:u32 = const() {"value":100}',
        '  ret(invalid)',
        'block field_error()',
        '  bad_field:u32 = const() {"value":101}',
        '  ret(bad_field)',
        'end',''])
    return "\n".join(lines).encode(),gates


def rows(config,weights):
    return emit_rows(parse(config,weights))
