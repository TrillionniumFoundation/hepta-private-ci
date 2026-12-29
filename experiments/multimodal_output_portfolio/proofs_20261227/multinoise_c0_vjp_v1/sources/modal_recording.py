"""Bounded primitive ledger and original codec hooks for a NEW profile.

No candidate is executed at import. Resource counters describe mathematical
work/primitive calls, not elapsed time or a calibrated hardware tariff.
The caller supplies a durable retainer; this module never grants target access.
"""
from contextlib import contextmanager
from fractions import Fraction
import re

KEYS = ('input', 'initial', 'readout', 'head4', 'actor', 'kernel', 'q_step',
        'actuator', 'scalar_multiply', 'scalar_add', 'tanh', 'sigmoid',
        'critic', 'routing_policy', 'serialize', 'decode', 'visible_check', 'compose')
_HOOKS_ACTIVE = False


def cost(**items):
    if set(items) - set(KEYS):
        raise ValueError('Declared resource dimensions only')
    if any(type(x) is not int or x < 0 for x in items.values()):
        raise ValueError('Nonnegative integer resource counts')
    return {k: items.get(k, 0) for k in KEYS}


class Recorder:
    """Reserve -> retain request -> call -> retain return -> caller validates.

    Attempted, returned, and durably retained counts are separate. A failed
    reservation or retainer cannot silently become a completed operator.
    Failed reservations are conservatively not refunded for future calls.
    A retainer failure halts the profile; no software can promise durable
    failure bytes when the storage callback itself is unavailable.
    """
    def __init__(self, limits, retain, *, max_calls=4096):
        if set(limits) != set(KEYS) or not callable(retain):
            raise ValueError('Complete resource budget and durable retainer')
        self.limits = cost(**limits)
        if type(max_calls) is not int or not 1 <= max_calls <= 4096:
            raise ValueError('Finite call limit')
        self.max_calls, self._retain = max_calls, retain
        self.reserved = cost()
        self.returned_work = cost()
        self.rows, self.failed = [], False

    def snapshot(self, label, value):
        try:
            receipt = self._retain({'label': label, 'value': value})
            if (type(receipt) is not dict or receipt.get('durable') is not True
                    or type(receipt.get('sequence')) is not int
                    or receipt['sequence'] < 1
                    or re.fullmatch(r'[0-9a-f]{64}', receipt.get('sha256', '')) is None):
                raise ValueError('Retainer must acknowledge exact durable bytes')
            return dict(receipt)
        except BaseException:
            self.failed=True
            raise

    def call(self, label, work, fn, *args, **kwargs):
        if self.failed:
            raise RuntimeError('No compute after a failed primitive/retainer')
        row = {'id': len(self.rows) + 1, 'label': label,
               'reservation_accepted': False, 'request_retained': False,
               'operator_entered': False, 'returned': False,
               'return_retained': False}
        self.rows.append(row)
        try:
            if (type(label) is not str or len(label) > 96
                    or row['id'] > self.max_calls or set(work) != set(KEYS)):
                raise ValueError('Fixed finite named primitive domain')
            work = cost(**work)
            if any(self.reserved[k] + work[k] > self.limits[k] for k in KEYS):
                raise ValueError('Exact resource budget exceeded before entry')
            for k in KEYS:
                self.reserved[k] += work[k]
            row['work'] = work
            row['reservation_accepted'] = True
            row['request_receipt'] = self.snapshot(label + ':request',
                {'id': row['id'], 'args': args, 'kwargs': kwargs,
                 'work': work, 'reserved': dict(self.reserved)})
            row['request_retained'] = True
            row['operator_entered'] = True
            value = fn(*args, **kwargs)
            row['returned'] = True
            row['return_receipt'] = self.snapshot(label + ':return', value)
            row['return_retained'] = True
            for k in KEYS:
                self.returned_work[k] += work[k]
            return value
        except BaseException as error:
            self.failed = True
            row['error'] = {'type': type(error).__name__, 'message': str(error)}
            try:
                row['failure_receipt'] = self.snapshot(label + ':failed_prefix', self.record())
            except BaseException as retention_error:
                row['failure_retention_error'] = {
                    'type': type(retention_error).__name__, 'message': str(retention_error)}
            raise

    def record(self):
        return {'limits': dict(self.limits), 'reserved': dict(self.reserved),
                'returned_work': dict(self.returned_work),
                'rows': tuple(dict(x) for x in self.rows), 'failed': self.failed,
                'hardware_time_calibrated': False,
                'target_release_authorized': False}


@contextmanager
def codec_hooks(recorder):
    """Keep original compose arithmetic; preserve each serializer/decoder return.

    Single-threaded exclusive profile only. Restore original functions even on
    failure. This captures a successful serializer before a later decode error.
    """
    global _HOOKS_ACTIVE
    import memory_codec as memory
    import neural_media_codecs as codec
    if _HOOKS_ACTIVE:
        raise RuntimeError('No nested/concurrent codec instrumentation')
    original = memory.serialize_integers, codec.decode, memory.assert_visible
    _HOOKS_ACTIVE = True
    def serialize(*args, **kwargs):
        return recorder.call('codec.serialize', cost(serialize=1), original[0], *args, **kwargs)
    def decode(*args, **kwargs):
        return recorder.call('codec.decode', cost(decode=1), original[1], *args, **kwargs)
    def visible(*args, **kwargs):
        return recorder.call('codec.visible', cost(visible_check=1), original[2], *args, **kwargs)
    try:
        memory.serialize_integers, codec.decode, memory.assert_visible = serialize, decode, visible
        yield
    finally:
        memory.serialize_integers, codec.decode, memory.assert_visible = original
        _HOOKS_ACTIVE = False


def declared_extra_fee(work, rates):
    """A normative resource price, NEVER a measurement of runtime cost.

    All rates are explicit exact nonnegative Fractions. Existing legacy macro
    fees are outside this function, and must not also be charged through rates.
    """
    if set(work) != set(KEYS) or set(rates) != set(KEYS):
        raise ValueError('Complete counts and explicit rate vector')
    cost(**work)
    if any(type(rates[k]) is not Fraction or rates[k] < 0 for k in KEYS):
        raise ValueError('Exact nonnegative normative rates')
    return sum((work[k] * rates[k] for k in KEYS), Fraction())
