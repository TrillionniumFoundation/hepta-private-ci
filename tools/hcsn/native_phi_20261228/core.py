"""Native integer enclosures of phi1(-x) and exponential divided differences."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('hcsn_exp_bounds', Path(__file__).parent.parent/'native_exp_20261228/core.py')
EXP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXP)
Q, INPUT_Q, MAX_WORD = EXP.Q, EXP.INPUT_Q, EXP.MAX_WORD
PHI_SYMBOL = 'hcsn_phi1_neg_q24_bounds_q30'
SYMBOL = 'hcsn_exp_divdiff_q24_bounds_q30'
WIDTHS = {EXP.SYMBOL: 191, PHI_SYMBOL: 102, SYMBOL: 294}


def phi_oracle(word):
    if type(word) is not int or not 0 <= word <= MAX_WORD:
        raise ValueError('integer input must represent x in [0,16]')
    def polynomial(degree, offset):
        lower = upper = Q
        for k in range(degree, 0, -1):
            denominator = (k+offset)*Q
            lower, upper = (Q-(word*upper+denominator-1)//denominator,
                            Q-word*lower//denominator)
        return lower, upper
    el, eu = polynomial(7, 0)[0], polynomial(8, 0)[1]
    pl, pu = polynomial(7, 1)[0], polynomial(8, 1)[1]
    for _ in range(6):
        pl, pu = pl*(Q+el)//(2*Q), (pu*(Q+eu)+2*Q-1)//(2*Q)
        el, eu = el*el//Q, (eu*eu+Q-1)//Q
    return pl, pu


def oracle(a, b):
    if any(type(x) is not int or not 0 <= x <= MAX_WORD for x in (a, b)):
        raise ValueError('both integer inputs must represent rates in [0,16]')
    lower, upper = sorted((a, b))
    el, eu = EXP.oracle(lower)
    pl, pu = phi_oracle(upper-lower)
    return el*pl//Q, (eu*pu+Q-1)//Q


class Operations:
    def __init__(self, prefix='v'):
        self.ops, self.constants = [], {}
        self.prefix = prefix

    def op(self, opcode, args, *, kind='u64', attrs=None):
        name = self.prefix+str(len(self.ops))
        self.ops.append(dict(op=opcode, args=args, out=[dict(name=name, type=kind)],
                             attrs={} if attrs is None else attrs))
        return name

    def constant(self, value):
        if value not in self.constants:
            self.constants[value] = self.op('const', [], attrs={'value': value})
        return self.constants[value]

    def polynomial(self, word, degree, offset):
        lower = upper = self.constant(Q)
        for k in range(degree, 0, -1):
            denominator = (k+offset)*Q
            low = self.op('int.mul.checked', [word, lower])
            high = self.op('int.mul.checked', [word, upper])
            ceiling = self.op('int.add.checked', [high, self.constant(denominator-1)])
            lower = self.op('int.sub.checked', [self.constant(Q),
                self.op('int.div.checked', [ceiling, self.constant(denominator)])])
            upper = self.op('int.sub.checked', [self.constant(Q),
                self.op('int.div.checked', [low, self.constant(denominator)])])
        return lower, upper

    def product(self, left, right, denominator=Q):
        low = self.op('int.mul.checked', [left[0], right[0]])
        high = self.op('int.mul.checked', [left[1], right[1]])
        ceiling = self.op('int.add.checked', [high, self.constant(denominator-1)])
        return (self.op('int.div.checked', [low, self.constant(denominator)]),
                self.op('int.div.checked', [ceiling, self.constant(denominator)]))

    def pack(self, bounds):
        shifted = self.op('int.shl.checked', [bounds[0], self.constant(32)])
        return self.op('bit.or', [shifted, bounds[1]])

    def unpack(self, packed):
        return (self.op('int.shr.checked', [packed, self.constant(32)]),
                self.op('bit.and', [packed, self.constant((1 << 32)-1)]))


def document():
    doc = EXP.document()
    doc['module'] = 'hcsn_stable_phi_and_divided_difference_q30'
    phi = Operations()
    phi.op('int.sub.checked', [phi.constant(MAX_WORD), 'word'])
    exponential = phi.polynomial('word', 7, 0)[0], phi.polynomial('word', 8, 0)[1]
    bounds = phi.polynomial('word', 7, 1)[0], phi.polynomial('word', 8, 1)[1]
    for _ in range(6):
        factor = tuple(phi.op('int.add.checked', [phi.constant(Q), x]) for x in exponential)
        bounds = phi.product(bounds, factor, 2*Q)
        exponential = phi.product(exponential, exponential)
    packed = phi.pack(bounds)
    params = [dict(name='word', type='u64')]
    doc['functions'].append(dict(name=PHI_SYMBOL, params=params, returns=['u64'], effects=['trap'],
        entry='entry', blocks=[dict(id='entry', params=params, ops=phi.ops,
                                   term=dict(op='ret', values=[packed]))]))
    entry, body = Operations('entry_v'), Operations('ordered_v')
    for name in ('a', 'b'):
        entry.op('int.sub.checked', [entry.constant(MAX_WORD), name])
    ordered = entry.op('compare.le', ['a', 'b'], kind='bool')
    difference = body.op('int.sub.checked', ['maximum', 'minimum'])
    exp_result = body.op('call', ['minimum'], attrs={'function': EXP.SYMBOL})
    phi_result = body.op('call', [difference], attrs={'function': PHI_SYMBOL})
    packed = body.pack(body.product(body.unpack(exp_result), body.unpack(phi_result)))
    params = [dict(name=name, type='u64') for name in ('a', 'b')]
    doc['functions'].append(dict(name=SYMBOL, params=params, returns=['u64'], effects=['trap'],
        entry='entry', blocks=[
            dict(id='entry', params=params, ops=entry.ops, term=dict(op='branch', cond=ordered,
                 then=dict(target='ordered', args=['a', 'b']),
                 **{'else': dict(target='ordered', args=['b', 'a'])})),
            dict(id='ordered', params=[dict(name=name, type='u64') for name in ('minimum', 'maximum')],
                 ops=body.ops, term=dict(op='ret', values=[packed]))]))
    return doc
