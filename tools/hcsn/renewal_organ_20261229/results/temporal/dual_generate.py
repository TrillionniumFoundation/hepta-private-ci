"""Single streaming HIA v9 pass over the parent, edited and admission heads."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import temporal_generate as h
from temporal_generate import (add,sub,mul,band,shl,shr,gt,lt,eq,both,sel,pos,get,put,count,checkword,
    atbit,inv,fn,end,block,branch,goto)
LIMITS=('dual',)
def generate():
    h.start()
    h.lines[0]='hia-asm.v1 hepta.hia.program.v9 hepta_dual_pulse'
    n,m=fn('dual')
    ok=both(both(gt(m,0),eq(band(m,7),0)),eq(n,add(m,40*8)))
    branch(ok,goto('check','src','dst',shr(m,3)))
    block('check(a:readbuf,b:mutbuf,n:u64)')
    ok=checkword(get('a',0))
    for j in range(1,39):ok=both(ok,checkword(get('a',j)))
    x=get('a',39)
    branch(both(ok,lt(x,64)),goto('step','a','b','n',0,x))
    block('step(s:readbuf,d:mutbuf,total:u64,i:u64,previous:u64)')
    y=get('s',add(40,'i'))
    branch(lt(y,64),goto('write','s','d','total','i','previous',y))
    block('write(p:readbuf,q:mutbuf,nq:u64,idx:u64,a0:u64,a1:u64)')
    x=add('a0',mul('a1',64))
    def dot(j):
        z=get('p',13*j)
        for k in range(12):z=add(z,sel(atbit(x,k),get('p',13*j+1+k),32768))
        return z
    old,edited,gate=(dot(i)for i in range(3))
    chosen=sel(gt(gate,13*32768),edited,old)
    value=add(x,add(shl(chosen,12),shl(gate,32)))
    put('q','idx',value)
    nxt=add('idx',1)
    branch(lt(nxt,'nq'),goto('step','p','q','nq',nxt,'a1'),'done()')
    end()
    return '\n'.join(h.lines)+'\n'
if __name__=='__main__':
    p=Path(__file__).resolve().with_name('temporal_dual.hepta')
    with p.open('xb')as f:f.write(generate().encode('ascii'))
