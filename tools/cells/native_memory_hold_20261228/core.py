"""A typed HIA Core program for exact two-slot Q12 memory updates."""
SYMBOL = 'hmem_step_q12'
REJECT = (1 << 64) - 1


class Operations:
    def __init__(self, prefix):
        self.ops, self.constants, self.prefix = [], {}, prefix

    def op(self, opcode, args, kind='u64', attrs=None):
        name = self.prefix + str(len(self.ops))
        self.ops.append(dict(op=opcode, args=args, out=[dict(name=name, type=kind)],
                             attrs={} if attrs is None else attrs))
        return name

    def const(self, value, kind='u64'):
        key = kind, value
        if key not in self.constants:
            self.constants[key] = self.op('const', [], kind, {'value': value})
        return self.constants[key]

    def cmp(self, opcode, a, b):
        return self.op('compare.' + opcode, [a, b], 'bool')

    def combine(self, opcode, values):
        result = values[0]
        for value in values[1:]:
            result = self.op('bool.' + opcode, [result, value], 'bool')
        return result


def params(names):
    return [dict(name=n, type='i64' if n.endswith('payload') else 'u64') for n in names]


def block(name, names, ops, term):
    return dict(id=name, params=params(names), ops=ops.ops, term=term)


def branch(condition, yes, yes_args, no, no_args):
    return dict(op='branch', cond=condition, then=dict(target=yes, args=yes_args),
                **{'else': dict(target=no, args=no_args)})


def document():
    entry, admitted, control, write, slot0, slot1, reject = [Operations(n+'_') for n in
        ('entry', 'admitted', 'control', 'write', 'slot0', 'slot1', 'reject')]
    e = entry
    state, op, address, payload = 'state', 'op', 'address', 'payload'
    mask = e.const(65535)
    m0 = e.op('bit.and', [state, mask])
    m1 = e.op('bit.and', [e.op('int.shr.checked', [state, e.const(16)]), mask])
    flags = e.op('int.shr.checked', [state, e.const(32)])
    zero = e.const(0)
    valid = [e.cmp('le', state, e.const((1 << 34)-1))]
    for index, word in enumerate((m0, m1)):
        present = e.op('bit.and', [flags, e.const(1 << index)])
        valid.append(e.combine('or', [e.cmp('ne', present, zero), e.cmp('eq', word, zero)]))
        valid.append(e.combine('or', [e.cmp('le', word, e.const(4096)),
                                      e.cmp('ge', word, e.const(61440))]))
    control_valid = e.combine('and', [e.cmp('eq', address, zero),
                                      e.cmp('eq', payload, e.const(0, 'i64'))])
    write_valid = e.combine('and', [e.cmp('le', address, e.const(1)),
        e.cmp('ge', payload, e.const(-4096, 'i64')), e.cmp('le', payload, e.const(4096, 'i64'))])
    selected = e.op('select', [e.cmp('eq', op, e.const(1)), write_valid, control_valid], 'bool')
    valid += [e.cmp('le', op, e.const(2)), selected]
    decision = e.combine('and', valid)
    a = admitted
    is_write = a.cmp('eq', 'a_op', a.const(1))
    c = control
    result = c.op('select', [c.cmp('eq', 'c_op', c.const(0)), 'c_state', c.const(0)])
    w = write
    low_bits = w.op('bit.and', ['w_payload', w.const(65535, 'i64')], 'i64')
    bits = w.op('int.cast', [low_bits], attrs={'mode': 'checked'})
    which = w.cmp('eq', 'w_address', w.const(0))
    results = []
    for index, s in enumerate((slot0, slot1)):
        old, new = 's%d_state' % index, 's%d_bits' % index
        if index:
            new = s.op('int.shl.checked', [new, s.const(16)])
        retained = s.op('bit.and', [old, s.const(REJECT ^ (65535 << (16*index)))])
        merged = s.op('bit.or', [retained, new])
        results.append(s.op('bit.or', [merged, s.const(1 << (32+index))]))
    failure = reject.const(REJECT)
    blocks = [
        block('entry', [state, op, address, payload], e, branch(decision, 'admitted',
            [state, op, address, payload], 'reject', [])),
        block('admitted', ['a_state','a_op','a_address','a_payload'], a,
            branch(is_write, 'write', ['a_state','a_address','a_payload'], 'control', ['a_state','a_op'])),
        block('control', ['c_state','c_op'], c, dict(op='ret', values=[result])),
        block('write', ['w_state','w_address','w_payload'], w,
            branch(which, 'slot0', ['w_state',bits], 'slot1', ['w_state',bits])),
        block('slot0', ['s0_state','s0_bits'], slot0, dict(op='ret', values=[results[0]])),
        block('slot1', ['s1_state','s1_bits'], slot1, dict(op='ret', values=[results[1]])),
        block('reject', [], reject, dict(op='ret', values=[failure]))]
    function = dict(name=SYMBOL, params=params([state,op,address,payload]), returns=['u64'],
                    effects=['trap'], entry='entry', blocks=blocks)
    return dict(schema='hepta.hia.program.v8', module='native_memory_hold_q12', functions=[function])
