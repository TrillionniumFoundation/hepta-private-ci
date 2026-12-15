"""Bounded Q20 arithmetic emitted as HIA v8; Python references use integer algebra."""

import itertools

Q = 1 << 20
W = 1000 * Q
VALUE = 600_000 * Q
PACK_BASE = Q + 1


def trunc(n, d):
    assert d > 0
    return (abs(n) // d) * (-1 if n < 0 else 1)


def clamp(x, lo, hi):
    return min(hi, max(lo, x))


class Assembly:
    def __init__(self, name, bounds, check_bounds=True):
        self.name, self.bounds = name, bounds
        self.index = itertools.count()
        args = ','.join(k + ':i64' for k in bounds)
        self.lines = [f'hia-asm.v1 hepta.hia.program.v8 cell12_{name}',
                      f'exports({name})',
                      f'fn {name}({args}) -> (i64) effects(trap) entry(entry)',
                      f'block entry({args})']
        if not check_bounds:
            self.valid = None
            self.args = {k: k for k in bounds}
            return
        checks = [self.op('bool.and', self.cmp('ge', k, a), self.cmp('le', k, b))
                  for k, (a, b) in bounds.items()]
        self.valid = checks[0]
        for check in checks[1:]:
            self.valid = self.op('bool.and', self.valid, check)
        self.args = {k: self.select(self.valid, k, 0) for k in bounds}

    def put(self, instruction, typ='i64'):
        name = 'v' + str(next(self.index))
        self.lines.append(f'  {name}:{typ} = {instruction}')
        return name

    def value(self, x):
        return x if isinstance(x, str) else self.put('const() {"value":' + str(x) + '}')

    def op(self, instruction, *args):
        typ = 'bool' if instruction.startswith(('compare.', 'bool.')) else 'i64'
        return self.put(instruction + '(' + ','.join(map(self.value, args)) + ')', typ)

    def cmp(self, instruction, a, b):
        return self.op('compare.' + instruction, a, b)

    def select(self, condition, a, b):
        return self.op('select', condition, a, b)

    def math(self, operation, a, b):
        ending = '.checked' if operation == 'div' else '.wrap'
        return self.op('int.' + operation + ending, a, b)

    def clip(self, x, low, high):
        return self.select(self.cmp('lt', x, low), low,
                           self.select(self.cmp('gt', x, high), high, x))

    def finish(self, result):
        if self.valid is not None:
            result = self.select(self.valid, result, -1)
        return '\n'.join(self.lines + [f'  ret({result})', 'end', '']).encode()


def update_reference(w, e, phi, selected, decay, step):
    next_e = max(trunc(e * decay, Q), phi if selected else 0)
    next_w = clamp(w + trunc(step * next_e, Q), -W, W)
    return (next_w + W) * PACK_BASE + next_e


def update_source(name='update_pair', check_bounds=True, shifts=False):
    a = Assembly(name, dict(w=(-W, W), e=(0, Q), phi=(0, Q),
                           selected=(0, 1), decay=(0, Q), step=(-5 * Q, 5 * Q)),
                 check_bounds=check_bounds)
    w, e, phi, selected, decay, step = a.args.values()
    product = a.math('mul', e, decay)
    decayed = a.op('int.shr.checked', product, 20) if shifts else a.math('div', product, Q)
    active = a.select(a.cmp('eq', selected, 1), phi, 0)
    next_e = a.select(a.cmp('gt', decayed, active), decayed, active)
    product = a.math('mul', step, next_e)
    if shifts:
        # Arithmetic shift rounds down; add Q-1 only to negative products so
        # the result matches signed division toward zero. Bounds prove both
        # product and adjustment fit i64, and the shift count is exactly 20.
        bias = a.select(a.cmp('lt', product, 0), Q - 1, 0)
        increment = a.op('int.shr.checked', a.math('add', product, bias), 20)
    else:
        increment = a.math('div', product, Q)
    next_w = a.clip(a.math('add', w, increment), -W, W)
    packed = a.math('add', a.math('mul', a.math('add', next_w, W), PACK_BASE), next_e)
    return a, a.finish(packed), update_reference


def td_reference(current, expected, reward, gamma, terminal):
    future = 0 if terminal else trunc(expected * gamma, Q)
    # Offset makes -1 reserved for an invalid request.
    return clamp(reward + future - current, -5 * Q, 5 * Q) + 5 * Q


def td_source():
    a = Assembly('td_error', dict(current=(-VALUE, VALUE), expected=(-VALUE, VALUE),
                                 reward=(-Q, Q), gamma=(0, Q), terminal=(0, 1)))
    current, expected, reward, gamma, terminal = a.args.values()
    future = a.select(a.cmp('eq', terminal, 1), 0,
                      a.math('div', a.math('mul', expected, gamma), Q))
    error = a.clip(a.math('sub', a.math('add', reward, future), current), -5 * Q, 5 * Q)
    return a, a.finish(a.math('add', error, 5 * Q)), td_reference


def step_reference(alpha, error, norm):
    return trunc(alpha * error, max(Q, norm)) + 5 * Q


def step_source():
    a = Assembly('step_delta', dict(alpha=(0, Q), error=(-5 * Q, 5 * Q), norm=(0, 577 * Q)))
    alpha, error, norm = a.args.values()
    denominator = a.select(a.cmp('lt', norm, Q), Q, norm)
    step = a.math('div', a.math('mul', alpha, error), denominator)
    return a, a.finish(a.math('add', step, 5 * Q)), step_reference


KERNELS = {f()[0].name: f() for f in (update_source, td_source, step_source)}

# This export is private to the array transport, which validates every input
# before calling it. The public scalar export retains its own bounds checks.
ADMITTED_UPDATE = update_source('update_pair_admitted', check_bounds=False)
SHIFT_UPDATE = update_source('update_pair_shift', check_bounds=False, shifts=True)
