"""Typed HIA Core for the frozen learned three-input affine threshold."""
import json
from pathlib import Path

SYMBOL = 'hmem_learned_gate_q24'
P = json.loads(Path(__file__).with_name('PARAMETERS.json').read_text())
S, W, B = P['input_scale'], P['integer_weights'], P['integer_bias']
REJECT = (1 << 64)-1


class Operations:
    def __init__(self, prefix):
        self.ops, self.constants, self.prefix = [], {}, prefix

    def op(self, opcode, args, kind='i64', attrs=None):
        name = self.prefix + str(len(self.ops))
        self.ops.append(dict(op=opcode, args=args, out=[dict(name=name,type=kind)],
                             attrs={} if attrs is None else attrs))
        return name

    def const(self, value, kind='i64'):
        key = kind, value
        if key not in self.constants:
            self.constants[key] = self.op('const', [], kind, {'value': value})
        return self.constants[key]

    def cmp(self, opcode, a, b):
        return self.op('compare.'+opcode, [a,b], 'bool')


def params(names):
    return [dict(name=name,type='i64') for name in names]


def document():
    e, d, r = Operations('e_'), Operations('d_'), Operations('r_')
    checks = []
    for name in ('q0','q1','q2'):
        checks += [e.cmp('ge',name,e.const(-S)), e.cmp('le',name,e.const(S))]
    valid = checks[0]
    for check in checks[1:]:
        valid = e.op('bool.and',[valid,check],'bool')
    terms = [d.op('int.mul.checked',[name,d.const(weight)])
             for name,weight in zip(('d0','d1','d2'),W)]
    total = d.op('int.add.checked',[terms[0],terms[1]])
    total = d.op('int.add.checked',[total,terms[2]])
    total = d.op('int.add.checked',[total,d.const(B*S)])
    result = d.op('select',[d.cmp('ge',total,d.const(0)),d.const(1,'u64'),d.const(0,'u64')],'u64')
    failure = r.const(REJECT,'u64')
    blocks = [
        dict(id='entry',params=params(['q0','q1','q2']),ops=e.ops,
             term=dict(op='branch',cond=valid,then=dict(target='dot',args=['q0','q1','q2']),
                       **{'else':dict(target='reject',args=[])})),
        dict(id='dot',params=params(['d0','d1','d2']),ops=d.ops,term=dict(op='ret',values=[result])),
        dict(id='reject',params=[],ops=r.ops,term=dict(op='ret',values=[failure]))]
    return dict(schema='hepta.hia.program.v8',module='native_memory_learned_gate_q24',
                functions=[dict(name=SYMBOL,params=params(['q0','q1','q2']),returns=['u64'],
                                effects=['trap'],entry='entry',blocks=blocks)])
