"""Emit signed Q27 HIA assembly, deterministic scalar fixtures and contact fit.

python3 -B -m native_hia2.generate --write  # run from parent directory
"""
from pathlib import Path
from math import factorial
import argparse
import json

ROOT = Path(__file__).resolve().parent
BITS, BASE, OFFSET = 27, 1 << 31, 1 << 30
Q = 1 << BITS


def quant(x):
    return round(float(x)*Q)


def fit():
    import numpy as np
    from numpy.polynomial import Chebyshev, Polynomial
    import flow
    # Tiny positive abscissas are excluded to limit cancellation in (1-P)/x^2.
    x = np.linspace(.0001, 1.6, 4096)
    call, panic, _, _ = flow.exact(x)

    def coeff(y):
        f = Chebyshev.fit(x * 1.25 - 1, y / x**2, 24, domain=[-1, 1])
        return [quant(a) for a in f.convert(kind=Polynomial).coef]

    return dict(call=coeff(call), panic=coeff(1-panic),
                c0=quant(flow.C0), p0=quant(flow.P0))


class SSA:
    def __init__(self, name, params):
        self.name = 'hx2_' + name
        self.params = params
        self.cache = {}
        self.ops = []

    def op(self, opname, *args, typ='i64', **attrs):
        args = tuple(self.const(v) if isinstance(v, int) else v for v in args)
        k = (opname, args, tuple(attrs.items()))
        if k not in self.cache:
            var = 'r' + str(len(self.ops))
            self.ops.append((var, typ, opname, args, attrs))
            self.cache[k] = var
        return self.cache[k]

    def const(self, n):
        return self.op('const', value=n)

    def plus(self, a, b):
        return self.op('int.add.checked', a, b)

    def sub(self, a, b):
        return self.op('int.sub.checked', a, b)

    def times(self, a, b):
        return self.op('int.mul.checked', a, b)

    def div(self, a, b):
        return self.op('int.div.checked', a, b)

    def shift(self, a, k=BITS):
        return self.op('int.shr.checked', self.plus(a, 1 << (k-1)), k)

    def mul(self, a, b):
        return self.shift(self.times(a, b))

    def clip(self, a, lo, hi):
        x = self.op('select', self.op('compare.lt', a, lo, typ='bool'), lo, a)
        return self.op('select', self.op('compare.gt', x, hi, typ='bool'), hi, x)

    def pack(self, u, v):
        # Overflow of either signed subfield must fail instead of aliasing.
        invalid = [self.op('compare.ne', z, self.clip(z, -OFFSET, OFFSET-1), typ='bool')
                   for z in [u, v]]
        bad = self.op('bool.or', *invalid, typ='bool')
        value = self.plus(self.times(u, BASE), self.plus(v, OFFSET))
        return self.op('select', bad, -(1 << 62), value)

    def asm(self, result):
        signature = ','.join(f'{x}:i64' for x in self.params)
        lines = [f'fn {self.name}({signature}) -> (i64) effects(trap) entry(entry)',
                 f'block entry({signature})']
        for name, typ, opname, args, attrs in self.ops:
            ext = ' ' + json.dumps(attrs, separators=(',', ':')) if attrs else ''
            lines.append(f"  {name}:{typ} = {opname}({','.join(args)}){ext}")
        return '\n'.join(lines+[f'  ret({result})', 'end'])


def build(fit):
    kernels = {}

    def emit(name, args, kernel):
        prog = SSA(name, args.split())
        result = kernel(prog, *prog.params)
        kernels[prog.name] = prog.asm(result)

    def channel(p, x, name):
        z = p.clip(x, 0, quant(1.6))
        t = p.sub(p.shift(p.times(z, 5), 2), Q)
        coef = fit[name]
        value, slope = coef[-1], 0
        for c in reversed(coef[:-1]):
            slope = p.plus(p.mul(t, slope), value)
            value = p.plus(p.mul(t, value), c)
        d = p.mul(z, p.plus(p.times(2, value), p.mul(quant(1.25), p.mul(z, slope))))
        y = p.mul(z, p.mul(z, value))
        if name == 'panic':
            y, d = p.sub(Q, y), p.sub(0, d)
        return p.pack(y, d)

    def tanh(p, drive):
        u = p.shift(p.clip(drive, -10*Q, 10*Q), 4)
        u2 = p.mul(u, u)
        num = p.plus(Q, p.mul(u2, p.plus(quant(105/945), p.mul(u2, quant(1/945)))))
        den = p.plus(Q, p.mul(u2, p.plus(quant(420/945), p.mul(u2, quant(15/945)))))
        v = p.div(p.times(u, num), den)
        for _ in range(4):
            v = p.div(p.times(2*Q, v), p.plus(Q, p.mul(v, v)))
        return p.clip(v, -Q, Q)

    d, dt, rate, rho, g, k, drive = map(quant, [.32, .38, .38*.4, .65, .65, .8, .45])

    def state(p, x, a, c, r, v):
        reg = p.mul(g, p.sub(r, fit['p0']))
        dx = p.sub(p.sub(d, x), p.mul(k, p.sub(c, fit['c0'])))
        dx = p.plus(p.plus(dx, p.sub(a, reg)), p.mul(drive, v))
        return p.pack(p.plus(x, p.mul(dt, dx)), p.plus(a, p.mul(rate, p.sub(reg, a))))

    def adjoint(p, dx, da, dc, dp):
        reg = p.mul(g, dp)
        jac = p.sub(Q, p.mul(dt, p.plus(Q, p.plus(p.mul(k, dc), reg))))
        return p.pack(p.plus(p.mul(dx, jac), p.mul(da, p.mul(rate, reg))),
                      p.plus(p.mul(dt, dx), p.mul(Q-rate, da)))

    def dot(p, *args):
        s = args[0]
        n = len(args) // 2
        for x, y in zip(args[1:n+1], args[n+1:]):
            s = p.plus(s, p.times(x, y))
        return s  # Q54, including any incoming accumulator.

    def negexp(p, arg):
        u = p.shift(p.clip(arg, -20*Q, 0), 6)
        v = quant(1/factorial(9))
        for i in range(8, -1, -1):
            v = p.plus(quant(1/factorial(i)), p.mul(u, v))
        for _ in range(6):
            v = p.mul(v, v)
        return v

    def update(p, w, velocity, grad, lr, momentum):
        vel = p.plus(p.mul(momentum, velocity), grad)
        return p.pack(p.sub(w, p.mul(lr, vel)), vel)

    for n in ('call', 'panic'):
        emit(n, 'x', lambda p, x: channel(p, x, n))
    emit('tanh', 'u', tanh)
    emit('state', 'x a call panic v', state)
    emit('wire', 'm nx', lambda p, m, nx: p.plus(p.mul(Q-rho, m),
                                                  p.mul(4*rho, p.sub(nx, d))))
    emit('dx', 'dx dm', lambda p, x, m: p.plus(x, p.mul(4*rho, m)))
    emit('du', 'dx v', lambda p, x, v: p.mul(p.mul(x, quant(.38*.45)), p.sub(Q, p.mul(v, v))))
    emit('adj', 'dx da dc dp', adjoint)
    emit('dm', 'dm rec', lambda p, m, r: p.plus(p.mul(Q-rho, m), r))
    emit('mac', 's x y', dot)
    emit('dot8', 's '+' '.join(f'{a}{i}' for a in 'xy' for i in range(8)), dot)
    emit('round', 's', lambda p, s: p.shift(s))
    emit('add', 'x y', lambda p, x, y: p.plus(x, y))
    emit('mean', 's n', lambda p, s, n: p.div(s, n))
    emit('exp', 'arg', negexp)
    emit('ce', 'num den target batch', lambda p, u, v, y, b:
         p.div(p.sub(p.div(p.times(u, Q), v), y), b))
    emit('step', 'w vel grad lr momentum', update)
    return '\n'.join(['hia-asm.v1 hepta.hia.program.v8 hx2_q27', 'exports('+','.join(kernels)+')',
                      *kernels.values(), ''])


def evaluate(assembly):
    """Parse emitted SSA and simulate primitive operations with bounded Python ints."""
    def div(a, b):
        return abs(a)//abs(b) * (-1 if (a < 0) != (b < 0) else 1)
    ops = {'int.add.checked': int.__add__, 'int.sub.checked': int.__sub__,
           'int.mul.checked': int.__mul__, 'int.div.checked': div,
           'int.shr.checked': int.__rshift__, 'compare.lt': int.__lt__,
           'compare.gt': int.__gt__, 'compare.ne': int.__ne__,
           'bool.or': lambda x, y: x or y, 'select': lambda c, x, y: x if c else y}
    funcs = {}
    for body in assembly.split('\nfn ')[1:]:
        title, _, *lines = body.splitlines()
        name, names = title.split(')', 1)[0].split('(')
        params = [s.split(':')[0] for s in names.split(',')]
        values = []
        for line in lines:
            if line.startswith('  ret('):
                ret = line.strip()[4:-1]
                break
            dst, rhs = line.strip().split(' = ')
            op, args = rhs.split('(')
            args, attrs = args.split(')')
            values.append((dst.split(':')[0], op, args.split(',') if args else [],
                           json.loads(attrs)['value'] if attrs else None))

        def apply(*args, params=params, values=values, ret=ret):
            bindings = dict(zip(params, args, strict=True))
            for k, op, inputs, value in values:
                x = value if op == 'const' else ops[op](*(bindings[j] for j in inputs))
                if not -(1 << 63) <= x < (1 << 63):
                    raise OverflowError((k, op, args))
                bindings[k] = x
            return bindings[ret]
        funcs[name] = apply
    return funcs


def workload(assembly):
    funcs = evaluate(assembly)
    cases = []
    for n, args in [
            ('call', [(z,) for z in [-1, 0, 1, .32, .75, 1.6]]),
            ('panic', [(z,) for z in [-1, 0, 1, .32, .75, 1.6]]),
            ('tanh', [(-20,), (-.12,), (.51,), (10,)]),
            ('state', [(.01, -.11, .0001, .99, -.72), (-.12, .18, 0, 1, .5)]),
            ('wire', [(-.5, -.03)]), ('dx', [(-.5, .1)]), ('du', [(-.3, .52)]),
            ('adj', [(-.1, -.1, .7, -1.1)]), ('dm', [(.3, -.4)]),
            ('mac', [(0, -.5, .25)]), ('dot8', [(0, *[i/10 for i in range(-8, 8)])]),
            ('round', [(-.6,)]), ('add', [(1.25, -1)]), ('mean', [(-.5, 1)]),
            ('exp', [(-2,)]), ('ce', [(.5, 1.5, 1, 1)]), ('step', [(.11, -.1, .2, .01, .9)])]:
        fn = 'hx2_'+n
        for row in args:
            xs = list(map(quant, row))
            if n in ('ce', 'mean'):
                xs[-1] = 48
            if n == 'round':
                xs[0] *= Q
            cases.append(dict(arguments=xs, function=fn,
                              expected=dict(status='returned', values=[funcs[fn](*xs)])))
    return dict(schema='hepta.hia.agent.workload.v1', cases=cases,
                warmup_iterations=0, repetitions=1)


def wire(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'))+'\n'


if __name__ == '__main__':
    opts = argparse.ArgumentParser()
    opts.add_argument('--write', action='store_true')
    args = opts.parse_args()
    poly = fit()
    asm = build(poly)
    for name, data in [('fit.json', wire(poly)), ('hx2.hia', asm), ('workload.json', wire(workload(asm)))]:
        if args.write:
            (ROOT/name).write_text(data)
        elif (ROOT/name).read_text() != data:
            raise ValueError('Regenerated file differs: '+name)
        print(name, len(data))
