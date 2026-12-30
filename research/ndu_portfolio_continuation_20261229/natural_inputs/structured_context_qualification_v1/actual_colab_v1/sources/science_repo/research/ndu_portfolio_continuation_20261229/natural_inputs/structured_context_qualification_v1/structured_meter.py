"""Observed original-module costs plus the actual E_t+C block input."""
from contextlib import contextmanager
import torch
from qualified_context_meter import ContextMeter
from qualified_context_io import tensor_digest

class StructuredMeter(ContextMeter):
    def __init__(self, evidence):
        super().__init__(evidence)
        self.advance_inputs = []
        self.advance_counts = {"image": 0, "speech": 0}

    def attach(self, kind, model, head):
        super().attach(kind, model, head)
        def inspect_first_block(module, args):
            stream = self.evidence.active_stream
            if stream is None:
                return
            if stream.kind != kind or stream.model is not model:
                raise ValueError("active structured stream identity")
            if len(self.advance_inputs) >= 2048:
                raise ValueError("bounded actual residual-input evidence")
            with torch.no_grad():
                expected = stream.embedding[:,stream.slot:stream.slot+1,:]+stream.context[:,None,:]
                actual = args[0]
                same = (actual.dtype == expected.dtype and actual.shape == expected.shape
                        and actual.device == expected.device and torch.equal(actual,expected))
                row = dict(index=len(self.advance_inputs), kind=kind, slot=stream.slot,
                    actual_sha256=tensor_digest(actual), expected_sha256=tensor_digest(expected),
                    context_sha256=tensor_digest(stream.context),
                    embedding_sha256=tensor_digest(stream.embedding[:,stream.slot:stream.slot+1,:]),
                    actual_equals_encoder_event_plus_context=same)
            self.advance_inputs.append(row)
            if not same:
                raise AssertionError("actual first-block input is not E_t+C")
            self.advance_counts[kind] += 1
        self.handles.append(model.stem.blocks[0].register_forward_pre_hook(inspect_first_block))

    def snapshot(self):
        value = super().snapshot()
        value.update(advance_input_checks=dict(self.advance_counts),
                     actual_advance_inputs=self.advance_inputs,
                     diagnostic_readdition_and_hashing_excluded_from_neural_MAC=True)
        return value

@contextmanager
def active(evidence, stream):
    if evidence.active_stream is not None:
        raise ValueError("one active structured stream")
    evidence.active_stream = stream
    try:
        yield
    finally:
        evidence.active_stream = None
