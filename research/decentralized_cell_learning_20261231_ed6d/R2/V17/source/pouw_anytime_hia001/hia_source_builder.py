"""Mechanical HIA source authoring; no compiler or dataset evaluation."""
import json

class Function:
    def __init__(self, name, fields, returns, effects):
        self.counter = 0
        self.block_counter = 0
        self.values = {}
        params = []
        for logical, typ in fields:
            actual = self.fresh()
            self.values[logical] = (actual, typ)
            params.append({'name': actual, 'type': typ})
        self.current = {'id': 'b0', 'params': params, 'ops': []}
        self.document = {'name': name, 'params': params, 'returns': list(returns),
                         'effects': list(effects), 'entry': 'b0', 'blocks': [self.current]}

    def fresh(self):
        name = 'v' + str(self.counter)
        self.counter += 1
        return name

    def get(self, name):
        return self.values[name][0]

    def put(self, name, actual, typ='i64'):
        self.values[name] = (actual, typ)
        return actual

    def op(self, opcode, arguments=(), typ='i64', attrs=None):
        types = () if typ is None else (typ,) if isinstance(typ, str) else typ
        output = [{'name': self.fresh(), 'type': t} for t in types]
        self.current['ops'].append({'op': opcode, 'args': list(arguments), 'out': output, 'attrs': attrs or {}})
        names = tuple(v['name'] for v in output)
        return names[0] if len(names) == 1 else names

    def const(self, value, typ='i64'):
        return self.op('const', (), typ, {'value': value})

    def calc(self, operator, left, right):
        return self.op('int.' + operator + '.checked', (left, right))

    def cmp(self, operator, left, right):
        return self.op('compare.' + operator, (left, right), 'bool')

    def all(self, values):
        values = list(values)
        result = values[0]
        for value in values[1:]:
            result = self.op('bool.and', (result, value), 'bool')
        return result

    def in_range(self, actual, minimum, maximum):
        return self.all((self.cmp('ge', actual, self.const(minimum)), self.cmp('le', actual, self.const(maximum))))

    def finish(self, results):
        self.current['term'] = {'op': 'ret', 'values': list(results)}

    def guard(self, condition, status, keep=None, count=8, typ='i64'):
        keep = list(self.values) if keep is None else list(keep)
        self.block_counter += 1
        next_id, reject_id = 'b' + str(self.block_counter), 'reject_' + str(status)
        old, previous = self.current, dict(self.values)
        self.current = {'id': reject_id, 'params': [], 'ops': []}
        code = self.const(status, typ)
        if count > 1:
            zero = self.const(0, typ)
            self.finish((code,) + (zero,) * (count - 1))
        else:
            self.finish((code,))
        self.document['blocks'].append(self.current)
        params, self.values = [], {}
        for key in keep:
            kind, actual = previous[key][1], self.fresh()
            self.values[key] = (actual, kind)
            params.append({'name': actual, 'type': kind})
        self.current = {'id': next_id, 'params': params, 'ops': []}
        self.document['blocks'].append(self.current)
        old['term'] = {'op': 'branch', 'cond': condition,
                       'then': {'target': next_id, 'args': [previous[k][0] for k in keep]},
                       'else': {'target': reject_id, 'args': []}}

def render(document):
    params = lambda values: ','.join(v['name'] + ':' + v['type'] for v in values)
    lines = ['hia-asm.v1 ' + document['schema'] + ' ' + document['module']]
    for fn in document['functions']:
        lines.append('fn ' + fn['name'] + '(' + params(fn['params']) + ') -> (' +
                     ','.join(fn['returns']) + ') effects(' + ','.join(fn['effects']) + ') entry(' + fn['entry'] + ')')
        for block in fn['blocks']:
            lines.append('block ' + block['id'] + '(' + params(block['params']) + ')')
            for op in block['ops']:
                line = '  ' + (params(op['out']) or '_') + ' = ' + op['op'] + '(' + ','.join(op['args']) + ')'
                if op['attrs']:
                    line += ' ' + json.dumps(op['attrs'], separators=(',', ':'), sort_keys=True)
                lines.append(line)
            term = block['term']
            if term['op'] == 'ret':
                lines.append('  ret(' + ','.join(term['values']) + ')')
            elif term['op'] == 'branch':
                arm = lambda key: term[key]['target'] + '(' + ','.join(term[key]['args']) + ')'
                lines.append('  branch ' + term['cond'] + ' ' + arm('then') + ' ' + arm('else'))
            else:
                raise ValueError('authoring only emits return and branch')
        lines.append('end')
    return '\n'.join(lines) + '\n'
