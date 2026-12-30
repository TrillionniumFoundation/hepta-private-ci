"""Generate and exhaust all 4x4 binary matching inputs in HIA."""
from itertools import product
from pathlib import Path
import sys
import tempfile
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'native'),str(HERE.parent/'local'),
               str(HERE.parents[1]/'decentralized-cell-learning-r13-20261212'/'proposal')]
from build import compiler,sha
from policy import matching
from reference import interpret


def masks():
    options = []
    for cols in product(range(5),repeat=4):
        selected = [j for j in cols if j<4]
        if len(selected)==len(set(selected)):
            bits = sum(1<<(4*i+j) for i,j in enumerate(cols) if j<4)
            options.append((len(selected),tuple(-j for j in cols),bits))
    return [item[2] for item in sorted(options)]


def code():
    lines = ['hia-asm.v1 hepta.hia.program.v6 match4','exports(propose)',
             'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    def op(expr,t='u32'):
        name = f'v{len(lines)-4}'
        lines.append(f'  {name}:{t} = {expr}')
        return name
    def num(n):
        return op('const() {"value":'+str(n)+'}')
    zero = num(0)
    out = zero
    for mask in masks()[1:]:
        m = num(mask)
        test = op(f'bit.and(x,{m})')
        ok = op(f'compare.eq({test},{m})','bool')
        out = op(f'select({ok},{m},{out})')
    valid = op(f'compare.le(x,{num(65535)})','bool')
    result = op(f'select({valid},{out},{num(65536)})')
    return lines+[f'  ret({result})','end']


def certify(repo,tmp):
    source = code()
    program = ('\n'.join(source)+'\n').encode()
    fn,digest = compiler(repo,tmp)(tmp/'match4.so',program)
    valid = set(masks())
    assert len(valid)==209
    for start in range(0,65536,4096):
        inputs = np.arange(start,start+4096,dtype='u4')
        predicted = interpret(source,inputs)
        for x,y in zip(inputs.tolist(),predicted.tolist(),strict=True):
            rows = [{j for j in range(4) if (x>>(4*i+j))&1} for i in range(4)]
            assert fn(x)==y and y in valid and y&x==y and y.bit_count()==matching(rows)
    for x in [65536,65537,131071,2**32-1]:
        assert fn(x)==65536
    return fn,dict(source=sha(program),native=digest,lines=len(source),bytes=len(program),inputs=65536)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        print(certify(sys.argv[1],Path(tmp))[1])
