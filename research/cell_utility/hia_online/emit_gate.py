"""Compile a binary equation basis to a side-effect-free HIA branch function."""
import numpy as np

from .check import HERE,require
from .specialize import fixed


def function(name,mat):
    require(mat.shape[0]==65 and np.isin(mat,[-1,0,1]).all(),"ternary coefficients")
    lines = [f'fn {name}(x:u64) -> (u64) effects(trap) entry(entry)','block entry(x:u64)',
             '  zero:u64 = const() {"value":0}','  one:u64 = const() {"value":1}']
    unit = (abs(mat).sum(axis=0)==1)
    mask = sum(1<<int(np.flatnonzero(row)[0]) for row in mat[:,unit].T)
    require(0<mask<2**63 and len(np.unique(mat[:,unit].T,axis=0))==unit.sum(),
            "zero mask unsupported")
    lines += [f'  off:u64 = const() {{"value":{mask}}}','  fail0:u64 = bit.and(x,off)']
    more = mat[:,~unit]
    for k in np.flatnonzero(more[:64].any(axis=1)):
        lines += [f'  n{k}:u64 = const() {{"value":{k}}}',
                  f'  r{k}:u64 = int.shr.checked(x,n{k})',
                  f'  b{k}:u64 = bit.and(r{k},one)']
    for i,row in enumerate(more.T,1):
        prev = "zero"
        for j,k in enumerate(np.flatnonzero(row)):
            op = 'add' if row[k]==1 else 'sub'
            value = 'one' if k==64 else 'b'+str(k)
            slot = f'd{i}_{j}'
            lines.append(f'  {slot}:u64 = int.{op}.wrap({prev},{value})')
            prev = slot
        lines.append(f'  fail{i}:u64 = bit.or(fail{i-1},{prev})')
    lines += [f'  ret(fail{more.shape[1]})','end','']
    return '\n'.join(lines)


def generate(cold,warm):
    body = '''fn select_route(x:u64) -> (u64) effects(trap) entry(entry)
block entry(x:u64)
  user:u64 = const() {"value":8388608}
  flag:u64 = bit.and(x,user)
  z:u64 = const() {"value":0}
  cold:bool = compare.eq(flag,z)
  branch cold absent(x) visible(x)
block absent(a:u64)
  ac:u64 = call(a) {"function":"cold_errors"}
  az:u64 = const() {"value":0}
  allowed:bool = compare.eq(ac,az)
  branch allowed use_cold() retain()
block visible(v:u64)
  last:u64 = const() {"value":36028797018963968}
  lv:u64 = bit.and(v,last)
  width:u64 = const() {"value":63}
  history:u64 = int.shr.checked(v,width)
  bad:u64 = bit.or(lv,history)
  none:u64 = const() {"value":0}
  safe:bool = compare.eq(bad,none)
  branch safe retain() warm(v)
block warm(w:u64)
  wc:u64 = call(w) {"function":"warm_errors"}
  wz:u64 = const() {"value":0}
  pass:bool = compare.eq(wc,wz)
  branch pass use_warm() retain()
block retain()
  original:u64 = const() {"value":0}
  ret(original)
block use_cold()
  missing:u64 = const() {"value":1}
  ret(missing)
block use_warm()
  seen:u64 = const() {"value":2}
  ret(seen)
end
'''
    return '\n'.join([(HERE/"switch_entry.hepta").read_text(),body,function("cold_errors",cold),
                       function("warm_errors",warm),fixed("hr_read","readbuf"),
                       fixed("write32","mutbuf")]).encode()
