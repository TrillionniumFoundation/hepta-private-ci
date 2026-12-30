"""Compile a Q24-compatible H3 state with one extra persistent bit."""
from fractions import Fraction as F
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from chain_emit import emit
from chain_table import Q,check,get,compile_table
SLACK=394
FLAG=1<<25
def certified_margin(w):
    # Same-event log-odds contraction, exact rational verification.
    a,b,c,d=w
    t=F(84,100)
    if a*d*67**2<=b*c*133**2:t=F(33,100)
    check(a*d>b*c and a*d*(1-t)**2<=b*c*(1+t)**2)
    e=F(1,2*Q)
    err=[abs(v-F(round(v*Q),Q))for v in w]
    delta=[e+max(err[i::2]) for i in range(2)]
    lower=[min(w[i::2])-delta[i]for i in range(2)]
    upper=max(a+b,c+d)+sum(delta)
    lo=[x/upper-e for x in lower]
    check(min(lower+lo)>0)
    local=sum(x/y for x,y in zip(delta,lower))+sum(e/z for z in lo)
    return local/(4*(1-t))

def prove(m):
    _,w=get()
    bound=max(map(certified_margin,w))
    ticks=bound*Q
    check(ticks<SLACK and int(ticks)==SLACK-1)
    c=m['prior_cuts']
    gap=min(y-x for x,y in zip(c,c[1:]))
    check(min(c[0],Q-c[-1],gap)>2*SLACK)
    return dict(error_ceiling_q48=-(-bound*2**48//1),slack=SLACK,min_cut_gap=gap,
                q24_matrices=[[round(v*Q) for v in row]for row in w])

def paired(m):
    extras=json.loads((HERE/"pair_reach.json").read_bytes())["extras"]
    cert=prove(m)
    s=emit(m).replace('bayes_dfa','bayes_paired')
    s=s.replace('invalid:u64 = const() {"value":43}','invalid:u64 = const() {"value":50331649}')
    s=s.replace('end:u64 = const() {"value":42}','end:u64 = const() {"value":50331648}')
    s=s.replace(' step(b0,d0,u0,v0,x0,k0)',' decode(b0,d0,u0,v0,x0,k0)')
    start=s[:s.index('  jump write(bp,dp')]
    start+="""  jump write(bp,dp,up,vp,rank42,r)
block decode(bd:readbuf,dd:mutbuf,ud:usize,vd:usize,pack:u64,od:u64)
  maskd:u64 = const() {"value":33554431}
  flag:u64 = const() {"value":25}
  post:u64 = bit.and(pack,maskd)
  p:u64 = int.shr.checked(pack,flag)
  maxp:u64 = const() {"value":16777216}
  legal:bool = compare.le(post,maxp)
  nil:u64 = const() {"value":0}
  unit:u64 = const() {"value":1}
  center0:u64 = const() {"value":0}
  alt0:u64 = const() {"value":43}
"""
    for i,t in enumerate(m["prior_cuts"],1):
        start+='  base%d:u64 = const() {"value":%d}\n'%(i,t)
        start+=f"""  pass{i}:bool = compare.ge(post,base{i})
  inc{i}:u64 = select(pass{i},unit,nil)
  center{i}:u64 = int.add.checked(center{i-1},inc{i})
"""
    check(len(extras)==54)
    for i,(x,y) in enumerate(extras,1):
        check(0<=x<=Q and 0<=y<=42 and sum(t<=x for t in m["prior_cuts"])%2!=y%2)
        start+='  qx%d:u64 = const() {"value":%d}\n'%(i,x)
        start+='  sy%d:u64 = const() {"value":%d}\n'%(i,y)
        start+=f"""  hit{i}:bool = compare.eq(post,qx{i})
  alt{i}:u64 = select(hit{i},sy{i},alt{i-1})
"""
    start+="""  parity:u64 = bit.and(center42,unit)
  ordinary:bool = compare.eq(p,parity)
  index:u64 = select(ordinary,center42,alt54)
  reachable:bool = compare.lt(index,alt0)
  permit:bool = bool.and(legal,reachable)
  branch permit step(bd,dd,ud,vd,index,od,post) bad()
"""
    step=s[s.index('block step('):s.index('  jump write(bs,ds')].replace('obs:u64)','obs:u64,old:u64)')
    step+="""  threshold:u64 = const() {"value":41}
  high:bool = compare.ge(s,threshold)
  z0:u64 = const() {"value":0}
  z2:u64 = const() {"value":2}
  shiftk:u64 = select(high,z2,z0)
  eventid:u64 = int.add.checked(shiftk,obs)
  e0:bool = compare.eq(eventid,z0)
  e1:bool = compare.eq(eventid,obs1)
  e2:bool = compare.eq(eventid,z2)
"""
    for j,name in enumerate('abcd'):
        for k,rw in enumerate(cert['q24_matrices']):
            step+='  w%s%d:u64 = const() {"value":%d}\n'%(name,k,rw[j])
        step+=f"""  w{name}23:u64 = select(e2,w{name}2,w{name}3)
  w{name}123:u64 = select(e1,w{name}1,w{name}23)
  w{name}:u64 = select(e0,w{name}0,w{name}123)
"""
    step+="""  full:u64 = const() {"value":16777216}
  half:u64 = const() {"value":8388608}
  y:u64 = int.sub.checked(full,old)
  ax:u64 = int.mul.checked(wa,y)
  bx:u64 = int.mul.checked(wb,y)
  cx:u64 = int.mul.checked(wc,old)
  dx:u64 = int.mul.checked(wd,old)
  f0:u64 = int.add.checked(ax,cx)
  f1:u64 = int.add.checked(bx,dx)
  g0:u64 = int.add.checked(f0,half)
  g1:u64 = int.add.checked(f1,half)
  j0:u64 = int.div.checked(g0,full)
  j1:u64 = int.div.checked(g1,full)
  denom:u64 = int.add.checked(j0,j1)
  den2:u64 = int.mul.checked(z2,denom)
  z1:u64 = int.mul.checked(j1,full)
  z3:u64 = int.mul.checked(z1,z2)
  num:u64 = int.add.checked(z3,denom)
  update:u64 = int.div.checked(num,den2)
  jump write(bs,ds,us,vs,target,update)
"""
    finish=s[s.index('block write('):].replace('state:u64)','state:u64,newpost:u64)')
    finish=finish.replace('  _ = buffer.store.u64.le(dw,uw,state)','''  power:u64 = const() {"value":33554432}
  newbit:u64 = bit.and(state,w1)
  offset:u64 = int.mul.checked(newbit,power)
  packed:u64 = int.add.checked(newpost,offset)
  _ = buffer.store.u64.le(dw,uw,packed)''').replace('advance,state)','advance,packed)')
    return start+step+finish

if __name__=='__main__':print(paired(compile_table()),end='')
