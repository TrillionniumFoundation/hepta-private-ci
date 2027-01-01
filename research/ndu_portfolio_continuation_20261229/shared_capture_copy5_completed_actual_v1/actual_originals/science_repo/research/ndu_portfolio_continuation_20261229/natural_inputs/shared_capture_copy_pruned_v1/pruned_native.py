"""One-shot composition of the original pinned native runner; no relaxed old gate."""
import copy
from shared_capture_copy_catalog_v1.copy_native import BINARY_PIN, CopyStochasticRunner
from .pruned_contract import require

class PrunedStochasticRunner:
    def __init__(self, original):
        require(type(original) is CopyStochasticRunner and original.attempts == 0 and
                original.started == 0 and original.completed == 0 and not original.records,
                "unused original nominal pinned native runner")
        self._original = original
        self.entered = False
        self.validation_attempted = False

    @property
    def records(self):
        return copy.deepcopy(self._original.records)

    @property
    def attempts(self):
        return self._original.attempts

    @property
    def started(self):
        return self._original.started

    @property
    def completed(self):
        return self._original.completed

    def run(self, raw):
        require(not self.entered, "at most one comparison attempt, including failures")
        self.entered = True
        return self._original.run(raw)

    def accept_validation(self, result):
        require(self.entered and not self.validation_attempted, "one original validation attempt")
        self.validation_attempted = True
        self._original.accept_validation(result)
