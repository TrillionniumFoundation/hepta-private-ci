"""Author the independent v7 HIA settlement and caller-ACK machine.

The exact v1 generator/source are retained as a behavioral reference. This
successor adds a delivery ACK before another operation can be admitted and
fences late cancellation without erasing an already known COMMIT.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUEST_MAGIC = int.from_bytes(b'HIASTX07', 'little')
STATE_MAGIC = int.from_bytes(b'HIASTS07', 'little')
REPLY_MAGIC = int.from_bytes(b'HIASTR07', 'little')
MAX = (1 << 64) - 1
S = dict(magic=0, version=1, phase=2, action=3, serial=4, operation=5,
         owner0=6, owner1=7, connection0=8, connection1=9, access=10,
         fenced=11, closing=12, abandoned=13, outcome=14, error_code=15,
         cleanup_code=16, begin_mode=17, closed=18, delivery_acked=19,
         error_kind=20, cleanup_kind=21, ready=22, detach_outcome=23,
         close_kind=24, close_code=25)


class Fn:
    def __init__(self, name, types, result='u64', effects=True):
        self.name, self.types, self.result = name, tuple(types), result
        self.lines, self.next = [], 0
        args = [f'a{i}' for i in range(len(types))]
        params = ','.join(f'{a}:{t}' for a, t in zip(args, types))
        mask = 'read,write,trap' if effects else ''
        self.lines.append(f'fn {name}({params}) -> ({result}) effects({mask}) entry(entry)')
        self.block('entry', names=args)

    def block(self, label, types=None, names=None):
        types = self.types if types is None else tuple(types)
        names = names or [f'{label}_{i}' for i in range(len(types))]
        self.args = tuple(names)
        self.lines.append(f'block {label}(' + ','.join(f'{n}:{t}' for n, t in zip(names, types)) + ')')
        return self.args

    def op(self, typ, name, *args, attrs=None):
        out = f'v{self.next}'
        self.next += 1
        suffix = '' if attrs is None else ' ' + json.dumps(attrs, separators=(',', ':'))
        self.lines.append(f'  {out}:{typ} = {name}(' + ','.join(args) + ')' + suffix)
        return out

    def c(self, value, typ='u64'):
        return self.op(typ, 'const', attrs={'value': value})

    def val(self, value, typ='u64'):
        return self.c(value, typ) if type(value) in (int, bool) else value

    def load(self, buffer, word):
        return self.op('u64', 'buffer.load.u64.le', buffer, self.c(word * 8, 'usize'))

    def store(self, buffer, word, value):
        value = self.val(value)
        offset = self.c(word * 8, 'usize')
        self.lines.append(f'  _ = buffer.store.u64.le({buffer},{offset},{value})')

    def get(self, state, name):
        return self.load(state, S[name])

    def put(self, state, name, value):
        self.store(state, S[name], value)

    def eq(self, left, right):
        return self.op('bool', 'compare.eq', self.val(left), self.val(right))

    def cmp(self, kind, left, right):
        return self.op('bool', 'compare.' + kind, self.val(left), self.val(right))

    def all(self, *values):
        if not values:
            return self.c(True, 'bool')
        value = values[0]
        for other in values[1:]:
            value = self.op('bool', 'bool.and', value, other)
        return value

    def any(self, *values):
        value = values[0]
        for other in values[1:]:
            value = self.op('bool', 'bool.or', value, other)
        return value

    def call(self, name, *args, typ='u64'):
        return self.op(typ, 'call', *args, attrs={'function': name})

    def branch(self, cond, yes, no, yes_args=None, no_args=None):
        yes_args = self.args if yes_args is None else yes_args
        no_args = self.args if no_args is None else no_args
        self.lines.append(f'  branch {cond} {yes}(' + ','.join(yes_args) + ') ' + no + '(' + ','.join(no_args) + ')')

    def jump(self, label, args=None):
        args = self.args if args is None else args
        self.lines.append(f'  jump {label}(' + ','.join(args) + ')')

    def ret(self, value):
        self.lines.append(f'  ret({self.val(value, self.result)})')

    def finish(self):
        return '\n'.join(self.lines + ['end']) + '\n'


def program():
    functions = []
    f = Fn('f0', ['readbuf', 'mutbuf', 'mutbuf'], 'u32')
    request, output, state = f.args
    exact = f.all(f.eq(f.op('usize', 'buffer.len', request), f.c(128, 'usize')),
                  f.eq(f.op('usize', 'buffer.len', state), f.c(208, 'usize')))
    f.branch(exact, 'capacity', 'invalid', no_args=())
    request, output, state = f.block('capacity')
    enough = f.cmp('ge', f.op('usize', 'buffer.len', output), f.c(152, 'usize'))
    f.branch(enough, 'frame', 'short', no_args=())
    request, output, state = f.block('frame')
    valid = [f.eq(f.load(request, 0), REQUEST_MAGIC), f.eq(f.load(request, 1), 7),
             f.cmp('le', f.load(request, 2), 7)]
    valid.extend(f.eq(f.load(request, i), 0) for i in range(12, 16))
    f.branch(f.all(*valid), 'choose_init', 'invalid', no_args=())
    request, output, state = f.block('choose_init')
    f.branch(f.eq(f.load(request, 2), 0), 'init_check', 'state_check')
    request, output, state = f.block('init_check')
    valid = [f.call('zero_state', state, typ='bool'), f.cmp('le', f.load(request, 11), 1)]
    valid.extend(f.eq(f.load(request, i), 0) for i in (7, 8, 9, 10))
    valid.extend(f.cmp('ne', f.op('u64', 'bit.or', f.load(request, a), f.load(request, a + 1)), 0)
                 for a in (3, 5))
    f.branch(f.all(*valid), 'init', 'invalid', no_args=())
    request, output, state = f.block('init')
    f.put(state, 'magic', STATE_MAGIC)
    f.put(state, 'version', 7)
    f.put(state, 'delivery_acked', 1)
    for field, pos in [('owner0', 3), ('owner1', 4), ('connection0', 5), ('connection1', 6), ('access', 11)]:
        f.put(state, field, f.load(request, pos))
    f.ret(f.call('reply', output, state, f.c(0), typ='u32'))
    request, output, state = f.block('state_check')
    valid = [f.call('valid_state', state, typ='bool')]
    valid.extend(f.eq(f.get(state, field), f.load(request, pos))
                 for field, pos in [('owner0', 3), ('owner1', 4), ('connection0', 5), ('connection1', 6)])
    f.branch(f.all(*valid), 'dispatch_begin', 'invalid', no_args=())
    request, output, state = f.block('dispatch_begin')
    f.branch(f.eq(f.load(request, 2), 1), 'begin_check', 'continuation_check')
    request, output, state = f.block('begin_check')
    valid = f.all(f.eq(f.load(request, 8), f.get(state, 'serial')),
                  f.eq(f.load(request, 9), 0), f.eq(f.load(request, 10), 0),
                  f.cmp('le', f.load(request, 11), 1),
                  f.cmp('gt', f.load(request, 7), f.get(state, 'operation')))
    f.branch(valid, 'begin_admission', 'invalid', no_args=())
    request, output, state = f.block('begin_admission')
    valid = f.all(f.eq(f.get(state, 'phase'), 0), f.eq(f.get(state, 'access'), 1),
                  f.eq(f.get(state, 'fenced'), 0), f.eq(f.get(state, 'closing'), 0),
                  f.eq(f.get(state, 'delivery_acked'), 1),
                  f.cmp('le', f.get(state, 'serial'), MAX - 8))
    f.branch(valid, 'begin', 'denied', no_args=())
    request, output, state = f.block('begin')
    f.put(state, 'operation', f.load(request, 7))
    f.put(state, 'begin_mode', f.load(request, 11))
    for name in ('abandoned', 'outcome', 'error_code', 'cleanup_code', 'error_kind', 'cleanup_kind', 'ready', 'detach_outcome', 'close_kind', 'close_code', 'delivery_acked'):
        f.put(state, name, 0)
    action = f.op('u64', 'int.add.wrap', f.load(request, 11), f.c(1))
    issue = f.call('effect', state, f.c(1), action)
    f.ret(f.call('reply', output, state, issue, typ='u32'))
    request, output, state = f.block('continuation_check')
    valid = f.all(f.eq(f.load(request, 7), f.get(state, 'operation')),
                  f.eq(f.load(request, 8), f.get(state, 'serial')))
    f.branch(valid, 'dispatch_ack', 'invalid', no_args=())
    request, output, state = f.block('dispatch_ack')
    f.branch(f.eq(f.load(request, 2), 2), 'ack_check', 'control_check')
    request, output, state = f.block('ack_check')
    phase, result, aux = f.get(state, 'phase'), f.load(request, 9), f.load(request, 11)
    success = f.eq(result, 0)
    settled = f.any(f.eq(phase, 3), f.eq(phase, 4), f.eq(phase, 5))
    expected_aux = f.op('u64', 'select', settled, f.c(0), f.c(1))
    success_valid = f.all(f.eq(f.load(request, 10), 0), f.eq(aux, expected_aux))
    valid = f.all(f.cmp('ge', phase, 1), f.cmp('le', phase, 5), f.cmp('le', result, 3),
                  f.cmp('le', aux, 1), f.any(f.op('bool', 'bool.not', success), success_valid),
                  f.any(f.cmp('ne', result, 2),
                        f.all(f.eq(phase, 1), f.eq(aux, 0), f.eq(f.load(request, 10), 0))))
    f.branch(valid, 'ack_dispatch1', 'invalid', no_args=())
    for phase, name in [(1, 'ack_begin'), (2, 'ack_body'), (3, 'ack_commit'), (4, 'ack_rollback'), (5, 'ack_close')]:
        request, output, state = f.block('ack_dispatch' + str(phase))
        if phase == 5:
            f.jump('ack_run5')
        else:
            f.branch(f.eq(f.get(state, 'phase'), phase), 'ack_run' + str(phase), 'ack_dispatch' + str(phase + 1))
        request, output, state = f.block('ack_run' + str(phase))
        issue = f.call(name, request, state)
        f.ret(f.call('reply', output, state, issue, typ='u32'))
    request, output, state = f.block('control_check')
    f.branch(f.all(*(f.eq(f.load(request, i), 0) for i in (9, 10, 11))), 'control_dispatch3', 'invalid', no_args=())
    for event, name in [(3, 'cancel'), (4, 'close'), (5, 'unknown'), (6, 'observe'), (7, 'acknowledge')]:
        request, output, state = f.block('control_dispatch' + str(event))
        if event == 7:
            f.jump('acknowledge')
        else:
            f.branch(f.eq(f.load(request, 2), event), name, 'control_dispatch' + str(event + 1))
    request, output, state = f.block('cancel')
    f.call('detach', state, f.c(4))
    f.ret(f.call('reply', output, state, f.c(0), typ='u32'))
    request, output, state = f.block('unknown')
    f.call('detach', state, f.c(5))
    f.ret(f.call('reply', output, state, f.c(0), typ='u32'))
    request, output, state = f.block('close')
    issue = f.call('close_request', state)
    f.ret(f.call('reply', output, state, issue, typ='u32'))
    request, output, state = f.block('observe')
    f.ret(f.call('reply', output, state, f.c(0), typ='u32'))
    request, output, state = f.block('acknowledge')
    completed = f.all(f.any(f.eq(f.get(state, 'phase'), 0),
                           f.eq(f.get(state, 'phase'), 5),
                           f.eq(f.get(state, 'phase'), 6)),
                      f.eq(f.get(state, 'ready'), 1),
                      f.eq(f.get(state, 'delivery_acked'), 0))
    f.branch(completed, 'acknowledge_done', 'denied', no_args=())
    request, output, state = f.block('acknowledge_done')
    f.put(state, 'delivery_acked', 1)
    f.ret(f.call('reply', output, state, f.c(0), typ='u32'))
    for name, code in [('invalid', (1 << 32) - 1), ('short', (1 << 32) - 2), ('denied', (1 << 32) - 3)]:
        f.block(name, types=())
        f.ret(code)
    functions.append(f.finish())

    f = Fn('zero_state', ['mutbuf'], 'bool')
    state, = f.args
    f.jump('loop', (state, f.c(0)))
    state, index = f.block('loop', ['mutbuf', 'u64'])
    f.branch(f.cmp('lt', index, 26), 'word', 'yes', yes_args=(state, index), no_args=())
    state, index = f.block('word', ['mutbuf', 'u64'])
    offset = f.op('usize', 'int.cast', f.op('u64', 'int.mul.wrap', index, f.c(8)), attrs={'mode': 'wrap'})
    value = f.op('u64', 'buffer.load.u64.le', state, offset)
    f.branch(f.eq(value, 0), 'next', 'no', yes_args=(state, index), no_args=())
    state, index = f.block('next', ['mutbuf', 'u64'])
    f.jump('loop', (state, f.op('u64', 'int.add.wrap', index, f.c(1))))
    f.block('yes', types=()); f.ret(True)
    f.block('no', types=()); f.ret(False)
    functions.append(f.finish())

    f = Fn('valid_state', ['mutbuf'], 'bool')
    state, = f.args
    phase, action = f.get(state, 'phase'), f.get(state, 'action')
    idle = f.any(f.eq(phase, 0), f.eq(phase, 6))
    begin = f.eq(phase, 1)
    other = f.all(f.cmp('ge', phase, 2), f.cmp('le', phase, 5),
                  f.eq(action, f.op('u64', 'int.add.wrap', phase, f.c(1))))
    shape = f.any(f.all(idle, f.eq(action, 0)), f.all(begin, f.any(f.eq(action, 1), f.eq(action, 2))), other)
    valid = [f.eq(f.get(state, 'magic'), STATE_MAGIC), f.eq(f.get(state, 'version'), 7), shape,
             f.cmp('le', f.get(state, 'delivery_acked'), 1), f.cmp('le', f.get(state, 'outcome'), 7),
             f.cmp('le', f.get(state, 'error_kind'), 3), f.cmp('le', f.get(state, 'cleanup_kind'), 3),
             f.cmp('le', f.get(state, 'close_kind'), 3)]
    valid.extend(f.cmp('le', f.get(state, name), 1) for name in
                 ('access', 'fenced', 'closing', 'abandoned', 'closed', 'ready', 'begin_mode'))
    valid.append(f.eq(f.get(state, 'closed'), f.op('u64', 'select', f.eq(phase, 6), f.c(1), f.c(0))))
    f.ret(f.all(*valid))
    functions.append(f.finish())

    f = Fn('effect', ['mutbuf', 'u64', 'u64'])
    state, phase, action = f.args
    f.put(state, 'phase', phase); f.put(state, 'action', action)
    f.put(state, 'serial', f.op('u64', 'int.add.checked', f.get(state, 'serial'), f.c(1)))
    f.ret(1)
    functions.append(f.finish())

    f = Fn('finish', ['mutbuf'])
    state, = f.args
    f.put(state, 'phase', 0); f.put(state, 'action', 0); f.put(state, 'ready', 1)
    f.branch(f.eq(f.get(state, 'closing'), 1), 'close', 'done')
    state, = f.block('close'); f.ret(f.call('effect', state, f.c(5), f.c(6)))
    state, = f.block('done'); f.ret(0)
    functions.append(f.finish())

    f = Fn('ack_begin', ['readbuf', 'mutbuf'])
    request, state = f.args
    f.branch(f.eq(f.load(request, 9), 0), 'acquired', 'error')
    request, state = f.block('acquired')
    f.branch(f.eq(f.get(state, 'abandoned'), 1), 'rollback', 'body')
    request, state = f.block('rollback')
    f.put(state, 'outcome', f.get(state, 'detach_outcome'))
    f.ret(f.call('effect', state, f.c(4), f.c(5)))
    request, state = f.block('body'); f.ret(f.call('effect', state, f.c(2), f.c(3)))
    request, state = f.block('error')
    f.put(state, 'error_kind', f.load(request, 9)); f.put(state, 'error_code', f.load(request, 10))
    known = f.any(f.eq(f.load(request, 9), 2),
                  f.all(f.eq(f.load(request, 9), 1), f.eq(f.load(request, 10), 5), f.eq(f.load(request, 11), 0)))
    f.branch(known, 'refused', 'unknown')
    request, state = f.block('refused')
    f.put(state, 'outcome', 3); f.ret(f.call('finish', state))
    request, state = f.block('unknown')
    f.put(state, 'outcome', 5); f.put(state, 'fenced', 1)
    f.branch(f.eq(f.load(request, 11), 1), 'cleanup', 'failed')
    request, state = f.block('cleanup'); f.ret(f.call('effect', state, f.c(4), f.c(5)))
    request, state = f.block('failed'); f.ret(f.call('finish', state))
    functions.append(f.finish())

    f = Fn('ack_body', ['readbuf', 'mutbuf'])
    request, state = f.args
    f.branch(f.eq(f.load(request, 9), 0), 'success', 'error')
    request, state = f.block('success')
    f.branch(f.eq(f.get(state, 'abandoned'), 0), 'commit', 'cancelled')
    request, state = f.block('commit'); f.ret(f.call('effect', state, f.c(3), f.c(4)))
    request, state = f.block('cancelled')
    f.put(state, 'outcome', f.get(state, 'detach_outcome')); f.ret(f.call('effect', state, f.c(4), f.c(5)))
    request, state = f.block('error')
    f.put(state, 'error_kind', f.load(request, 9)); f.put(state, 'error_code', f.load(request, 10))
    f.put(state, 'outcome', 2); f.ret(f.call('effect', state, f.c(4), f.c(5)))
    functions.append(f.finish())

    f = Fn('ack_commit', ['readbuf', 'mutbuf'])
    request, state = f.args
    f.branch(f.eq(f.load(request, 9), 0), 'success', 'error')
    request, state = f.block('success')
    f.put(state, 'outcome', 1); f.ret(f.call('finish', state))
    request, state = f.block('error')
    f.put(state, 'error_kind', f.load(request, 9)); f.put(state, 'error_code', f.load(request, 10))
    f.put(state, 'fenced', 1); f.put(state, 'outcome', 5)
    f.branch(f.eq(f.load(request, 11), 1), 'rollback', 'finished')
    request, state = f.block('rollback'); f.ret(f.call('effect', state, f.c(4), f.c(5)))
    request, state = f.block('finished'); f.ret(f.call('finish', state))
    functions.append(f.finish())

    f = Fn('ack_rollback', ['readbuf', 'mutbuf'])
    request, state = f.args
    f.branch(f.eq(f.load(request, 9), 0), 'success', 'error')
    request, state = f.block('success'); f.ret(f.call('finish', state))
    request, state = f.block('error')
    f.put(state, 'cleanup_kind', f.load(request, 9)); f.put(state, 'cleanup_code', f.load(request, 10))
    f.put(state, 'fenced', 1); f.put(state, 'closing', 1); f.put(state, 'outcome', 5)
    f.ret(f.call('effect', state, f.c(5), f.c(6)))
    functions.append(f.finish())

    f = Fn('ack_close', ['readbuf', 'mutbuf'])
    request, state = f.args
    f.branch(f.eq(f.load(request, 9), 0), 'success', 'error')
    request, state = f.block('success')
    f.put(state, 'phase', 6); f.put(state, 'action', 0); f.put(state, 'closed', 1)
    f.put(state, 'ready', 1)
    outcome = f.get(state, 'outcome')
    f.put(state, 'outcome', f.op('u64', 'select', f.eq(outcome, 0), f.c(7), outcome))
    f.ret(0)
    request, state = f.block('error')
    f.put(state, 'close_kind', f.load(request, 9)); f.put(state, 'close_code', f.load(request, 10))
    f.put(state, 'fenced', 1)
    # A resource-close failure cannot erase an already acknowledged transaction.
    # Phase remains CLOSE, so the resource itself is still unacknowledged.
    f.branch(f.eq(f.get(state, 'ready'), 1), 'retained_result', 'unsettled')
    request, state = f.block('retained_result'); f.ret(0)
    request, state = f.block('unsettled')
    f.put(state, 'outcome', 5); f.ret(0)
    functions.append(f.finish())

    f = Fn('detach', ['mutbuf', 'u64'])
    state, outcome = f.args
    f.branch(f.all(f.cmp('ge', f.get(state, 'phase'), 1), f.cmp('le', f.get(state, 'phase'), 5)), 'pending', 'idle')
    state, outcome = f.block('pending')
    f.put(state, 'fenced', 1); f.put(state, 'abandoned', 1); f.put(state, 'detach_outcome', outcome)
    f.ret(0)
    state, outcome = f.block('idle')
    # A completed transaction is still owned until the real recipient ACK.
    # Late cancellation fences admission but preserves its known outcome.
    pending_delivery = f.all(f.eq(f.get(state, 'phase'), 0),
                             f.eq(f.get(state, 'ready'), 1),
                             f.eq(f.get(state, 'delivery_acked'), 0))
    f.branch(pending_delivery, 'late', 'done')
    state, outcome = f.block('late')
    f.put(state, 'fenced', 1); f.put(state, 'abandoned', 1)
    f.put(state, 'detach_outcome', outcome)
    f.ret(0)
    state, outcome = f.block('done'); f.ret(0)
    functions.append(f.finish())

    f = Fn('close_request', ['mutbuf'])
    state, = f.args
    f.put(state, 'closing', 1)
    f.branch(f.eq(f.get(state, 'phase'), 0), 'idle', 'pending')
    state, = f.block('idle'); f.ret(f.call('effect', state, f.c(5), f.c(6)))
    state, = f.block('pending'); f.ret(0)
    functions.append(f.finish())

    f = Fn('reply', ['mutbuf', 'mutbuf', 'u64'], 'u32')
    output, state, issue = f.args
    fields = [REPLY_MAGIC, 7, 'phase', 'action', 'serial', 'operation', issue,
              'fenced', 'closing', 'abandoned', 'ready', 'outcome', 'error_kind',
              'error_code', 'cleanup_kind', 'cleanup_code', 'close_kind', 'close_code', 'delivery_acked']
    for i, value in enumerate(fields):
        if type(value) is str and value in S:
            value = f.get(state, value)
        f.store(output, i, value)
    f.ret(152)
    functions.append(f.finish())
    return ('hia-asm.v1 hepta.hia.program.v9 sqlite_owned_settlement_v7\n' + ''.join(functions)).encode()


def main():
    raw = program()
    (ROOT / 'sqlite_owned_settlement_v7.hepta').write_bytes(raw)
    manifest = {'schema': 'hepta.sqlite-owned-resource-policy.v7',
                'source': 'sqlite_owned_settlement_v7.hepta', 'bytes': len(raw),
                'sha256': hashlib.sha256(raw).hexdigest(), 'state_words': S,
                'production_writers_migrated': 0, 'compiler_pin_changed': False}
    (ROOT / 'source.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'state_words'}))


if __name__ == '__main__':
    main()
