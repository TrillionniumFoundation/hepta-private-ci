#!/usr/bin/env python3
"""Emit finite binary64 RN-even software arithmetic in HIA integer Core.

Assembly scaffold and shift/jam strategy derive from this project RN32 generator
b9f82a0b43a27a347757a6bab884605c5418bc1995ad4f7c7332ad2afdf32613.
This emitter performs no arithmetic qualification, model inference or fitting.
"""
import json
from pathlib import Path


class Assembly:
    def __init__(self):
        self.lines = ['hia-asm.v1 hepta.hia.program.v8 restricted_rn_binary64_v1']
        self.number = 0

    def var(self, typ):
        self.number += 1
        return f'v{self.number}', typ

    @staticmethod
    def names(values):
        return ','.join(value[0] for value in values)

    @staticmethod
    def declarations(values):
        return ','.join(f'{name}:{typ}' for name, typ in values)

    def function(self, name, types, result='u64', effects='trap'):
        values = [self.var(t) for t in types]
        self.lines += [f'fn {name}({self.declarations(values)}) -> ({result}) effects({effects}) entry(entry)',
                       f'block entry({self.declarations(values)})']
        return values

    def block(self, name, types=()):
        values = [self.var(t) for t in types]
        self.lines.append(f'block {name}({self.declarations(values)})')
        return values

    def op(self, typ, op, args=(), **attrs):
        value = self.var(typ)
        suffix = ' ' + json.dumps(attrs, separators=(',', ':')) if attrs else ''
        self.lines.append(f'  {value[0]}:{typ} = {op}({self.names(args)}){suffix}')
        return value

    def c(self, typ, value):
        return self.op(typ, 'const', value=value)

    def cast(self, typ, value, mode='checked'):
        return self.op(typ, 'int.cast', [value], mode=mode)

    def binary(self, op, left, right):
        return self.op(left[1], op, [left, right])

    def cmp(self, relation, left, right):
        return self.op('bool', 'compare.' + relation, [left, right])

    def both(self, left, right):
        return self.op('bool', 'bool.and', [left, right])

    def either(self, left, right):
        return self.op('bool', 'bool.or', [left, right])

    def choose(self, flag, yes, no):
        assert yes[1] == no[1]
        return self.op(yes[1], 'select', [flag, yes, no])

    def call(self, name, args):
        return self.op('u64', 'call', args, function=name)

    def branch(self, cond, yes, yes_args, no, no_args):
        self.lines.append(f'  branch {cond[0]} {yes}({self.names(yes_args)}) {no}({self.names(no_args)})')

    def jump(self, label, args):
        self.lines.append(f'  jump {label}({self.names(args)})')

    def ret(self, value):
        self.lines.append(f'  ret({value[0]})')

    def end(self):
        self.lines.append('end')

    def error(self, label, status):
        self.block(label)
        self.ret(self.c('u64', 0x7ff8000000000000 | status))


def jam(a):
    x, d = a.function('shr_jam64', ['u64', 'u32'])
    z = a.c('u32', 0)
    a.branch(a.cmp('eq', d, z), 'unchanged', [x], 'nonzero', [x, d])
    x, = a.block('unchanged', ['u64'])
    a.ret(x)
    x, d = a.block('nonzero', ['u64', 'u32'])
    a.branch(a.cmp('lt', d, a.c('u32', 64)), 'small', [x, d], 'large', [x])
    x, d = a.block('small', ['u64', 'u32'])
    du = a.cast('u64', d)
    shifted = a.binary('int.shr.checked', x, du)
    mask = a.binary('int.sub.checked', a.binary('int.shl.checked', a.c('u64', 1), du), a.c('u64', 1))
    lost = a.cmp('ne', a.binary('bit.and', x, mask), a.c('u64', 0))
    jam_bit = a.choose(lost, a.c('u64', 1), a.c('u64', 0))
    a.ret(a.binary('bit.or', shifted, jam_bit))
    x, = a.block('large', ['u64'])
    a.ret(a.choose(a.cmp('ne', x, a.c('u64', 0)), a.c('u64', 1), a.c('u64', 0)))
    a.end()


def pack(a):
    s, e, m = a.function('round_pack64', ['u64', 'i32', 'u64'])
    good = a.both(a.cmp('le', s, a.c('u64', 1)), a.cmp('ge', e, a.c('i32', -1200)))
    good = a.both(good, a.cmp('le', e, a.c('i32', 3200)))
    good = a.both(good, a.cmp('lt', m, a.c('u64', 1 << 57)))
    a.branch(good, 'check_zero', [s, e, m], 'invalid', [])
    s, e, m = a.block('check_zero', ['u64', 'i32', 'u64'])
    a.branch(a.cmp('eq', m, a.c('u64', 0)), 'zero', [s], 'large', [s, e, m])
    s, = a.block('zero', ['u64'])
    a.ret(a.binary('int.shl.checked', s, a.c('u64', 63)))
    s, e, m = a.block('large', ['u64', 'i32', 'u64'])
    a.branch(a.cmp('ge', m, a.c('u64', 1 << 56)), 'right', [s, e, m], 'left', [s, e, m])
    s, e, m = a.block('right', ['u64', 'i32', 'u64'])
    m = a.call('shr_jam64', [m, a.c('u32', 1)])
    e = a.binary('int.add.checked', e, a.c('i32', 1))
    a.jump('under', [s, e, m])
    s, e, m = a.block('left', ['u64', 'i32', 'u64'])
    more = a.both(a.cmp('lt', m, a.c('u64', 1 << 55)), a.cmp('gt', e, a.c('i32', 1)))
    a.branch(more, 'left_step', [s, e, m], 'under', [s, e, m])
    s, e, m = a.block('left_step', ['u64', 'i32', 'u64'])
    m = a.binary('int.shl.checked', m, a.c('u64', 1))
    e = a.binary('int.sub.checked', e, a.c('i32', 1))
    a.jump('left', [s, e, m])
    s, e, m = a.block('under', ['u64', 'i32', 'u64'])
    a.branch(a.cmp('lt', e, a.c('i32', 1)), 'subnormal', [s, e, m], 'round', [s, e, m])
    s, e, m = a.block('subnormal', ['u64', 'i32', 'u64'])
    distance = a.cast('u32', a.binary('int.sub.checked', a.c('i32', 1), e))
    m = a.call('shr_jam64', [m, distance])
    a.jump('round', [s, a.c('i32', 1), m])
    s, e, m = a.block('round', ['u64', 'i32', 'u64'])
    q = a.binary('int.shr.checked', m, a.c('u64', 3))
    r = a.binary('bit.and', m, a.c('u64', 7))
    odd = a.cmp('ne', a.binary('bit.and', q, a.c('u64', 1)), a.c('u64', 0))
    increment = a.either(a.cmp('gt', r, a.c('u64', 4)), a.both(a.cmp('eq', r, a.c('u64', 4)), odd))
    q = a.binary('int.add.checked', q, a.choose(increment, a.c('u64', 1), a.c('u64', 0)))
    a.branch(a.cmp('ge', q, a.c('u64', 1 << 53)), 'carry', [s, e, q], 'assemble', [s, e, q])
    s, e, q = a.block('carry', ['u64', 'i32', 'u64'])
    a.jump('assemble', [s, a.binary('int.add.checked', e, a.c('i32', 1)),
                        a.binary('int.shr.checked', q, a.c('u64', 1))])
    s, e, q = a.block('assemble', ['u64', 'i32', 'u64'])
    a.branch(a.cmp('ge', e, a.c('i32', 2047)), 'overflow', [], 'encode', [s, e, q])
    s, e, q = a.block('encode', ['u64', 'i32', 'u64'])
    sub = a.both(a.cmp('eq', e, a.c('i32', 1)), a.cmp('lt', q, a.c('u64', 1 << 52)))
    exponent = a.choose(sub, a.c('u64', 0), a.cast('u64', e))
    word = a.binary('bit.or', a.binary('int.shl.checked', s, a.c('u64', 63)),
                    a.binary('int.shl.checked', exponent, a.c('u64', 52)))
    fraction = a.binary('bit.and', q, a.c('u64', (1 << 52) - 1))
    a.ret(a.binary('bit.or', word, fraction))
    a.error('invalid', 1)
    a.error('overflow', 2)
    a.end()


def decode(a, word):
    exponent = a.binary('bit.and', a.binary('int.shr.checked', word, a.c('u64', 52)), a.c('u64', 2047))
    fraction = a.binary('bit.and', word, a.c('u64', (1 << 52) - 1))
    normal = a.cmp('ne', exponent, a.c('u64', 0))
    significand = a.binary('bit.or', fraction, a.choose(normal, a.c('u64', 1 << 52), a.c('u64', 0)))
    return exponent, a.choose(normal, exponent, a.c('u64', 1)), significand


def addition(a):
    x, y = a.function('f64_add_word', ['u64', 'u64'])
    ex, _, _ = decode(a, x)
    ey, _, _ = decode(a, y)
    finite = a.both(a.cmp('ne', ex, a.c('u64', 2047)), a.cmp('ne', ey, a.c('u64', 2047)))
    a.branch(finite, 'finite', [x, y], 'invalid', [])
    x, y = a.block('finite', ['u64', 'u64'])
    mask = a.c('u64', 0x7fffffffffffffff)
    choose_x = a.cmp('ge', a.binary('bit.and', x, mask), a.binary('bit.and', y, mask))
    hi, lo = a.choose(choose_x, x, y), a.choose(choose_x, y, x)
    _, eh, mh = decode(a, hi)
    _, el, ml = decode(a, lo)
    h = a.binary('int.shl.checked', mh, a.c('u64', 3))
    l = a.binary('int.shl.checked', ml, a.c('u64', 3))
    distance = a.cast('u32', a.binary('int.sub.checked', eh, el))
    l = a.call('shr_jam64', [l, distance])
    sign = a.binary('int.shr.checked', hi, a.c('u64', 63))
    same = a.cmp('eq', a.binary('bit.and', a.binary('bit.xor', hi, lo), a.c('u64', 1 << 63)), a.c('u64', 0))
    total = a.choose(same, a.binary('int.add.checked', h, l), a.binary('int.sub.checked', h, l))
    cancellation = a.both(a.cmp('eq', total, a.c('u64', 0)), a.op('bool', 'bool.not', [same]))
    sign = a.choose(cancellation, a.c('u64', 0), sign)
    a.ret(a.call('round_pack64', [sign, a.cast('i32', eh), total]))
    a.error('invalid', 1)
    a.end()


def multiplication(a):
    x, y = a.function('f64_mul_word', ['u64', 'u64'])
    ex, ea, ma = decode(a, x)
    ey, eb, mb = decode(a, y)
    finite = a.both(a.cmp('ne', ex, a.c('u64', 2047)), a.cmp('ne', ey, a.c('u64', 2047)))
    sign = a.binary('int.shr.checked', a.binary('bit.xor', x, y), a.c('u64', 63))
    a.branch(finite, 'finite', [sign, ea, ma, eb, mb], 'invalid', [])
    sign, ea, ma, eb, mb = a.block('finite', ['u64', 'u64', 'u64', 'u64', 'u64'])
    zero = a.either(a.cmp('eq', ma, a.c('u64', 0)), a.cmp('eq', mb, a.c('u64', 0)))
    a.branch(zero, 'zero', [sign], 'normal_a', [sign, a.cast('i32', ea), ma, a.cast('i32', eb), mb])
    sign, = a.block('zero', ['u64'])
    a.ret(a.binary('int.shl.checked', sign, a.c('u64', 63)))
    types = ['u64', 'i32', 'u64', 'i32', 'u64']
    sign, ea, ma, eb, mb = a.block('normal_a', types)
    a.branch(a.cmp('lt', ma, a.c('u64', 1 << 52)), 'step_a', [sign, ea, ma, eb, mb], 'normal_b', [sign, ea, ma, eb, mb])
    sign, ea, ma, eb, mb = a.block('step_a', types)
    a.jump('normal_a', [sign, a.binary('int.sub.checked', ea, a.c('i32', 1)), a.binary('int.shl.checked', ma, a.c('u64', 1)), eb, mb])
    sign, ea, ma, eb, mb = a.block('normal_b', types)
    a.branch(a.cmp('lt', mb, a.c('u64', 1 << 52)), 'step_b', [sign, ea, ma, eb, mb], 'multiply', [sign, ea, ma, eb, mb])
    sign, ea, ma, eb, mb = a.block('step_b', types)
    a.jump('normal_b', [sign, ea, ma, a.binary('int.sub.checked', eb, a.c('i32', 1)), a.binary('int.shl.checked', mb, a.c('u64', 1))])
    sign, ea, ma, eb, mb = a.block('multiply', types)
    # Exact 53 x 53 product from four <=64-bit partial products.
    mask32 = a.c('u64', (1 << 32) - 1)
    a0 = a.binary('bit.and', ma, mask32)
    a1 = a.binary('int.shr.checked', ma, a.c('u64', 32))
    b0 = a.binary('bit.and', mb, mask32)
    b1 = a.binary('int.shr.checked', mb, a.c('u64', 32))
    p00 = a.binary('int.mul.checked', a0, b0)
    p01 = a.binary('int.mul.checked', a0, b1)
    p10 = a.binary('int.mul.checked', a1, b0)
    p11 = a.binary('int.mul.checked', a1, b1)
    cross = a.binary('int.add.checked', p01, p10)
    middle = a.binary('int.add.checked', a.binary('int.shr.checked', p00, a.c('u64', 32)),
                      a.binary('bit.and', cross, mask32))
    lo = a.binary('bit.or', a.binary('bit.and', p00, mask32),
                  a.binary('int.shl.checked', a.binary('bit.and', middle, mask32), a.c('u64', 32)))
    hi = a.binary('int.add.checked', p11, a.binary('int.shr.checked', cross, a.c('u64', 32)))
    hi = a.binary('int.add.checked', hi, a.binary('int.shr.checked', middle, a.c('u64', 32)))
    high = a.cmp('ge', hi, a.c('u64', 1 << 41))
    distance = a.choose(high, a.c('u64', 50), a.c('u64', 49))
    left = a.binary('int.sub.checked', a.c('u64', 64), distance)
    extended = a.binary('bit.or', a.binary('int.shl.checked', hi, left),
                        a.binary('int.shr.checked', lo, distance))
    lost_mask = a.binary('int.sub.checked', a.binary('int.shl.checked', a.c('u64', 1), distance), a.c('u64', 1))
    sticky = a.cmp('ne', a.binary('bit.and', lo, lost_mask), a.c('u64', 0))
    extended = a.binary('bit.or', extended, a.choose(sticky, a.c('u64', 1), a.c('u64', 0)))
    exponent = a.binary('int.sub.checked', a.binary('int.add.checked', ea, eb), a.c('i32', 1023))
    exponent = a.binary('int.add.checked', exponent, a.choose(high, a.c('i32', 1), a.c('i32', 0)))
    a.ret(a.call('round_pack64', [sign, exponent, extended]))
    a.error('invalid', 1)
    a.end()


def load_word(a):
    data, offset = a.function('load_word64', ['readbuf', 'usize'], result='u64', effects='read,trap')
    value = a.c('u64', 0)
    for index in range(8):
        where = a.binary('int.add.checked', offset, a.c('usize', index))
        byte = a.op('u8', 'buffer.load', [data, where])
        word = a.cast('u64', byte)
        word = a.binary('int.shl.checked', word, a.c('u64', index * 8))
        value = a.binary('bit.or', value, word)
    a.ret(value)
    a.end()


def store_word(a, output, value):
    for index in range(8):
        part = a.binary('int.shr.checked', value, a.c('u64', index * 8))
        byte = a.cast('u8', part, 'wrap')
        offset = a.c('usize', index)
        a.lines.append('  _ = buffer.store(' + a.names([output, offset, byte]) + ')')


def numeric_ok(a, word):
    exponent = a.binary('bit.and', a.binary('int.shr.checked', word, a.c('u64', 52)), a.c('u64', 2047))
    return a.cmp('ne', exponent, a.c('u64', 2047))


def error_status(a, word):
    return a.cast('u32', a.binary('bit.and', word, a.c('u64', 3)))


def binary_entry(a, operation):
    data, output = a.function('f64_' + operation + '_rne', ['readbuf', 'mutbuf'], result='u32', effects='read,write,trap')
    valid = a.both(a.cmp('eq', a.op('usize', 'buffer.len', [data]), a.c('usize', 16)),
                   a.cmp('eq', a.op('usize', 'buffer.len', [output]), a.c('usize', 8)))
    a.branch(valid, 'compute', [data, output], 'extent', [])
    data, output = a.block('compute', ['readbuf', 'mutbuf'])
    left = a.call('load_word64', [data, a.c('usize', 0)])
    right = a.call('load_word64', [data, a.c('usize', 8)])
    result = a.call('f64_' + operation + '_word', [left, right])
    a.branch(numeric_ok(a, result), 'success', [output, result], 'error', [result])
    output, result = a.block('success', ['mutbuf', 'u64'])
    store_word(a, output, result)
    a.ret(a.c('u32', 0))
    result, = a.block('error', ['u64'])
    a.ret(error_status(a, result))
    a.block('extent')
    a.ret(a.c('u32', 3))
    a.end()


def dot(a):
    data, output = a.function('f64_dot53_rne', ['readbuf', 'mutbuf'], result='u32', effects='read,write,trap')
    valid = a.both(a.cmp('eq', a.op('usize', 'buffer.len', [data]), a.c('usize', 848)),
                   a.cmp('eq', a.op('usize', 'buffer.len', [output]), a.c('usize', 8)))
    a.branch(valid, 'loop', [data, output, a.c('usize', 0), a.c('u64', 0)], 'extent', [])
    data, output, index, accumulator = a.block('loop', ['readbuf', 'mutbuf', 'usize', 'u64'])
    a.branch(a.cmp('lt', index, a.c('usize', 53)), 'multiply', [data, output, index, accumulator], 'done', [output, accumulator])
    data, output, index, accumulator = a.block('multiply', ['readbuf', 'mutbuf', 'usize', 'u64'])
    offset = a.binary('int.mul.checked', index, a.c('usize', 8))
    other = a.binary('int.add.checked', offset, a.c('usize', 424))
    x = a.call('load_word64', [data, offset])
    y = a.call('load_word64', [data, other])
    product = a.call('f64_mul_word', [x, y])
    a.branch(numeric_ok(a, product), 'add', [data, output, index, accumulator, product], 'error', [product])
    data, output, index, accumulator, product = a.block('add', ['readbuf', 'mutbuf', 'usize', 'u64', 'u64'])
    total = a.call('f64_add_word', [accumulator, product])
    a.branch(numeric_ok(a, total), 'loop', [data, output, a.binary('int.add.checked', index, a.c('usize', 1)), total], 'error', [total])
    output, accumulator = a.block('done', ['mutbuf', 'u64'])
    store_word(a, output, accumulator)
    a.ret(a.c('u32', 0))
    word, = a.block('error', ['u64'])
    a.ret(error_status(a, word))
    a.block('extent')
    a.ret(a.c('u32', 3))
    a.end()


def build():
    assembly = Assembly()
    for emit in (jam, pack, addition, multiplication, load_word):
        emit(assembly)
    binary_entry(assembly, 'add')
    binary_entry(assembly, 'mul')
    dot(assembly)
    return '\n'.join(assembly.lines) + '\n'


if __name__ == '__main__':
    target = Path(__file__).with_name('PRIMITIVES.hia')
    with target.open('x') as stream:
        stream.write(build())
