"""Direct integer masses. Reconstruct the complete v9 source without a fitted model."""
BASE=1<<48
# Explicit event matrix bank, indexed by (slot, 0 for -, 1 for +).
# slot 9 only flips at steps 25 and 73 while active, then uses slot 3.
BANK=(
 ((224,0,0,416),(416,0,0,224)),
 ((217,7,13,403),(403,13,7,217)),
 ((196,28,52,364),(364,52,28,196)),
 ((128,0,0,512),(512,0,0,128)),
 ((124,4,16,496),(496,16,4,124)),
 ((112,16,64,448),(448,64,16,112)),
 ((32,0,0,608),(608,0,0,32)),
 ((31,1,19,589),(589,19,1,31)),
 ((28,4,76,532),(532,76,4,28)),
 ((0,128,512,0),(0,512,128,0)),
 ((96,32,128,384),(384,128,32,96)),
 ((248,8,12,372),(372,12,8,248)),
)
def function(name,inputs,outputs,body):
    args=','.join(a+':u64'for a in inputs.split())
    typ=','.join('u64'for _ in outputs.split())
    ret=','.join(outputs.split())
    return (f'fn {name}({args}) -> ({typ}) effects(trap) entry(start)\n'
            f'block start({args})\n'+''.join('  '+s+'\n'for s in body)+f'  ret({ret})\nend\n')

def const(name,n):
    return f'{name}:u64 = const() {{"value":{n}}}'

def op(name,ins,*args):
    return f'{name}:u64 = {ins}('+','.join(args)+')'

def split(n):
    return [op(n+'lo','bit.and',n,'mask'),op(n+'hi','int.shr.checked',n,'width')]

def linear(n,x,u,y,v,c):
    return [op(n+'a','int.mul.checked',x,u),op(n+'b','int.mul.checked',y,v),
            op(n+'s','int.add.checked',n+'a',n+'b'),op(n,'int.add.checked',n+'s',c)]+split(n)

def source():
    out='hia-asm.v1 hepta.hia.program.v9 clock_mass\n'
    config=[const('width',48),const('mask',BASE-1)]
    for i,rows in enumerate(BANK):
        for s,row in enumerate(rows):
            body=config+[const(a,b)for a,b in zip(('u','v','w','z'),row)]
            body+=linear('p','x','u','y','v','cp')+linear('m','x','w','y','z','cm')
            out+=function(f'mix{i}s{s}','x y cp cm','plo mlo phi mhi',body)
    terms=[f'i{i}'for i in range(12)]
    body=list(config)
    src='carry'
    for i,n in enumerate(terms):
        dst=f's{i}'
        body.append(op(dst,'int.add.checked',src,n))
        src=dst
    body+=split(src)
    out+=function('gather',' '.join(terms+['carry']),src+'lo '+src+'hi',body)
    body=config+linear('a','oppo','d','lowo','h','ca')+linear('b','same','dl','lows','h','cb')
    body += [const('two',2),const('zero',0),'ge:bool = compare.ge(alo,blo)',
             'eq:bool = compare.eq(alo,blo)',op('cur','select','ge','two','zero'),
             op('sign','select','eq','prior','cur')]
    out+=function('utility','oppo same lowo lows d dl h ca cb prior','alo blo ahi bhi sign',body)
    return out

if __name__=='__main__':print(source(),end='')
