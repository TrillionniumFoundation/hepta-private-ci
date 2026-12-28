"""Bind explicit HIA exports as a batch operation, or build the C++ SSA control."""
from pathlib import Path
import ctypes as ct
from hashlib import sha256
import json
import subprocess
import tempfile
import re
import numpy as np
from .generate import Q, ROOT, quant, build

NAMES = ('win','b','w','out','bias')
ASM = (ROOT/'hx2.hia').read_text()


def cpp(assembly):
    """Checked C++ control, generated from the same scalar SSA (no HIA execution)."""
    if assembly != build(json.loads((ROOT/'fit.json').read_text())):
        raise ValueError('Unexpected assembly')
    source = ['#include <cstdint>', '#include <cstdlib>', 'using I=std::int64_t;',
              'static_assert((-1LL>>1)==-1);',
              'static I divq(I x,I y){ if(!y || (x==INT64_MIN && y==-1)) std::abort(); return x/y; }']
    infix = {'int.shr.checked': '>>', 'compare.lt': '<', 'compare.gt': '>',
             'compare.ne': '!=', 'bool.or': '||'}
    checked = {'int.add.checked': 'add', 'int.sub.checked': 'sub', 'int.mul.checked': 'mul'}
    for body in assembly.split('\nfn ')[1:]:
        title, _, *lines = body.splitlines()
        name, names = title.split(')', 1)[0].split('(')
        params = ['I '+s.split(':')[0] for s in names.split(',')]
        source.append('extern "C" I '+name+'('+','.join(params)+'){')
        for line in lines:
            if line.startswith('  ret('):
                source.append('return '+line.strip()[4:-1]+';}')
                break
            dst, rhs = line.strip().split(' = ')
            op, args = rhs.split('(')
            args, attrs = args.split(')')
            var = dst.split(':')[0]
            if op in checked:
                source.append(f'I {var};if(__builtin_{checked[op]}_overflow({args},&{var}))std::abort();')
                continue
            if op == 'const':
                value = str(int(json.loads(attrs)['value']))+'LL'
            elif op in infix:
                value = args.replace(',', infix[op])
            elif op == 'int.div.checked':
                value = 'divq('+args+')'
            elif op == 'select':
                cond, yes, no = args.split(',')
                value = cond+'?'+yes+':'+no
            else:
                raise ValueError(op)
            source.append('I '+var+'='+value+';')
    return '\n'.join(source)


def fixed(a):
    if not np.isfinite(a).all() or np.any(np.abs(a)>128):
        raise ValueError('bad quantizer input')
    return np.ascontiguousarray(np.rint(a*Q), dtype=np.int64)


def flat(values):
    return np.concatenate([values[k].ravel() for k in NAMES])


def unflat(z, d):
    layout = ((d,16), (16,), (16,16), (32,10), (10,))
    start, vals = 0, {}
    for name, shape in zip(NAMES, layout):
        end = start + int(np.prod(shape))
        vals[name] = z[start:end].reshape(shape)
        start = end
    if start != z.size:
        raise ValueError('incorrect parameter count')
    return vals


def ptr(a):
    if a is None:
        return None
    if a.dtype != np.int64 or not a.flags.c_contiguous or not a.flags.aligned:
        raise TypeError('invalid array')
    return a.ctypes.data


class Engine:
    def __init__(self, so=None, digest=None):
        self.backend = 'cpp_control' if so is None else 'hia_direct'
        with tempfile.TemporaryDirectory(dir=ROOT) as name:
            tmp = Path(name)
            args = ['c++','-std=c++17','-O3','-Wall','-Werror','-fPIC','-shared',
                    str(ROOT/'bridge.cpp'), '-Wl,-z,defs', '-o', str(tmp/'driver.so')]
            if so is None:
                (tmp/'control.cpp').write_text(cpp(ASM))
                args.append(str(tmp/'control.cpp'))
            else:
                data = Path(so).read_bytes()
                if sha256(data).hexdigest() != digest:
                    raise ValueError('HIA image hash mismatch')
                target = tmp/'hx2.so'
                target.write_bytes(data)
                args.append(str(target))
            subprocess.run(args, check=True)
            self.lib = ct.CDLL(str(tmp/'driver.so'))
        self.lib.batch.argtypes = [ct.c_int]*3+[ct.c_void_p]*7
        self.lib.grid.argtypes = [ct.c_int]+[ct.c_void_p]*2
        self.lib.update.argtypes = [ct.c_int]+[ct.c_void_p]*3+[ct.c_int64]*2
        self.check()

    def check(self):
        cases = json.loads((ROOT/'workload.json').read_text())['cases']
        for case in cases:
            name = case['function']
            if not re.fullmatch(r'hx2_[a-z0-9]+',name):
                raise ValueError('unexpected export name')
            f = getattr(self.lib, name)
            f.argtypes = [ct.c_int64]*len(case['arguments'])
            f.restype = ct.c_int64
            if f(*case['arguments']) != case['expected']['values'][0]:
                raise AssertionError(name)

    def grid(self, x):
        xx = fixed(x.ravel())
        out = np.empty((xx.size,6), dtype=np.int64)
        if self.lib.grid(xx.size,ptr(xx),ptr(out)):
            raise ValueError('grid failure')
        return out

    def batch(self, p, x, y=None, input_grad=False):
        n,t,d=x.shape
        if not (1<=n<=2048 and 1<=t<=1024 and d in (8,16)):
            raise ValueError('outside benchmark shape')
        if p.shape != ((d+17)*16+330,) or (y is not None and y.shape!=(n,)):
            raise ValueError('parameter or label shape')
        z=np.empty((n,10),dtype=np.int64)
        wire=np.empty((n,t,16),dtype=np.int64)
        grad=None if y is None else np.empty_like(p)
        di=np.empty_like(x) if input_grad and y is not None else None
        code=self.lib.batch(n,t,d,*map(ptr,(x,y,p,wire,z,grad,di)))
        if code:
            raise ArithmeticError(code)
        return z,wire,grad,di

    def step(self,p,vel,grad,lr=.05,momentum=.9):
        if not (p.ndim==1 and p.shape==vel.shape==grad.shape and
                p.flags.writeable and vel.flags.writeable):
            raise ValueError('bad update arrays')
        code=self.lib.update(p.size,ptr(p),ptr(vel),ptr(grad),quant(lr),quant(momentum))
        if code:
            raise ArithmeticError(code)
