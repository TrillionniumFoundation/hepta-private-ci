"""Stricter aggregate limits; the inherited full typed representation is intact."""
from hashlib import sha256
from gh_retention import Store as OriginalStore
from gh_capture import Capture as OriginalCapture
import iw_contract as R


class Store(OriginalStore):
    def __init__(self, root, *, run_identity, budget, storage, scope):
        if scope in storage.scopes or len(storage.scopes) >= R.MAX_SCOPES:
            raise ValueError('At most origin plus two current/trial store pairs')
        self.shared_storage, self.outer_budget = storage, budget
        storage.scopes.append(scope)
        super().__init__(root, run_identity=run_identity, absolute_math_deadline=budget.work_end)

    def gate(self):
        self.outer_budget.guard()
        super().gate()

    def _write(self, name, raw, *, final=False):
        self.shared_storage.write(len(raw), final)
        return super()._write(name, raw, final=final)

    def blob(self, raw):
        if type(raw) is not bytes: raise TypeError('Complete raw bytes')
        if sha256(raw).hexdigest() not in self.blobs:
            self.shared_storage.raw_blob(len(raw))
        return super().blob(raw)

    def snapshot(self, label, value):
        self.shared_storage.capture()
        return super().snapshot(label, value)


class Capture(OriginalCapture):
    def __init__(self, store):
        super().__init__(store)
        self.J_rows = {}

    def snapshot(self, label, value):
        ack = super().snapshot(label, value)
        for row in (0, 1):
            if label == 'gc.J.root.%d.complete_return' % row:
                if row in self.J_rows: raise ValueError('No repeated actual J common return')
                self.J_rows[row] = {'value': value, 'receipt': ack}
        return ack
