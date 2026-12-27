"""Actual callback arrivals, recorded frames and durable ACKs are separate."""
from dataclasses import is_dataclass, fields
from actor72_support import digest
from hn_contract import PAIRED_COUNTS, UNPAIRED_COUNTS, EXPECTED_CAPTURES


def inert(value):
    """Same ordered inert projection as the already qualified typed reader."""
    if is_dataclass(value) and not isinstance(value, type):
        return {'__retained_class__': type(value).__module__ + '.' + type(value).__qualname__,
                **{f.name: inert(getattr(value, f.name)) for f in fields(value)}}
    if type(value) is dict:
        return {inert(k): inert(v) for k, v in value.items()}
    if type(value) is tuple:
        return tuple(inert(x) for x in value)
    if type(value) is list:
        return [inert(x) for x in value]
    return value


class Recorder:
    def __init__(self, store):
        self.store, self.scope = store, 'admission'
        self.names, self.rows = [], []
        self.observed, self.recorded, self.pending = {}, {}, {}
        self.failed = False

    def retain(self, row):
        # Nothing may gate a completed return before its full original graph
        # has been offered to the sole qualified writer. Arrival survives a
        # failed append as an actual-but-not-recorded count.
        op, phase = row.get('operation'), row.get('phase')
        k = op + ':' + phase
        self.observed[k] = self.observed.get(k, 0) + 1
        envelope = {'scope': self.scope, 'record': row}
        name = 'hard_ndu_%06d' % (len(self.names) + 1)
        self.store.capture(name, envelope)
        self.names.append(name)
        self.recorded[k] = self.recorded.get(k, 0) + 1
        self.rows.append({'name': name, 'scope': self.scope, 'operation': op, 'phase': phase,
                          'id': row.get('id'), 'value_digest': digest(inert(envelope))})
        key = (self.scope, op)
        if op in PAIRED_COUNTS:
            if phase == 'request':
                if key in self.pending:
                    raise ValueError('No overlapping same-operation request in one scope')
                self.pending[key] = {'name': name, 'id': row.get('id')}
            elif phase in ('returned', 'exception'):
                old = self.pending.pop(key, None)
                if old is None or old['id'] != row.get('id'):
                    raise ValueError('Complete response must match the saved request')
                if phase == 'exception': self.failed = True
            else:
                raise ValueError('Exact request/returned/exception contract')
        elif op in ('native_failure_prefix', 'native_stderr') and phase == 'returned':
            self.failed = True
        elif op not in UNPAIRED_COUNTS or phase != 'returned':
            self.failed = True
            raise ValueError('Unexpected callback retained before refusal')
        if phase == 'request':
            self.store.gate()

    def record(self):
        durable = [n for n in self.names if self.store.capture_descriptor(n)['durable']]
        return {'observed_callbacks': dict(self.observed), 'recorded_callbacks': dict(self.recorded),
                'recorded_capture_names': list(self.names), 'durable_capture_names': durable,
                'recorded_count': len(self.names), 'durable_count': len(durable),
                'pending_calls': [{'scope': k[0], 'operation': k[1], **v} for k, v in self.pending.items()],
                'failed': self.failed, 'planned_is_not_actual': True}

    def check_complete(self):
        expected = {op + ':' + phase: n for op, n in PAIRED_COUNTS.items()
                    for phase in ('request', 'returned')}
        expected.update({op + ':returned': n for op, n in UNPAIRED_COUNTS.items()})
        if (self.observed != expected or self.recorded != expected or self.pending or self.failed
                or len(self.names) != EXPECTED_CAPTURES):
            raise ValueError('Complete frozen hard-NDU call/callback matrix')
        return expected

    def finish(self):
        self.store.flush('all_actual_hard_ndu_returns')
        self.store.event('hard_ndu_actual_counts', self.record())
        self.store.event('hard_ndu_complete_return_index', list(self.rows))
