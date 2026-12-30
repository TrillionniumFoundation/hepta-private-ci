"""Deterministic direct weight emission; no device operation or optimizer."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from chain_table import compile_table,check

def emit(model):
    check(model['action']==[0]*41+[1]*2)
    text="""hia-asm.v1 hepta.hia.program.v9 hepta_bayes_dfa
fn bayes_dfa(src:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(start)
block start(src:readbuf,dst:mutbuf)
  nx:usize = buffer.len(src)
  ny:usize = buffer.len(dst)
  z:usize = const() {"value":0}
  span:usize = const() {"value":16}
  maxlen:usize = const() {"value":262144}
  rem:usize = int.rem.checked(nx,span)
  same:bool = compare.eq(nx,ny)
  aligned:bool = compare.eq(rem,z)
  cap:bool = compare.le(nx,maxlen)
  nonempty:bool = compare.gt(nx,z)
  a:bool = bool.and(same,aligned)
  b:bool = bool.and(cap,nonempty)
  ok:bool = bool.and(a,b)
  invalid:u64 = const() {"value":43}
  branch ok loop(src,dst,z,invalid) bad()
block loop(buf:readbuf,out:mutbuf,u:usize,carry:u64)
  stride:usize = const() {"value":8}
  v:usize = int.add.checked(u,stride)
  x:u64 = buffer.load.u64.le(buf,u)
  k:u64 = buffer.load.u64.le(buf,v)
  q:u64 = const() {"value":16777216}
  end:u64 = const() {"value":42}
  two:u64 = const() {"value":2}
  reset:bool = compare.eq(k,two)
  three:u64 = const() {"value":3}
  feedback:bool = compare.eq(k,three)
  arg:u64 = select(feedback,carry,x)
  event:u64 = select(feedback,x,k)
  top:u64 = select(reset,q,end)
  vk:bool = compare.le(k,three)
  vx:bool = compare.le(arg,top)
  ve:bool = compare.lt(event,two)
  kind:bool = bool.or(ve,reset)
  both:bool = bool.and(vk,vx)
  valid:bool = bool.and(both,kind)
  branch valid choose(buf,out,u,v,arg,event,reset) bad()
block choose(b0:readbuf,d0:mutbuf,u0:usize,v0:usize,x0:u64,k0:u64,init:bool)
  branch init prior(b0,d0,u0,v0,x0) step(b0,d0,u0,v0,x0,k0)
block prior(bp:readbuf,dp:mutbuf,up:usize,vp:usize,r:u64)
  zero:u64 = const() {"value":0}
  one:u64 = const() {"value":1}
  rank0:u64 = const() {"value":0}
"""
    for i,t in enumerate(model['prior_cuts'],1):
        text+='  cut%d:u64 = const() {"value":%d}\n'%(i,t)
        text+=f"""  cross{i}:bool = compare.ge(r,cut{i})
  add{i}:u64 = select(cross{i},one,zero)
  rank{i}:u64 = int.add.checked(rank{i-1},add{i})
"""
    text+="""  jump write(bp,dp,up,vp,rank42)
block step(bs:readbuf,ds:mutbuf,us:usize,vs:usize,s:u64,obs:u64)
  obs1:u64 = const() {"value":1}
  first:bool = compare.lt(obs,obs1)
  low:u64 = const() {"value":7}
  width:u64 = const() {"value":6}
  mask:u64 = const() {"value":63}
  slot:u64 = bit.and(s,low)
  shift:u64 = int.mul.checked(slot,width)
"""
    for i in range(6):
        rows=model['transition'][8*i:8*(i+1)]
        for o in range(2):
            pack=sum(row[o]<<(6*j) for j,row in enumerate(rows))
            check(0<=pack<1<<48)
            text+='  page%d%d:u64 = const() {"value":%d}\n'%(i,o,pack)
        if i==0:
            text+="  val0:u64 = select(first,page00,page01)\n"
        else:
            text+='  ix%d:u64 = const() {"value":%d}\n'%(i,8*i)
            text+=f"""  use{i}:bool = compare.ge(s,ix{i})
  tmp{i}:u64 = select(first,page{i}0,page{i}1)
  val{i}:u64 = select(use{i},tmp{i},val{i-1})
"""
    text+="""  word:u64 = int.shr.checked(val5,shift)
  target:u64 = bit.and(word,mask)
  jump write(bs,ds,us,vs,target)
block write(bw:readbuf,dw:mutbuf,uw:usize,vw:usize,state:u64)
  start1:u64 = const() {"value":41}
  w0:u64 = const() {"value":0}
  w1:u64 = const() {"value":1}
  act:bool = compare.ge(state,start1)
  choice:u64 = select(act,w1,w0)
  _ = buffer.store.u64.le(dw,uw,state)
  _ = buffer.store.u64.le(dw,vw,choice)
  size:usize = const() {"value":8}
  advance:usize = int.add.checked(vw,size)
  length:usize = buffer.len(bw)
  more:bool = compare.lt(advance,length)
  branch more loop(bw,dw,advance,state) done()
block bad()
  fail:u32 = const() {"value":1}
  ret(fail)
block done()
  accept:u32 = const() {"value":0}
  ret(accept)
end
"""
    return text

if __name__=='__main__':print(emit(compile_table()),end='')
