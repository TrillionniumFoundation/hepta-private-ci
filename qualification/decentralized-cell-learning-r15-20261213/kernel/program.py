"""One vote byte per peer. Return one action byte or 255 on invalid input."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'native'))
from build import compiler,sha,COMMIT

REJECT = 255


def source(fast):
    code = ['hia-asm.v1 hepta.hia.program.v6 gap_sum','exports(propose)',
            'fn propose(x:u32) -> (u32) effects(trap) entry(entry)','block entry(x:u32)']
    constants = {}

    def emit(op,*names):
        key = f'v{len(code)-4}'
        typ = 'bool' if op.startswith('compare.') else 'u32'
        fields = ','.join(names)
        code.append(f'  {key}:{typ} = {op}({fields})')
        return key

    def c(n):
        if n not in constants:
            constants[n] = emit('const')
            code[-1] += ' {"value":'+str(n)+'}'
        return constants[n]

    def add(a,b):
        return emit('int.add.wrap',a,b)

    def sub(a,b):
        return emit('int.sub.wrap',a,b)

    def mul(a,k):
        return emit('int.mul.wrap',a,c(k))

    def shift(a,k):
        return emit('int.shr.checked',a,c(k))

    slots = [emit('bit.and',v,c(255)) for v in ['x',shift('x',8),shift('x',16)]]
    labels,weights = [],[]
    for v in slots:
        a = shift(mul(v,57),9) if fast else emit('int.div.checked',v,c(9))
        q = sub(v,mul(a,9))
        labels.append(a)
        weights.append(add(mul(q,64),c(32)))
    ranks = [add(w,sub(c(31),a)) for a,w in zip(labels,weights,strict=True)]
    for i,j in [(0,1),(0,2),(1,2)]:
        same = emit('compare.eq',labels[i],labels[j])
        ranks[i] = emit('select',same,add(ranks[i],weights[j]),ranks[i])
        ranks[j] = emit('select',same,add(ranks[j],weights[i]),ranks[j])
    best = ranks[0]
    for rank in ranks[1:]:
        best = emit('select',emit('compare.gt',rank,best),rank,best)
    result = sub(c(31),emit('bit.and',best,c(31)))
    for v in slots:
        result = emit('select',emit('compare.le',v,c(242)),result,c(REJECT))
    result = emit('select',emit('compare.le','x',c(0xffffff)),result,c(REJECT))
    return ('\n'.join(code+[f'  ret({result})','end'])+'\n').encode()


def build(repo,tmp):
    compile_one = compiler(repo,tmp)
    funcs,metadata = {},{}
    for name in ('divide','multiply'):
        blob = source(name=='multiply')
        path = tmp/(name+'.so')
        funcs[name],digest = compile_one(path,blob)
        metadata[name] = dict(lines=blob.count(b'\n'),source_bytes=len(blob),input=sha(blob),
                              native_bytes=path.stat().st_size,native=digest)
    return funcs,dict(pin=COMMIT,programs=metadata)


def exchange(fn,frame):
    if len(frame)!=3:
        return bytes([REJECT])
    return bytes([fn(int.from_bytes(frame,'little'))])
