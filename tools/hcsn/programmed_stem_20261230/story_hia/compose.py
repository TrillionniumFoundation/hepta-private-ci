"""Compose the frozen numeric HIA functions with an 11-row, 23-plane archive."""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parent
ARITH="a83b8df72ad42c940296f6b2ef78b712c5145d7949a205eb893a7a14ef81e5ca"
SHAPE=(23,11,128)
NBYTES=23*11*128*4
FRAME=NBYTES+80
WIDTH=604
DEN=129*2**42
HEADER=b"HIASTY09"


def compose(hi,lo):
    seed=(ROOT.parent/'arithmetic_hia'/'decimal.hepta').read_bytes()
    assert hashlib.sha256(seed).hexdigest()==ARITH
    src=seed.decode('ascii')
    def part(start, end):
        i=src.index(start)
        j=src.index(end,i+len(start))
        return src[i:j].strip()
    def change(text, pairs):
        for a,b in pairs:
            assert text.count(a)==1,a
            text=text.replace(a,b)
        return text
    center=(hi+10*lo)*135*2**31
    margin=(9*DEN+9)//10
    low,high=center-margin,center+margin
    assert 0<low<high<2*center<2**63
    prefix=change(part("hia-asm.v2","fn finish("),[
        ("hepta_decimal","hepta_story"),("const 5120","const 5632"),
        ("endrow:usize = const 10","endrow:usize = const 11"),
        ("first:usize = int.mul.checked(op,five)",
         "skip:usize = int.mul.checked(op,five)\n  first:usize = int.add.checked(skip,five)"),
        ("const 434499","const "+str(hi)),("const 134571","const "+str(lo)),
        ("const 476803719896236032","const "+str(low)),
        ("const 477371067896168448","const "+str(high))])
    schedule=change(part("fn finish(","# Public wire kind"),[
        ("kind:usize,n:usize)","kind:usize,n:usize,offx:usize,offy:usize)"),
        ("  offx:usize = const 12\n  offy:usize = const 44\n","")])
    controller=(ROOT/"controller.hepta").read_text().replace("MINIMUM",str(low)).replace("MAXIMUM",str(high))
    start=change(part("fn decimal(","block decide("),[
        ("fn decimal(","fn story("),("const 66","const "+str(WIDTH)),
        ("six:usize = const 6","eleven:usize = const 11\n  cap:usize = const 128"),
        ("max:usize = const 32","max:usize = const 31"),
        ("kop:bool = compare.lt(kind,six)",
         "rowok:bool = compare.lt(kind,eleven)\n  colok:bool = compare.lt(c,cap)\n  kop:bool = bool.and(rowok,colok)")])
    route=(ROOT/"route.hepta").read_text()
    projection=change(part("fn coordinate(","# Copy-on-write"),[
        ("planes:u8 = const 18","planes:u8 = const 23"),
        ("rows:u8 = const 10","rows:u8 = const 11")])
    # Q32 on raw serialized coefficients cancels the physical factor 2^-12.
    # The usable coefficients are signed and have magnitude < 1/2.
    quantize=src[src.index("fn convert("):].strip()
    for old,new in [(138,126),(106,94),(130,118),(92160,NBYTES)]:
        assert "const "+str(old) in quantize
        quantize=quantize.replace("const "+str(old),"const "+str(new))
    asm="\n\n".join([prefix,schedule,controller,start,route,projection,quantize])+"\n"
    asm=asm.replace("const 92240","const "+str(FRAME))
    asm=asm.replace("const 4120867623820937544","const "+str(int.from_bytes(HEADER,'little')))
    # Instrument actual calls and an address bitmap outside the answer area.
    startcell="fn readcell(src:readbuf,op:usize,x:usize,y:usize,c:usize) -> (usize) "
    trace="""  counterbase:usize = const 100
  cs:usize = const 8
  co:usize = int.mul.checked(op,cs)
  ca:usize = int.add.checked(counterbase,co)
  prevcount:u64 = buffer.load.u64.le(log,ca)
  plusone:u64 = const 1
  newcount:u64 = int.add.checked(prevcount,plusone)
  _ = buffer.store.u64.le(log,ca,newcount)
  mapbase:usize = const 124
  rstride:usize = const 128
  ostride:usize = const 1280
  rk:usize = int.mul.checked(rstride,x)
  ok:usize = int.mul.checked(ostride,op)
  addr0:usize = int.add.checked(ok,rk)
  addr:usize = int.add.checked(addr0,col)
  three:usize = const 3
  seven:usize = const 7
  byteoff:usize = int.shr.checked(addr,three)
  position:usize = int.add.checked(mapbase,byteoff)
  shift0:usize = bit.and(addr,seven)
  shiftbit:u8 = int.cast(shift0) {"mode":"checked"}
  b1:u8 = const 1
  flag:u8 = int.shl.checked(b1,shiftbit)
  before:u8 = buffer.load(log,position)
  marked:u8 = bit.or(before,flag)
  _ = buffer.store(log,position,marked)
"""
    asm=change(asm,[(startcell+"effects(read,trap)",
                      startcell.replace("src:readbuf,","src:readbuf,log:mutbuf,")+"effects(read,write,trap)"),
                     ("  jump bit(src,first",trace+"  jump bit(src,first")])
    for x,y in (("s","d"),("ms","md"),("js","jd"),("cs","cd")):
        asm=asm.replace("call readcell("+x+",","call readcell("+x+","+y+",")
    return asm,center
