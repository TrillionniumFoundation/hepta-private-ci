"""Caller-owned streaming retention, with finite record and byte accounts."""
import hashlib
import json
from fractions import Fraction
from . import profile as P
from .dyadic import I, Trace
from .words import Word


def project(value):
    if type(value) is I:
        return {'dyadic192': value.saved()}
    if type(value) is Word:
        return {'f64_le': value.le}
    if type(value) is Fraction:
        return {'fraction': [str(value.numerator), str(value.denominator)]}
    if type(value) in (tuple, list):
        return [project(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError('Unregistered retained type: ' + type(value).__name__)


def encoded(value):
    return (json.dumps(project(value), ensure_ascii=True, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('ascii')


class Recorder:
    def __init__(self, retain):
        if not callable(retain):
            raise TypeError('A durable, bounded streaming retain callback is required')
        self.retain, self.sequence, self.bytes = retain, 0, 0
        self.last_ack = None

    def raw(self, label, data, cap=P.RECORD_CAP):
        if type(data) is not bytes or len(data) > cap:
            raise ValueError('Fixed original-record byte cap')
        if self.sequence >= P.MAX_RECORDS or self.bytes + len(data) > P.TOTAL_RECORD_CAP:
            raise ValueError('Fixed total retention cap')
        sequence = self.sequence
        self.sequence += 1
        self.bytes += len(data)
        digest = hashlib.sha256(data).hexdigest()
        ack = self.retain(sequence, label, data)
        if (type(ack) is not dict or set(ack) != {'sequence', 'bytes', 'sha256', 'durable'}
                or type(ack['sequence']) is not int or ack['sequence'] != sequence
                or type(ack['bytes']) is not int or ack['bytes'] != len(data)
                or ack['sha256'] != digest or ack['durable'] is not True):
            raise RuntimeError('Exact durable ACK required before continuing')
        self.last_ack = dict(ack)
        return dict(ack)

    def emit(self, label, value):
        return self.raw(label, encoded(value))

    def call(self, label, request, function):
        request_ack = self.emit(label + '.request', request)
        trace = Trace()
        try:
            returned = function(trace)
        except BaseException as primary:
            try:
                self.emit(label + '.failure', {'request_ack': request_ack,
                    'exception_type': type(primary).__name__, 'exception': str(primary)[:2048],
                    'completed_returns_and_pending_progress': trace.saved()})
            except BaseException as preservation_error:
                primary.add_note('Failure-prefix retention failed: ' + repr(preservation_error))
            raise
        self.emit(label + '.return', {'request_ack': request_ack,
            'returned': returned, 'complete_primitive_trace': trace.saved()})
        return returned
