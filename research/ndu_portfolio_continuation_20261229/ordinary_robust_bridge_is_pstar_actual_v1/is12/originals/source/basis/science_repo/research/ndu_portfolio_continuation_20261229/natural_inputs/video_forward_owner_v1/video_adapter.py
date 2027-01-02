"""True four-frame HCSN patch transitions for an admitted owner operation.

This numerical kernel does not own or refund budgets. Its caller must admit the
action and atomically commit the returned state and output before exposing it.
"""
from contextlib import contextmanager
from dataclasses import asdict
import re
import time

import torch
from torch import nn

from real_adapters import BINDING_KEYS, canonical_digest, cost
from state_codec import clone_tree, tree_digest

SCHEMA = "hepta.video-patch-forward-state.v1"
FIELDS = {"schema", "kind", "adapter_digest", "phase", "action_index", "state", "pending", "history"}
PHASES = ("NEW", "READOUT_READY", "ADVANCE_READY", "TERMINAL")
ACTION_COSTS = {"initialize": (729088, 1, 256, 0), "readout": (229376, 1, 0, 12288),
                "advance": (182272, 1, 64, 0), "stop": (0, 0, 0, 0)}
ALLOWED_ACTIONS = ("initialize", "readout", "advance", "stop")


class VideoAdapter:
    """Batch-one CPU float32 adapter for the exact selected video V2 HCSN."""
    kind = "video"
    allowed_actions = ALLOWED_ACTIONS

    def __init__(self, model, binding, raw_input_digest):
        values = asdict(binding)
        if set(values) != BINDING_KEYS:
            raise ValueError("video immutable binding fields")
        if any(not isinstance(x, str) or re.fullmatch(r"[0-9a-f]{64}", x) is None
               for x in [*values.values(), raw_input_digest]):
            raise ValueError("video immutable identity")
        self.model = model.eval().requires_grad_(False)
        if any(p.device.type != "cpu" or p.dtype != torch.float32 for p in model.parameters()):
            raise ValueError("video model must be original CPU float32")
        self.binding, self.raw_input_digest = values, raw_input_digest
        self.identity = canonical_digest(dict(kind="video", binding=values,
            input_digest=raw_input_digest, context_frames=4, generated_frames=4,
            patches=64, width=16, layers=2, input_batch=1, dtype="float32", device="cpu",
            stochastic_sampling=False, last_output_has_no_unused_advance=True))
        self.physical_calls = 0

    def initial_payload(self):
        return dict(schema=SCHEMA, kind="video", adapter_digest=self.identity,
            phase="NEW", action_index=0, state=None, pending=None, history=[])

    @staticmethod
    def _tensor(value, shape, pixels=False):
        if (not isinstance(value, torch.Tensor) or tuple(value.shape) != shape
                or value.dtype != torch.float32 or value.device.type != "cpu"
                or not bool(torch.isfinite(value).all())):
            raise ValueError("video actual tensor shape, dtype or finite range")
        if pixels and not bool(((value >= 0) & (value <= 1)).all()):
            raise ValueError("video RGB tensor is outside the original clipped range")

    def _state(self, value):
        if not isinstance(value, dict) or set(value) != {"neural", "last"}:
            raise ValueError("original patch state fields")
        self._tensor(value["last"], (1, 3, 32, 32), pixels=True)
        pairs = value["neural"]
        if not isinstance(pairs, (list, tuple)) or len(pairs) != 2:
            raise ValueError("original two HCSN layers")
        for pair in pairs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError("original HCSN boundary and ready pair")
            for tensor in pair:
                self._tensor(tensor, (64, 16))

    def validate(self, payload):
        if not isinstance(payload, dict) or set(payload) != FIELDS:
            raise ValueError("bounded video payload fields")
        if (payload["schema"] != SCHEMA or payload["kind"] != "video"
                or payload["adapter_digest"] != self.identity or payload["phase"] not in PHASES):
            raise ValueError("video state identity or phase")
        phase, number, history = payload["phase"], payload["action_index"], payload["history"]
        if type(number) is not int or not 0 <= number <= 8 or not isinstance(history, list) or len(history) > 4:
            raise ValueError("bounded video action count or emission history")
        for frame in history:
            self._tensor(frame, (1, 3, 32, 32), pixels=True)
        count, state, pending = len(history), payload["state"], payload["pending"]
        if phase == "NEW":
            if number != 0 or count or state is not None or pending is not None:
                raise ValueError("uninitialized video contains generated state")
        elif state is None:
            if phase != "TERMINAL" or number != 1 or count or pending is not None:
                raise ValueError("only NEW-stop may lack original neural state")
        else:
            self._state(state)
            expected_last = None
            if phase == "READOUT_READY":
                if count >= 4 or number != 1+2*count or pending is not None:
                    raise ValueError("video readout phase does not match actual progress")
                if count:
                    expected_last = history[-1]
            elif phase == "ADVANCE_READY":
                if not 1 <= count <= 3 or number != 2*count:
                    raise ValueError("video feedback phase does not match actual progress")
                self._tensor(pending, (1, 3, 32, 32), pixels=True)
                if not torch.equal(pending, history[-1]):
                    raise ValueError("video advance must consume its own last emitted frame")
                if count >= 2:
                    expected_last = history[-2]
            elif phase == "TERMINAL":
                if pending is not None:
                    raise ValueError("terminal video retains a pending feedback operation")
                if count == 4:
                    if number != 8:
                        raise ValueError("four video outputs require eight actual actions")
                    expected_last = history[-2]
                elif count == 0:
                    if number != 2:
                        raise ValueError("initialized video may only stop at its next action")
                elif number == 2*count+1:
                    if count >= 2:
                        expected_last = history[-2]
                elif number == 2*count+2:
                    expected_last = history[-1]
                else:
                    raise ValueError("partial video stop has inconsistent action count")
            if expected_last is not None and not torch.equal(state["last"], expected_last):
                raise ValueError("video last state differs from last actually fed prediction")
        tree_digest(payload)

    def legal_actions(self, payload):
        self.validate(payload)
        return {"NEW": ("initialize", "stop"), "READOUT_READY": ("readout", "stop"),
                "ADVANCE_READY": ("advance", "stop"), "TERMINAL": ()}[payload["phase"]]

    def quote(self, action, payload):
        if action not in self.legal_actions(payload):
            raise ValueError("video action is unavailable in the committed phase")
        return cost(*ACTION_COSTS[action])

    def validate_raw_input(self, raw_input):
        self._tensor(raw_input, (1, 4, 3, 32, 32), pixels=True)
        if tree_digest(raw_input) != self.raw_input_digest:
            raise ValueError("video context differs from the frozen four-frame request")

    @contextmanager
    def _meter(self):
        observed, handles = cost(), []

        def linear(module, arguments, output):
            observed["dense_macs"] += output.numel()*module.in_features

        def root(module, arguments):
            observed["neural_calls"] += 1
            self.physical_calls += 1

        def sequence(module, arguments):
            value = arguments[0]
            observed["events"] += int(value.shape[0])*int(value.shape[1])

        for module in self.model.modules():
            if isinstance(module, nn.Linear):
                handles.append(module.register_forward_hook(linear))
        for module in (self.model.stem, self.model.head):
            handles.append(module.register_forward_pre_hook(root))
        handles.append(self.model.stem.register_forward_pre_hook(sequence))
        try:
            yield observed
        finally:
            for handle in handles:
                handle.remove()

    @torch.no_grad()
    def execute_admitted(self, action, payload, raw_input=None):
        quoted = self.quote(action, payload)
        if action != "initialize" and raw_input is not None:
            raise ValueError("video generation rejects context, future frames and external feedback")
        output = clone_tree(payload)
        started = time.perf_counter()
        emission = None
        with self._meter() as observed:
            if action == "initialize":
                self.validate_raw_input(raw_input)
                output["state"] = self.model.initialize(raw_input)
                output["phase"] = "READOUT_READY"
            elif action == "readout":
                emission = self.model.predict(output["state"])
                self._tensor(emission, (1, 3, 32, 32), pixels=True)
                output["history"].append(emission.clone())
                complete = len(output["history"]) == 4
                output.update(pending=None if complete else emission.clone(),
                              phase="TERMINAL" if complete else "ADVANCE_READY")
                observed["output_bytes"] = emission.numel()*emission.element_size()
            elif action == "advance":
                output["state"] = self.model.advance(output["state"], output["pending"])
                output.update(pending=None, phase="READOUT_READY")
            else:
                output.update(pending=None, phase="TERMINAL")
        elapsed = time.perf_counter()-started
        output["action_index"] += 1
        output = clone_tree(output)
        self.validate(output)
        if observed != quoted:
            raise ValueError("actual video forwards differ from the admitted resource profile")
        return dict(payload=output, emission=clone_tree(emission), observed_cost=dict(observed),
                    elapsed_seconds=elapsed, state_digest=tree_digest(output))


def payload_tensor_bytes(payload):
    """Count all retained logical tensors, including history and pending copies."""
    def count(value):
        if isinstance(value, torch.Tensor):
            return value.numel()*value.element_size()
        if isinstance(value, dict):
            return sum(count(item) for item in value.values())
        if isinstance(value, (tuple, list)):
            return sum(map(count, value))
        return 0
    return count(payload)
