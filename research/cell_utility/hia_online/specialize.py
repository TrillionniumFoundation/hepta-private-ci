"""Generate HIA source only. The pinned native compiler still emits the artifact."""
import hashlib
from .check import HERE,require

VERSIONS = ("original","unrolled","rows","terms")


def fixed(name,buf):
    write = name=="write32"
    arguments = (("output:mutbuf, offset:usize, value:u64") if write
                 else "input:"+buf+", offset:usize, width:usize")
    result = "(u32) effects(write,trap)" if write else "(u64) effects(read,trap)"
    lines = [f"fn {name}({arguments}) -> {result} entry(entry)",f"block entry({arguments})"]
    for i in range(4):
        lines.append(f'  step{i}:usize = const() {{"value":{i}}}')
        lines.append(f'  pos{i}:usize = int.add.wrap(offset,step{i})')
        lines.append(f'  amt{i}:u64 = const() {{"value":{8*i}}}')
        if write:
            lines.append(f'  word{i}:u64 = int.shr.checked(value,amt{i})')
            lines.append(f'  byte{i}:u8 = int.cast(word{i}) {{"mode":"wrap"}}')
            lines.append(f'  _ = buffer.store(output,pos{i},byte{i})')
        else:
            lines.append(f'  byte{i}:u8 = buffer.load(input,pos{i})')
            lines.append(f'  word{i}:u64 = int.cast(byte{i}) {{"mode":"wrap"}}')
            lines.append(f'  part{i}:u64 = int.shl.checked(word{i},amt{i})')
            if i:
                left = "part0" if i==1 else "bits"+str(i-1)
                lines.append(f'  bits{i}:u64 = bit.or({left},part{i})')
    if write:
        lines.append('  ok:u32 = const() {"value":0}')
        lines.append("  ret(ok)")
    else:
        lines.append("  ret(bits3)")
    return "\n".join(lines+["end",""])


def replace(s,source,out):
    require(s.count(source)==1,"unexpected original HIA block")
    return s.replace(source,out)


def generate(version):
    digest = "d8329c5786ef479da852382429df3f4b902832d59573cc11dc665524620cf9a2"
    source = (HERE/"joint.hepta").read_bytes()
    require(version in VERSIONS and hashlib.sha256(source).hexdigest()==digest,"input")
    if version=="original":
        return source
    s = source.decode().split("fn hr_read(",1)[0]
    s = replace(s,"hepta_research_joint_q16_v1","hepta_research_fast_"+version)
    s += "\n".join(fixed(k,t) for k,t in [("hr_read","readbuf"),("write32","mutbuf"),("read_mut","mutbuf")])
    if version in ("rows","terms"):
        s = replace(s,"  jump reduce(lo,ls,lkb,lh,lfirst,lnb,li,lib,factor,li)",'''  lzero:u64 = const() {"value":0}
  lskip:bool = compare.eq(factor,lzero)
  lw:usize = const() {"value":4}
  lstride:usize = const() {"value":268}
  lnext:usize = int.add.wrap(li,lw)
  lbase:usize = int.add.wrap(lib,lstride)
  branch lskip rowend(lo,ls,lkb,lh,lfirst,lnb,lnext,lbase) reduce(lo,ls,lkb,lh,lfirst,lnb,li,lib,factor,li)''')
    if version=="terms":
        s = replace(s,'  old:u64 = call(rs,dst) {"function":"get"}', '''  rzero:u64 = const() {"value":0}
  rskip:bool = compare.eq(coeff,rzero)
  branch rskip resume(ro,rs,rkb,rh,rfirst,rnb,ri,rib,rf,rj) calculate(ro,rs,rkb,rh,rfirst,rnb,ri,rib,rf,rj,dst,coeff)
block calculate(co:mutbuf,cs:mutbuf,ckb:usize,ch:u64,cfirst:usize,cnb:usize,ci:usize,cib:usize,cf:u64,cj:usize,cdst:usize,ccoeff:u64)
  old:u64 = call(cs,cdst) {"function":"get"}''')
        s = replace(s,"wrap(rf,coeff)","wrap(cf,ccoeff)")
        s = replace(s,"call(product,rh)","call(product,ch)")
        s = replace(s,"update(ro,rs,rkb,rh,rfirst,rnb,ri,rib,rf,rj,dst,newval)",
                       "update(co,cs,ckb,ch,cfirst,cnb,ci,cib,cf,cj,cdst,newval)")
        s = replace(s,'''block update(uo:mutbuf,us:mutbuf,ukb:usize,uh:u64,ufirst:usize,unb:usize,ui:usize,uib:usize,uf:u64,uj:usize,udst:usize,uval:u64)
  done:u32 = call(us,udst,uval) {"function":"put"}''','''block update(fo:mutbuf,fs:mutbuf,fkb:usize,fh:u64,ffirst:usize,fnb:usize,fi:usize,fib:usize,ff:u64,fj:usize,fdst:usize,fval:u64)
  done:u32 = call(fs,fdst,fval) {"function":"put"}
  jump resume(fo,fs,fkb,fh,ffirst,fnb,fi,fib,ff,fj)
block resume(uo:mutbuf,us:mutbuf,ukb:usize,uh:u64,ufirst:usize,unb:usize,ui:usize,uib:usize,uf:u64,uj:usize)''')
        s = replace(s,'  prior:u64 = call(ms,weight) {"function":"get"}', '''  mzero:u64 = const() {"value":0}
  mskip:bool = compare.eq(gij,mzero)
  four_skip:usize = const() {"value":4}
  width_skip:usize = const() {"value":268}
  skip_j:usize = int.add.wrap(mj,four_skip)
  skip_b:usize = int.add.wrap(mjb,width_skip)
  branch mskip dot(mo,ms,mi,mb,ma,skip_j,skip_b,mt) weighted(mo,ms,mi,mb,ma,skip_j,skip_b,mt,gij,weight)
block weighted(yo2:mutbuf,ys2:mutbuf,yi2:usize,yb2:usize,ya2:usize,yj2:usize,yjb2:usize,yt2:u64,yg2:u64,yw2:usize)
  prior:u64 = call(ys2,yw2) {"function":"get"}''')
        s = s[:s.index('  term:u64 = int.mul.wrap(gij,prior)')]+'''  term:u64 = int.mul.wrap(yg2,prior)
  reduced:u64 = int.sub.wrap(yt2,term)
  jump dot(yo2,ys2,yi2,yb2,ya2,yj2,yjb2,reduced)
'''+s[s.index('block solve('):]
    return s.encode()
