"""Original actual input bytes are reused, not relabelled as a new qualification."""
from shared_capture_conditional_selector_qualification_v1.qualification_inputs import ActualInputs,RestoreInputs
from shared_capture_conditional_selector_qualification_v1.qualification_seal import prerequisites
from .tq_contract import DATA_SOURCE_SHA,CORE_GENERATION

class Inputs:
    def __init__(self,root,sha256):
        self.original=ActualInputs(root,sha256)
        self.root,self.manifest=self.original.root,self.original.manifest
        self.original_manifest_identity=self.original.pin
    def load(self,name):return self.original.load(name)
    def path(self,name):return self.original.path(name)
    def pin_for(self,name):return self.original.pin_for(name)
    def verify_all_after_seal(self):return self.original.verify_all_after_seal()
    def prerequisites(self):
        row=prerequisites(self.original)
        row.update(original_input_execution_flag_is_historical=True,
            new_three_member_qualification_requires_own_run_gate=True,
            core_generation=CORE_GENERATION,old_four_member_pass_is_not_new_pass=True)
        return row
    def session_arguments(self):
        return dict(bank_path=self.path("train_bank.json"),bank_pin=self.pin_for("train_bank.json"),
            bank_canonical_digest=self.manifest["bank_canonical_digest"],
            collector_sha=DATA_SOURCE_SHA,scorer_sha=DATA_SOURCE_SHA,
            binary=self.path("native/stochastic_finite_ndu_probe"))

def restored_arguments(config):
    return dict(bank_path=None,bank_pin=config["bank_pin"],
        bank_canonical_digest=config["bank_canonical_digest"],
        collector_sha=DATA_SOURCE_SHA,scorer_sha=DATA_SOURCE_SHA,binary=None,restore=True)
