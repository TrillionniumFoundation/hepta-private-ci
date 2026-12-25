"""Generate a straight-line verified HIA Bellman step. Only the step lives in HIA."""
from pathlib import Path

WEIGHTS=[0,4,3,7,12,16,15,19]
ROW=1<<44
TAIL=3*ROW
args=','.join(f'{t}:i64' for t in ['cap']+[f'{p}{i}' for p in ('x','t') for i in range(8)])
lines=[f'hia-asm.v1 hepta.hia.program.v8 ndu_revise_v1','exports(revise)',
       f'fn revise({args}) -> (i64) effects(trap) entry(entry)',f'block entry({args})']


def add(name,op,t='i64'):
    lines.append(f'  {name}:{t} = {op}')


def const(name,n):
    add(name,'const() {"value":'+str(n)+'}')


def check(name,op):
    add(name,op,'bool')


for k,v in [('err',-1),('zero',0),('units',76),('rowmax',ROW),('tailmax',TAIL),
            ('inf',4*ROW+1),('base',8)]:
    const(k,v)
check('lo','compare.ge(cap,zero)')
check('hi','compare.le(cap,units)')
check('valid','bool.and(lo,hi)')
ok='valid'
mv='inf'
win='err'
for i,w in enumerate(WEIGHTS):
    const(f'id{i}',i)
    const(f'cost{i}',w)
    check(f'fits{i}',f'compare.ge(cap,cost{i})')
    for prefix,limit in [('x','rowmax'),('t','tailmax')]:
        n=f'{prefix}{i}'
        check(f'lo{n}',f'compare.ge({n},zero)')
        check(f'hi{n}',f'compare.le({n},{limit})')
        check(f'good{n}',f'bool.and(lo{n},hi{n})')
        if prefix=='t':
            check(f'absent{i}',f'compare.eq({n},err)')
            check(f'yes{i}',f'bool.and(fits{i},good{n})')
            check(f'over{i}',f'compare.lt(cap,cost{i})')
            check(f'no{i}',f'bool.and(over{i},absent{i})')
            check(f'allowed{i}',f'bool.or(yes{i},no{i})')
        guard=f'good{n}' if prefix=='x' else f'allowed{i}'
        check(f'ok{n}',f'bool.and({ok},{guard})')
        ok=f'ok{n}'
        add(f'safe{n}',f'select(good{n},{n},zero)')
    add(f'sum{i}',f'int.add.checked(safex{i},safet{i})')
    check(f'less{i}',f'compare.lt(sum{i},{mv})')
    check(f'better{i}',f'bool.and(fits{i},less{i})')
    add(f'best{i}',f'select(better{i},sum{i},{mv})')
    add(f'pick{i}',f'select(better{i},id{i},{win})')
    mv=f'best{i}'
    win=f'pick{i}'
add('packed',f'int.mul.checked({mv},base)')
add('raw',f'int.add.checked(packed,{win})')
add('answer',f'select({ok},raw,err)')
lines.extend(['  ret(answer)','end'])
source=('\n'.join(lines)+'\n').encode()

if __name__=='__main__':
    Path(__file__).with_name('revise.hia').write_bytes(source)
