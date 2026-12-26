"""HIA straight-line bit-slicing of recovered conditional transitions."""
from hashlib import sha256
from pathlib import Path
import numpy as np

from planes_read import check, parse


def logic(nodes):
    lines = []
    memo = {}
    def gate(op,a,b):
        if op == "xor":
            if a == b:
                return "zero"
            if "zero" in (a,b):
                return b if a=="zero" else a
        if op == "and":
            if "zero" in (a,b):
                return "zero"
            if a == b or b=="full":
                return a
            if a=="full":
                return b
        key = (op,*sorted((a,b)))
        if key not in memo:
            memo[key] = f"g{len(memo)}"
            lines.append(f"  {memo[key]}:u64 = bit.{op}({a},{b})")
        return memo[key]

    def mux(x,left,right):
        if left==right:
            return left
        if left=="full" and right=="zero":
            return gate("xor",x,"full")
        return gate("xor",left,gate("and",x,gate("xor",left,right)))

    bits = [("zero","full","full")]
    for action,s1,s2,s3 in nodes[1:]:
        low,high = f"x{2*action}",f"x{2*action+1}"
        out = []
        for p in range(3):
            missing = "full" if action & (1<<p) else "zero"
            lower = mux(low,missing,bits[s1][p])
            upper = mux(low,bits[s2][p],bits[s3][p])
            out.append(mux(high,lower,upper))
        bits.append(out)
    return lines, bits[-1], len(memo)


def emit(nodes):
    lines = ["""hia-asm.v1 hepta.hia.program.v8 six_fields_64
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  size:usize = buffer.len(input)
  want:usize = buffer.len(output)
  sizein:usize = const() {"value":96}
  sizeout:usize = const() {"value":24}
  a:bool = compare.eq(size,sizein)
  b:bool = compare.eq(want,sizeout)
  enough:bool = bool.and(a,b)
  branch enough apply(input,output) bad()
block apply(src:readbuf,dst:mutbuf)
  zero:u64 = const() {"value":0}
  one:u64 = const() {"value":1}
  full:u64 = int.sub.wrap(zero,one)
  eight:usize = const() {"value":8}"""]
    for i in range(12):
        lines.extend((f'  at{i}:usize = const() {{"value":{8*i}}}',
                      f'  x{i}:u64 = call(src,at{i},eight) {{"function":"hr_read"}}'))
    operations, result, gates = logic(nodes)
    lines.extend(operations)
    for p,v in enumerate(result):
        lines.append(f'  save{p}:u32 = call(dst,at{p},{v}) {{"function":"store64"}}')
    lines.append("""  ok:u32 = const() {"value":0}
  ret(ok)
block bad()
  invalid:u32 = const() {"value":100}
  ret(invalid)
end
""")
    raw = (Path(__file__).resolve().parent.parent/"hia_online"/"diagonal.hepta").read_bytes()
    check(sha256(raw).hexdigest()=="91e9242f838e6fe0174c5f60e86322dc013d13c897bdefab0b14a8d23dd5b3e2",
          "HIA helper")
    helpers = "fn hr_read("+raw.decode().split("fn hr_read(",1)[1]
    helpers = helpers.replace("fn write32(","fn store64(").replace(
        'width:usize = const() {"value":4}', 'width:usize = const() {"value":8}')
    return ("\n".join(lines)+"\n"+helpers).encode(),gates


def program(config,weights):
    return emit(parse(config,weights))


def pack(rows):
    check(isinstance(rows,np.ndarray) and rows.dtype==np.uint8 and rows.ndim==2 and
          rows.shape[1]==6 and 0<len(rows)<=64 and np.all(rows<4),"observations")
    values = np.zeros((64,6),dtype=np.uint8)
    values[:len(rows)] = rows
    planes = np.empty((12,64),dtype=np.uint8)
    planes[0::2] = values.T & 1
    planes[1::2] = values.T >> 1
    return np.packbits(planes,axis=1,bitorder="little").tobytes()


def unpack(buffer,n):
    check(len(buffer)==24 and type(n) is int and 0<n<=64,"reply")
    planes = np.unpackbits(np.frombuffer(buffer,dtype=np.uint8),
                           bitorder="little").reshape(3,64)
    return planes[0,:n]+2*planes[1,:n]+4*planes[2,:n]


def dispatch(native,frame):
    status,result = native.call(frame,24)
    check(status==0,"HIA failed")
    return result
