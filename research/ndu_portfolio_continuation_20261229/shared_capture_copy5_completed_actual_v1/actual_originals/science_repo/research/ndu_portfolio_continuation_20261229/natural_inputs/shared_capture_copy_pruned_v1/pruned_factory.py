"""Reuse the original once-only paid bank read and binary verification without extra reads."""
import copy
from shared_capture_copy_catalog_v1.copy_factory import FrozenCopySelectorFactory
from shared_capture_copy_catalog_v1.copy_selector import CopyConditionalSelector
from .pruned_native import PrunedStochasticRunner
from .pruned_selector import PrunedConditionalSelector, objective_manifest
from .pruned_contract import digest, require

class FrozenPrunedSelectorFactory:
    def __init__(self, bank_path, bank_pin, bank_canonical_digest, model_generation,
                 collector_sha, scorer_sha, selector_source_generation, binary, native_directory):
        self.source_generation = selector_source_generation
        self._original = FrozenCopySelectorFactory(bank_path, bank_pin, bank_canonical_digest,
            model_generation, collector_sha, scorer_sha, selector_source_generation,
            binary, native_directory)
        self.objective_digest = digest(objective_manifest(model_generation,
            bank_canonical_digest, selector_source_generation))
        self.attempted = False

    @property
    def history(self):
        return copy.deepcopy(self._original.history)

    def __call__(self):
        require(not self.attempted, "one paid construction attempt; no reconstruction retry")
        self.attempted = True
        old = self._original()
        require(type(old) is CopyConditionalSelector and not old.attempted and not old.trace,
                "original factory supplied an unused estimator and original invoker")
        selector = PrunedConditionalSelector(old.estimator,
            PrunedStochasticRunner(old.runner), self.source_generation)
        require(selector.objective_digest == self.objective_digest,
                "same complete new scientific objective")
        return selector
