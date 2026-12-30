"""Read original provenance unchanged; it grants no new execution authorization."""
from shared_capture_conditional_selector_qualification_v1.qualification_inputs import (
    ActualInputs, RestoreInputs)
from shared_capture_conditional_selector_qualification_v1.qualification_seal import prerequisites
from .q_contract import CORE_SOURCE_SHA, DATA_SOURCE_SHA

class Inputs:
    def __init__(self, root, sha256):
        self.original = ActualInputs(root, sha256)
        self.root, self.manifest = self.original.root, self.original.manifest
        self.original_manifest_identity = self.original.pin

    def load(self, name): return self.original.load(name)
    def path(self, name): return self.original.path(name)
    def pin_for(self, name): return self.original.pin_for(name)
    def verify_all_after_seal(self): return self.original.verify_all_after_seal()
    def prerequisites(self):
        row = prerequisites(self.original)
        row.update(original_input_execution_flag_is_historical=True,
                   new_execution_requires_its_own_run_gate=True, core_source_sha256=CORE_SOURCE_SHA)
        return row
    def session_arguments(self):
        return dict(bank_path=self.path("train_bank.json"),
            bank_pin=self.pin_for("train_bank.json"),
            bank_canonical_digest=self.manifest["bank_canonical_digest"],
            collector_sha=DATA_SOURCE_SHA, scorer_sha=DATA_SOURCE_SHA,
            source_generation=CORE_SOURCE_SHA,
            binary=self.path("native/stochastic_finite_ndu_probe"))

def restored_arguments(metadata):
    return dict(bank_path=None, bank_pin=metadata["bank_pin"],
        bank_canonical_digest=metadata["bank_canonical_digest"],
        collector_sha=DATA_SOURCE_SHA, scorer_sha=DATA_SOURCE_SHA,
        source_generation=CORE_SOURCE_SHA, binary=None, restore=True)
