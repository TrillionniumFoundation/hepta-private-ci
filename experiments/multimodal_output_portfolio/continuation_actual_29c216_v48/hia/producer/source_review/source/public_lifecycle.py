"""Owned public lease cleanup, without dependence on successful log writes.

Only this outer's actually returned capabilities are owned here. Ordinary
acquire still requires a durable request first. Cleanup uses the same Budget's
absolute closing deadline, makes at most one release attempt per capability,
and records every preservation error as a failure. No HIA or numeric imports.
"""


def error_value(stage, error):
    return {'stage': stage, 'type': type(error).__name__, 'message': str(error)}


class PublicLifecycle:
    def __init__(self, service, store):
        self.service = service
        self.store = store
        self.operations = []
        self.owned = []
        self.errors = []
        self.cleanup_started = False

    def _new(self, action, arguments):
        record = {'index': len(self.operations),
                  'request': {'action': action, 'arguments': arguments},
                  'return': None, 'error': None,
                  'call_attempted': False, 'return_observed': False,
                  'retention_errors': []}
        self.operations.append(record)
        return record

    def _save(self, record, phase, value, *, best_effort=False):
        try:
            self.store.obj('PUBLIC_%02d_%s.json' % (record['index'], phase), value)
        except BaseException as error:
            row = dict(error_value('retain_' + phase.lower(), error),
                       operation_index=record['index'])
            record['retention_errors'].append(row)
            self.errors.append(row)
            if not best_effort:
                raise

    def acquire(self, function, slot):
        if self.cleanup_started:
            raise RuntimeError('No acquisition after cleanup began')
        self.store.check()
        record = self._new('acquire_slot', {'target_slot': slot})
        phase = 'request_retention'
        try:
            self._save(record, 'REQUEST', record['request'])
            phase = 'public_call'
            self.store.budget.check()
            record['call_attempted'] = True
            actual = self.service.acquire_slot(slot)
            record['return'] = actual
            record['return_observed'] = True
            # Register the genuine return BEFORE any persistence or identity
            # check. Its exact original object is also retained in the op.
            self.owned.append({'function': function,
                               'acquisition_index': record['index'],
                               'lease': actual,
                               'release_operation_index': None})
            phase = 'return_retention'
            self._save(record, 'RETURN', actual)
            return actual
        except BaseException as error:
            record['error'] = error_value(phase, error)
            self.errors.append(dict(record['error'], operation_index=record['index']))
            self._save(record, 'ERROR', record['error'], best_effort=True)
            raise

    def release_all(self):
        # This is idempotent only at the deadline level. A second cleanup call
        # is rejected: no unknown or already attempted release is replayed.
        self.store.budget.begin_closing()
        if self.cleanup_started:
            raise RuntimeError('Public cleanup may be entered only once')
        self.cleanup_started = True
        for owner in reversed(self.owned):
            self.store.budget.check()
            if owner['release_operation_index'] is not None:
                raise RuntimeError('Owned capability already scheduled for release')
            lease = owner['lease']
            record = self._new('release_slot', {'lease': lease})
            owner['release_operation_index'] = record['index']
            # A failed Store request write is an error, not a reason to skip
            # the public release. No Store gate is used for the actual call.
            self._save(record, 'REQUEST', record['request'], best_effort=True)
            self.store.budget.check()
            phase = 'public_call'
            try:
                record['call_attempted'] = True
                actual = self.service.release_slot(lease)
                record['return'] = actual
                record['return_observed'] = True
                self._save(record, 'RETURN', actual, best_effort=True)
                phase = 'return_validation'
                if not (type(actual) is dict and actual.get('released') is True
                        and actual.get('artifact_retained') is True
                        and actual.get('generation') == lease['generation']):
                    raise ValueError('Real current capability release')
            except BaseException as error:
                record['error'] = error_value(phase, error)
                self.errors.append(dict(record['error'], operation_index=record['index']))
                self._save(record, 'ERROR', record['error'], best_effort=True)

    def complete(self, functions):
        """Control success only; numeric success is checked by the caller."""
        count = len(functions)
        return (self.cleanup_started and not self.errors
                and [r['function'] for r in self.owned] == list(functions)
                and len(self.operations) == 2 * count
                and [r['request']['action'] for r in self.operations]
                == ['acquire_slot'] * count + ['release_slot'] * count
                and all(r['call_attempted'] is True and r['return_observed'] is True
                        and r['error'] is None and r['retention_errors'] == []
                        for r in self.operations)
                and all(r['acquisition_index'] == i
                        and r['release_operation_index'] == 2 * count - i - 1
                        for i, r in enumerate(self.owned)))
