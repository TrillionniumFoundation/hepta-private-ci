"""Emit a native HIA distribution from certificate weights, sorted by four-bit rule name."""
from fractions import Fraction as F
import json
from math import lcm
from pathlib import Path

HEAD="""hia-asm.v1 hepta.hia.program.v8 paidprobe
exports(paidprobe)
fn paidprobe(tier:u64,draw:u64,a:u64,b:u64) -> (u64) effects(trap) entry(entry)
block entry(tier:u64,draw:u64,a:u64,b:u64)
  one:u64 = const() {"value":1}
  maxlevel:u64 = const() {"value":6}
  aval:bool = compare.le(a,one)
  bval:bool = compare.le(b,one)
  small:bool = compare.le(tier,maxlevel)
  bits:bool = bool.and(aval,bval)
  valid:bool = bool.and(bits,small)
  branch valid tier0(tier,draw,a,b) reject()"""
TAIL="""block done(op:u64)
  ret(op)
block reject()
  error:u64 = const() {"value":18446744073709551615}
  ret(error)
end"""


def const(name,value):
    return f'  {name}:u64 = const() {{"value":{value}}}'


def unit(k,profile):
    masses=[(r,F(w)) for r,w in sorted(profile["primal"].items())]
    den=lcm(*(w.denominator for r,w in masses))
    if not (0<den<1<<64 and sum(w for r,w in masses)==1 and min(w for r,w in masses)>0):
        raise ValueError("invalid distribution")
    args=f"t{k},d{k},a{k},b{k}"
    other="reject()" if k==6 else f"tier{k+1}({args})"
    rows=[f"block tier{k}(t{k}:u64,d{k}:u64,a{k}:u64,b{k}:u64)",
          const(f"lim{k}",k),f"  here{k}:bool = compare.le(t{k},lim{k})",
          f"  branch here{k} sample{k}(d{k},a{k},b{k}) {other}",
          f"block sample{k}(ticket{k}:u64,u{k}:u64,v{k}:u64)"]
    for digit in range(4):
        rows.append(const(f"z{k}{digit}",digit))
    total=0
    for i,(rule,mass) in enumerate(masses):
        total+=int(den*mass)
        rows.extend([const(f"n{k}{i}",total-1),f"  w{k}{i}:bool = compare.le(ticket{k},n{k}{i})"])
    names=[]
    for j in range(4):
        value=f"z{k}{masses[-1][0][j]}"
        for i in reversed(range(len(masses)-1)):
            v=f"z{k}{masses[i][0][j]}"
            if v!=value:
                name=f"m{k}{j}{i}"
                rows.append(f"  {name}:u64 = select(w{k}{i},{v},{value})")
                value=name
        names.append(value)
    rows.extend([f"  left{k}:bool = compare.le(u{k},z{k}0)",
                 f"  low{k}:bool = compare.le(v{k},z{k}0)",
                 f"  row{k}a:u64 = select(low{k},{names[0]},{names[1]})",
                 f"  row{k}b:u64 = select(low{k},{names[2]},{names[3]})",
                 f"  code{k}:u64 = select(left{k},row{k}a,row{k}b)",
                 f"  branch w{k}{len(masses)-1} done(code{k}) reject()"])
    return "\n".join(rows)


def generate():
    proof=json.loads(Path(__file__).with_name("reg77_game.json").read_bytes())
    cuts=["1/4096","1/1024","1/256","1/64","1/16"]
    schedules=[proof["free_saddle"],*(proof["paid"][k] for k in cuts),proof["no_read"]]
    return "\n".join([HEAD,*(unit(i,g) for i,g in enumerate(schedules)),TAIL])+"\n"


if __name__=="__main__":
    print(generate(),end="")
