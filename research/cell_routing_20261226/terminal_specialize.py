"""Produce HIA source variants only. Their lowering uses exactly the original native compiler."""
from hashlib import sha256
import re

from prefix import HERE,require

WORD = re.compile(r'^  (\w+):usize = call\((\w+),(\w+)\) \{"function":"word"\}$',re.M)


def load16(m):
    v,buf,ix = m.groups()
    z = "inline_"+v
    return f'''  {z}_one:usize = const() {{"value":1}}
  {z}_radix:usize = const() {{"value":256}}
  {z}_next:usize = int.add.wrap({ix},{z}_one)
  {z}_lo:u8 = buffer.load({buf},{ix})
  {z}_hi:u8 = buffer.load({buf},{z}_next)
  {z}_l:usize = int.cast({z}_lo) {{"mode":"wrap"}}
  {z}_h:usize = int.cast({z}_hi) {{"mode":"wrap"}}
  {z}_part:usize = int.mul.wrap({z}_h,{z}_radix)
  {v}:usize = int.add.wrap({z}_part,{z}_l)'''


def threshold(v):
    return f'''  {v}_less:bool = compare.lt({v},cut_low)
  {v}_more:bool = compare.gt({v},cut_high)
  {v}_bottom:usize = select({v}_less,cut_low,{v})
  {v}_top:usize = select({v}_more,cut_high,{v}_bottom)
  {v}_delta:usize = int.sub.wrap({v}_top,cut_low)
  {v}_over:bool = compare.gt({v}_delta,unit)
  {v}_inc:usize = select({v}_over,unit,{v}_delta)
  {v}_add:usize = int.mul.wrap({v}_inc,five)
  {v}_extra:usize = int.mul.wrap({v}_delta,five)
  {v}_factor:usize = int.add.wrap(unit,{v}_add)
  {v}_num:usize = int.mul.wrap(unit,{v}_factor)
  {v}_den:usize = int.add.wrap(cut_low,{v}_extra)
  {v}_threshold:usize = int.div.checked({v}_num,{v}_den)'''


def verdict():
    return '''  unit:usize = const() {"value":8192}
  cut_low:usize = const() {"value":16384}
  center:usize = const() {"value":24576}
  cut_high:usize = const() {"value":32768}
  middle:usize = const() {"value":7021}
  five:usize = const() {"value":5}
  four:usize = const() {"value":4}
  six:usize = const() {"value":6}
  off:usize = const() {"value":0}
  bit0:usize = const() {"value":1}
  bit1:usize = const() {"value":2}
  bitboth:usize = const() {"value":3}
'''+threshold("y0")+"\n"+threshold("y1")+'''
  ordered:bool = compare.le(y0_threshold,y1_threshold)
  low_cut:usize = select(ordered,y0_threshold,y1_threshold)
  near_cut:usize = select(ordered,y1_threshold,y0_threshold)
  on_left:bool = compare.le(y0,center)
  on_right:bool = compare.ge(y1,center)
  touches:bool = bool.and(on_left,on_right)
  high_cut:usize = select(touches,middle,near_cut)
  left_only:bool = compare.eq(bits,bit0)
  both:bool = compare.eq(bits,bitboth)
  left:bool = bool.or(left_only,both)
  right:bool = compare.ge(bits,bit1)
  left_lo:usize = int.sub.wrap(unit,x1)
  left_hi:usize = int.sub.wrap(unit,x0)
  present0:bool = compare.gt(left_lo,high_cut)
  present1:bool = compare.gt(x0,high_cut)
  possible0:bool = compare.gt(left_hi,low_cut)
  possible1:bool = compare.gt(x1,low_cut)
  force0:bool = bool.and(left,present0)
  force1:bool = bool.and(right,present1)
  can0:bool = bool.and(left,possible0)
  can1:bool = bool.and(right,possible1)
  maybe:bool = bool.or(can0,can1)
  fallback:usize = select(maybe,six,off)
  alt:usize = select(force1,five,fallback)
  value:usize = select(force0,four,alt)'''


def variants():
    data = (HERE/"terminal.hepta").read_text()
    source = data.split("\nfn word(")[0]
    decisions = "\nfn decide("+data.split("\nfn decide(")[1]
    expanded,n = WORD.subn(load16,source)
    require(n==9 and "function\":\"word" not in expanded,"word expansion")
    target = '  value:usize = call(x0,x1,y0,y1,bits) {"function":"decide"}'
    require(expanded.count(target)==1,"decision")
    models = dict(original=data,loads=expanded+decisions,threshold=expanded.replace(target,verdict()))
    return {k:v.replace("cell_terminal_rectangle_v1","cell_terminal_rectangle_"+k+"_v1").encode()
            if k!="original" else v.encode() for k,v in models.items()}


if __name__=="__main__":
    print({k:sha256(v).hexdigest() for k,v in variants().items()})
