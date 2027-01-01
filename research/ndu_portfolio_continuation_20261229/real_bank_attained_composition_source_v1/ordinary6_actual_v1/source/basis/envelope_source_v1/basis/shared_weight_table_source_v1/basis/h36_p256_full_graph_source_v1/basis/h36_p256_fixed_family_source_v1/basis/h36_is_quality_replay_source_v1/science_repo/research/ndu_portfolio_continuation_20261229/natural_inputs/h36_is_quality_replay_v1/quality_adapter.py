"""Check replay emissions against paid historical originals before owner completion."""
from real_adapters import NeuralAdapter

from .quality_capture import tensor_bytes
from .quality_contract import (KINDS, PURPOSE, QualityEvidence, begin, failed, need, take)


class RecordedOutputAdapter:
    def __init__(self, original, quality, work, history):
        need(type(original) is NeuralAdapter and original.kind in KINDS
             and type(quality) is QualityEvidence, "ORIGINAL_IS_ADAPTER")
        document = quality.document()
        need(document["scope"]["purpose"] == PURPOSE, "OFFLINE_ONLY")
        row = document["records"][original.kind]
        self.original, self.quality, self.work, self.history = original, quality, work, history
        self.kind, self.model = original.kind, original.model
        self.binding, self.identity = original.binding, original.identity
        self._target = bytes.fromhex(row["target_f32_le"])
        self._output = bytes.fromhex(row["output_f32_le"])
        self._valid = row["valid_count"]

    @property
    def physical_calls(self):
        return self.original.physical_calls

    @property
    def allowed_actions(self):
        return self.original.allowed_actions

    def initial_payload(self):
        return self.original.initial_payload()

    def validate(self, payload):
        return self.original.validate(payload)

    def legal_actions(self, payload):
        return self.original.legal_actions(payload)

    def quote(self, action, payload):
        return self.original.quote(action, payload)

    def validate_raw_input(self, raw):
        need(type(self.history) is list and len(self.history) < 8, "REPLAY_TRACE_CAP")
        trace = {}; self.history.append(trace)
        begin(self.work, trace, (self.kind, "validate_raw_input", raw))
        try:
            take(self.work, trace, "replay_target")
            self.original.validate_raw_input(raw)
            target = raw if self.kind == "image" else raw["waveforms"]
            valid = 784 if self.kind == "image" else int(raw["lengths"].item())
            need(tensor_bytes(target, self.kind) == self._target and valid == self._valid,
                 "RECORDED_TARGET_CHANGED")
            self.work.check()
            trace["returned"] = True
        except BaseException as error:
            trace["returned"] = False
            failed(trace, error)
            raise

    def execute_admitted(self, action, payload, raw_input=None):
        need(type(self.history) is list and len(self.history) < 8, "REPLAY_ACTION_TRACE_CAP")
        trace = {}; self.history.append(trace)
        begin(self.work, trace, (self.kind, action, payload, raw_input))
        trace["model_calls_before"] = self.physical_calls
        try:
            take(self.work, trace, "before_original_action")
            result = self.original.execute_admitted(action, payload, raw_input)
            trace["partial"] = result
            trace["model_calls_after"] = self.physical_calls
            if action == "readout":
                take(self.work, trace, "recorded_output_compare")
                need(tensor_bytes(result["emission"], self.kind) == self._output,
                     "RECORDED_OUTPUT_MODEL_MISMATCH")
            trace["provisional"] = result
            take(self.work, trace, "action_return")
            trace["returned"] = True
            return result
        except BaseException as error:
            trace["model_calls_after"] = self.physical_calls
            failed(trace, error)
            raise
