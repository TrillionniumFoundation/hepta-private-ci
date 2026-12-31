"""Assemble checked v9 numeric kernels with widened limbs and directed division."""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parent
ARITH='a83b8df72ad42c940296f6b2ef78b712c5145d7949a205eb893a7a14ef81e5ca'
DIVIDE='26803dbe15ee1e2808638e2af7e89f36d46dd6c247141803c8eaee985200fa4a'
LIMBS=192
FRAME=12+2*LIMBS+92160+4
OUT=412
HEADER=b'HIADFP09'


def read(path,pin):
    raw=(ROOT.parent/path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("kernel signature")
    return raw.decode("ascii")


def compose(physical):
    arithmetic=read("arithmetic_hia/decimal.hepta",ARITH)
    division=read("story_hia/controller.hepta",DIVIDE)
    def before(x,end):return x[:x.index(end)]
    def after(x,start):return x[x.index(start):]
    def change(text,mapping):
        for a,b in mapping:
            if a not in text:raise ValueError(a)
            text=text.replace(a,b)
        return text
    base=before(arithmetic,'# Public wire kind')
    front=before(after(arithmetic,'fn decimal('),'block decide(')
    backend=after(arithmetic,'fn convert(')
    division=after(division,'fn greater(')
    hi,lo=(386063,119570) if physical else (434499,134571)
    center=(hi+9*lo)*135*2**31
    radius=129*2**41
    if not (0<center-radius<center+radius<2*center<2**63):
        raise ValueError("score bound")
    base=change(base,[
        ("hepta_decimal","hepta_decimal_field"),
        ("at byte 76","at byte 396"),
        ("const 76","const 396"),("const 44","const 204"),
        ("const 64","const 192"),("const 65","const 193"),
        ("const 434499","const "+str(hi)),("const 134571","const "+str(lo)),
        ("const 476803719896236032","const "+str(center-radius)),
        ("const 477371067896168448","const "+str(center+radius)),
        ("done:u32 = call finish(dest,minus)",
         "absflag:usize = const 0\n  done:u32 = call finish(dest,absflag)")])
    division=change(division,[
        ("const 68","const 196"),("const 69","const 197"),
        ("const 67","const 195"),("const 66","const 194"),
        ("const 32","const 192"),("const 31","const 191")])
    front=change(front,[
        ("fn decimal(","fn fieldcalc("),("const 92240","const "+str(FRAME)),
        ("const 66","const "+str(OUT)),("const 44","const 204"),
        ("const 4120867623820937544","const "+str(int.from_bytes(HEADER,'little'))),
        ("six:usize = const 6","five:usize = const 5"),("compare.lt(kind,six)","compare.lt(kind,five)"),
        ("max:usize = const 32","max:usize = const 190"),
        ("size:usize = const 32","size:usize = const 192")])
    if physical:
        backend=change(backend,[("const 138","const 126"),("const 106","const 94"),
                                ("const 130","const 118")])
    route=(ROOT/'dispatch.hepta').read_text()
    asm="\n".join((base,division,front,route,backend))
    # Stateful counters at the native call site, retained even if division leaves a remainder.
    old="fn readcell(src:readbuf,op:usize,x:usize,y:usize,c:usize) -> (usize) "
    trace="""  countbase:usize = const 388
  stride0:usize = const 8
  opoffset:usize = int.mul.checked(op,stride0)
  countaddr:usize = int.add.checked(countbase,opoffset)
  prev:u64 = buffer.load.u64.le(log,countaddr)
  increment:u64 = const 1
  total:u64 = int.add.checked(prev,increment)
  _ = buffer.store.u64.le(log,countaddr,total)
"""
    asm=change(asm,[(old+"effects(read,trap)",old.replace("src:readbuf,","src:readbuf,log:mutbuf,")+"effects(read,write,trap)"),
                    ("  jump bit(src,first",trace+"  jump bit(src,first")])
    for a,b in (("s","d"),("ms","md"),("js","jd"),("cs","cd")):
        asm=change(asm,[("call readcell("+a+",","call readcell("+a+","+b+",")])
    return asm
