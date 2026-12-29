"""Small deterministic HIA spelling helper; it performs no numeric evaluation."""
import json


class Assembly:
    def __init__(self):
        self.lines = ['hia-asm.v1 hepta.hia.program.v9 hcsn_event_smoke_q40_wide_rms_v2']
        self.serial = 0

    def function(self, name, fields, result='i64', effects='read,write,trap'):
        args = ','.join(f'{key}:{typ}' for key, typ in fields)
        self.lines.append(f'fn {name}({args}) -> ({result}) effects({effects}) entry(entry)')
        return self.block('entry', fields, original=True)

    def block(self, name, fields, original=False):
        values = {key: key if original else f'{name}_{key}' for key, _ in fields}
        args = ','.join(f'{values[key]}:{typ}' for key, typ in fields)
        self.lines.append(f'block {name}({args})')
        return values

    def op(self, typ, opcode, *args, attrs=None):
        self.serial += 1
        out = f'v{self.serial}' if typ else '_'
        suffix = ' ' + json.dumps(attrs, separators=(',', ':')) if attrs else ''
        decl = f'{out}:{typ}' if typ else out
        self.lines.append(f'  {decl} = {opcode}({",".join(args)}){suffix}')
        return out

    def c(self, value, typ='i64'):
        return self.op(typ, 'const', attrs={'value': value})

    def call(self, name, *args, typ='i64'):
        return self.op(typ, 'call', *args, attrs={'function': name})

    def all(self, conditions):
        out = conditions[0]
        for value in conditions[1:]:
            out = self.op('bool', 'bool.and', out, value)
        return out

    def jump(self, target, args):
        self.lines.append(f'  jump {target}({",".join(args)})')

    def branch(self, cond, yes, yes_args, no, no_args=()):
        self.lines.append(f'  branch {cond} {yes}({",".join(yes_args)}) {no}({",".join(no_args)})')

    def ret(self, *values):
        self.lines.append(f'  ret({",".join(values)})')

    def end(self, *values):
        self.ret(*values)
        self.lines.append('end')

    def math(self, op, x, y):
        return self.op('i64', 'int.' + op + '.checked', x, y)

    def add(self, x, y): return self.math('add', x, y)
    def sub(self, x, y): return self.math('sub', x, y)
    def mul(self, x, y): return self.math('mul', x, y)
    def div(self, x, y): return self.math('div', x, y)
    def mod(self, x, y): return self.math('rem', x, y)
    def neg(self, x): return self.op('i64', 'int.neg.checked', x)
    def cmp(self, op, x, y): return self.op('bool', 'compare.' + op, x, y)
    def select(self, c, x, y): return self.op('i64', 'select', c, x, y)
    def xor(self, x, y):
        return self.op('bool','bool.or',self.op('bool','bool.and',x,self.op('bool','bool.not',y)),self.op('bool','bool.and',self.op('bool','bool.not',x),y))

    def qm(self, x, y): return self.call('qmul', x, y)
    def qd(self, x, y): return self.call('qdiv', x, y)
    def abs(self, x): return self.select(self.cmp('lt', x, self.c(0)), self.neg(x), x)

    def load(self, buf, index, mutable=False):
        at = self.op('usize', 'int.cast', self.mul(index, self.c(8)), attrs={'mode': 'checked'})
        raw = self.op('u64', 'buffer.load.u64.le', buf, at)
        return self.op('i64', 'int.cast', raw, attrs={'mode': 'wrap'})

    def store(self, buf, index, value):
        at = self.op('usize', 'int.cast', self.mul(index, self.c(8)), attrs={'mode': 'checked'})
        raw = self.op('u64', 'int.cast', value, attrs={'mode': 'wrap'})
        self.op(None, 'buffer.store.u64.le', buf, at, raw)

    def guard(self, cond, fields, values, label):
        self.branch(cond, label, [values[k] for k, _ in fields], 'invalid')
        return self.block(label, fields)
