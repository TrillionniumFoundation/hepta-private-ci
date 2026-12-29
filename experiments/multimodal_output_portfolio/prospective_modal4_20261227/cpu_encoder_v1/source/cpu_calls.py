"""Fresh CPU calls with explicit returned/recorded/durable frontiers."""
import time
from fresh_tensor_words import tensor_words, tensor_byte_count


class ReturnedCalls:
    def __init__(self, store, check, torch, np):
        self.store, self.check, self.torch, self.np = store, check, torch, np
        self.sequence = 0
        self.counts = {}
        self.return_tensor_bytes = {}
        self.completed = {}
        self.open_call = None
        self.requested_not_attempted = 0
        self.timing = {}

    def measure(self, label, function):
        row = self.timing.setdefault(label, {'attempted': 0, 'returned': 0, 'failed': 0,
            'wall_seconds': 0.0, 'process_cpu_seconds': 0.0})
        row['attempted'] += 1
        start, cpu = time.monotonic(), time.process_time()
        try:
            result = function(); row['returned'] += 1; return result
        except BaseException:
            row['failed'] += 1; raise
        finally:
            row['wall_seconds'] += time.monotonic() - start
            row['process_cpu_seconds'] += time.process_time() - cpu

    def promote(self):
        for row in self.counts.values(): row.update(recorded=0, durable=0, retained=0)
        for item in self.completed.values():
            actual = self.store.capture_descriptor(item['capture'])
            if actual is not None:
                row = self.counts[item['role']]
                row['recorded'] += int(actual['recorded'])
                row['durable'] += int(actual['durable'])
                row['retained'] += int(actual['durable'])
                item.update(recorded=actual['recorded'], durable=actual['durable'], frame=actual['receipt'])

    def call(self, role, request, invoke):
        self.check(); self.store.gate()
        if role not in ('processor', 'model_forward', 'pooling'):
            raise ValueError('Only the three original CPU stages')
        self.sequence += 1; number = self.sequence
        row = self.counts.setdefault(role, {'attempted': 0, 'returned': 0, 'recorded': 0, 'durable': 0, 'retained': 0})
        request_name = 'encoder_request_%06d' % number
        self.open_call = {'id': number, 'role': role, 'attempted': False, 'returned': False}
        try:
            self.store.capture(request_name, request)
            self.store.event('encoder_call_intent', {'id': number, 'role': role, 'request_capture': request_name})
            self.check(); self.store.gate()
        except BaseException:
            self.requested_not_attempted += 1; raise
        row['attempted'] += 1; self.open_call['attempted'] = True
        try: value = self.measure('invoke_' + role, invoke)
        except BaseException as exc:
            self.store.capture('encoder_exception_%06d' % number,
                {'id': number, 'role': role, 'type': type(exc).__name__, 'message': str(exc), 'counts': self.counts})
            raise
        row['returned'] += 1; self.open_call['returned'] = True
        # A completed numerical return is retained before resource or semantic checks.
        words = self.measure('tensor_words_' + role, lambda: tensor_words(value, self.torch, self.np))
        name = 'encoder_return_%06d_%s' % (number, role)
        self.completed[number] = {'id': number, 'role': role, 'capture': name, 'recorded': False, 'durable': False}
        try:
            self.store.capture(name, {'id': number, 'role': role, 'value': words},
                               completed_call={'id': number, 'role': role, 'returned': True})
        finally: self.promote()
        nbytes = tensor_byte_count(words)
        self.return_tensor_bytes[role] = self.return_tensor_bytes.get(role, 0) + nbytes
        self.open_call = None
        if nbytes > {'processor': 16 << 20, 'model_forward': 4 << 20, 'pooling': 65536}[role]:
            raise ValueError('Completed return retained; original accepted tensor extent exceeded')
        return value

    def report(self):
        self.promote()
        return {'schema': 'ndu.cpu28.actual-call-ledger.v1', 'requested_calls': self.sequence,
                'requested_not_attempted': self.requested_not_attempted, 'open_call': self.open_call,
                'counts': self.counts, 'completed_returns': self.completed,
                'returned_tensor_bytes': self.return_tensor_bytes, 'timing': self.timing,
                'retained_means_durable': True, 'recorded_is_not_durable': True,
                'abrupt_loss_beyond_saved_frontier': 'UNKNOWN'}
