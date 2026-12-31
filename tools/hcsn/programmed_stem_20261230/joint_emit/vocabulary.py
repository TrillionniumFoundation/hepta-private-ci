"""Authoring vocabulary. Neither these HIA strings nor labels are needed for free rollout."""
DIALECT=[["add","plus","加","增加"],["mul","times","乘","乘以"],["min","atmost","取小","上限"],["max","atleast","取大","下限"],["take","remove","减去","扣除"],["diff","distance","相差","差距"]]
BODY=["v:u64 = int.add.checked(x,y)","v:u64 = int.mul.checked(x,y)","t:bool = compare.lt(x,y)\n  v:u64 = select(t,x,y)","t:bool = compare.gt(x,y)\n  v:u64 = select(t,x,y)","t:bool = compare.gt(x,y)\n  z:u64 = select(t,x,y)\n  v:u64 = int.sub.checked(z,y)","t:bool = compare.lt(x,y)\n  m:u64 = select(t,x,y)\n  z:u64 = select(t,y,x)\n  v:u64 = int.sub.checked(z,m)"]
HEADER="""hia-asm.v2 hepta.hia.program.v9 units

fn apply(x:u64,y:u64) -> (u64) effects(trap) entry(init)
block init(*)
  """
FOOTER="""
  ret(v)
end
"""
SOURCES=[(HEADER+s+FOOTER).encode('ascii') for s in BODY]
