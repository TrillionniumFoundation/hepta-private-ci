"""Pure HIA training loop for a small recurrent two-cell memory task.

The only external call takes an update count, one projection index and the
initial weights. Each invocation retrains from those initial weights.
"""
from functools import reduce
import json
from .generate import ROOT, SSA, Q, BASE, OFFSET, quant


def training_program(scale=8):
    if scale not in (1,8):
        raise ValueError("unknown loss scale")
    core = (ROOT/'hx2.hia').read_text().splitlines()
    core[1] = 'exports(hx2_train)'
    core[0] = 'hia-asm.v1 hepta.hia.program.v8 hx2_memory'
    weights = ['w'+str(i) for i in range(13)]
    velocity = ['v'+str(i) for i in range(13)]
    initial = ['init'+w for w in weights]
    args = ['steps','projection']+initial
    run = ['count','total','index']+weights+velocity
    carried = ['carry'+w for w in run]
    def signature(xs):
        return '('+','.join(x+':i64' for x in xs)+')'
    core.extend(['fn hx2_train'+signature(args)+' -> (i64) effects(trap) entry(entry)',
                 'block entry'+signature(args), '  zero:i64 = const() {"value":0}',
                 '  jump run('+','.join(['zero','steps','projection']+initial+['zero']*13)+')',
                 'block run'+signature(run)])
    p = SSA('loop', run)
    add, sub, mul = p.plus,p.sub,p.mul
    def call(name,*params):
        return p.op('call', *params, function='hx2_'+name)
    def seq_sum(xs):
        return reduce(add, xs)
    def bits(x,n):
        return p.op('bit.and',p.op('int.shr.checked',x,n),1)
    def lt(x,y):
        return p.op('compare.lt',x,y,typ='bool')
    def eq(x,y):
        return p.op('compare.eq',x,y,typ='bool')
    def pick(cond,x,y):
        return p.op('select',cond,x,y)
    def dot(a,b):
        return p.shift(seq_sum(p.times(i,j) for i,j in zip(a,b)))
    bad = []
    def pair(v):
        bad.append(eq(v,-(1<<62)))
        return p.op('int.shr.checked',v,31),sub(p.op('bit.and',v,BASE-1),OFFSET)

    train = lt('count',p.clip('total',0,256))
    example = pick(train,p.op('int.rem.checked',p.times(5,'count'),8),'index')
    b = [bits(example,i) for i in range(4)]
    b[3] = p.op('bit.xor',p.op('bit.xor',b[1],b[2]),b[3])
    seq = [sub(p.times(2*Q,bb),Q) for bb in b]
    wi,bi,w,wo,bo = weights[:2],weights[2:4],weights[4:8],weights[8:12],weights[12]
    x,a = [quant(.32)]*2,[0,0]
    wire = [[0,0]]
    history = []
    for u in seq:
        next_msg, cache = [], []
        for j in range(2):
            c,dc = pair(call('call',x[j]))
            r,dr = pair(call('panic',x[j]))
            pre = add(add(mul(wi[j],u),bi[j]),dot(wire[-1],w[j::2]))
            v = call('tanh',pre)
            x[j],a[j] = pair(call('state',x[j],a[j],c,r,v))
            next_msg.append(call('wire',wire[-1][j],x[j]))
            cache.append((v,dc,dr))
        wire.append(next_msg)
        history.append(cache)
    f = [p.div(seq_sum(row[j] for row in wire[1:]),4) for j in range(2)]+wire[-1]
    z = add(dot(f,wo),bo)
    top = pick(lt(z,0),0,z)
    pos = call('exp',sub(z,top))
    neg = call('exp',sub(0,top))
    dy = pick(train,call('ce',pos,add(pos,neg),p.times(b[0],Q),scale),0)
    mean = [p.div(mul(v,dy),4) for v in wo[:2]]
    dm = [mul(v,dy) for v in wo[2:]]
    dx,da = [0,0],[0,0]
    du = [None]*4
    for i in reversed(range(4)):
        du[i] = []
        for j in range(2):
            v,dc,dr = history[i][j]
            dm[j] = add(dm[j],mean[j])
            dx[j] = call('dx',dx[j],dm[j])
            du[i].append(call('du',dx[j],v))
            dx[j],da[j] = pair(call('adj',dx[j],da[j],dc,dr))
        dm = [call('dm',dm[j],dot(du[i],w[2*j:2*j+2])) for j in range(2)]
    dus = list(zip(*du))
    gd = [dot(row,seq) for row in dus] + [seq_sum(row) for row in dus]
    gd += [dot(row,v) for v in zip(*wire[:-1]) for row in dus]
    gd += [mul(t,dy) for t in f]+[dy]
    next_values = [pair(call('step',u,v,grad,quant(.03*scale),quant(.7)))
                   for u,v,grad in zip(weights,velocity,gd,strict=True)]
    out = z
    for j,val in enumerate(weights+velocity):
        out = pick(eq('index',16+j),val,out)
    invalid = reduce(lambda u,v:p.op('bool.or',u,v,typ='bool'),bad)
    # Encode first invalid subfield and zero-based iteration for diagnostics.
    code = 0
    for i in reversed(range(len(bad))):
        code = pick(bad[i], i+1, code)
    failure = add(-(1<<60),add(p.times('count',100),code))
    next_args = [add('count',1),'total','index']+[r[0] for r in next_values]+[r[1] for r in next_values]
    # Carry only checked state to the next iteration. The final observation
    # projects the current, pre-update state. It cannot change prior updates.
    for name,typ,op,params,attrs in p.ops:
        extra = ' '+json.dumps(attrs,separators=(',',':')) if attrs else ''
        core.append(f"  {name}:{typ} = {op}({','.join(params)}){extra}")
    core.extend(['  branch '+invalid+' failed('+failure+') checked('+','.join([train,out]+next_args)+')',
                 'block failed(reason:i64)', '  ret(reason)',
                 'block checked(more:bool,value:i64,'+signature(carried)[1:],
                 '  branch more run('+','.join(carried)+') finish(value)',
                 'block finish(score:i64)', '  ret(score)', 'end'])
    return '\n'.join(core)+'\n'


if __name__ == '__main__':
    print(training_program(),end='')
