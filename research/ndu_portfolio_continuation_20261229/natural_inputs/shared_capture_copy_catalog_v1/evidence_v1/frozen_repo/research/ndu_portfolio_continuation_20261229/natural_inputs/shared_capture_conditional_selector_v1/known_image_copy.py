"""A separately bound, executable known-past-image copy comparator."""
from dataclasses import asdict
import time

import torch
from state_codec import clone_tree, tree_digest

from .return_contract import digest
from .portfolio_catalog import AXES


class KnownImageCopyAdapter:
    kind = "image"
    allowed_actions = ("initialize", "stop")

    def __init__(self, binding, raw_input_digest):
        self.binding = asdict(binding)
        self.raw_input_digest = raw_input_digest
        self.identity = digest({"profile": "known-frame3-copy.v1", "binding": self.binding,
                                "raw_input_digest": raw_input_digest})
        self.physical_calls = 0
        self.host_history = []

    def initial_payload(self):
        return {"schema": "hepta.known-past-image-copy-state.v1", "kind": "image",
                "adapter_digest": self.identity, "phase": "NEW", "action_index": 0, "history": []}

    def _image(self, value):
        if (not isinstance(value, torch.Tensor) or value.dtype != torch.float32
                or value.device.type != "cpu" or tuple(value.shape) != (1, 28, 28)
                or not bool(torch.isfinite(value).all()) or
                not bool(((value >= 0) & (value <= 1)).all())):
            raise ValueError("bound known-past grayscale FP32 image")

    def validate_raw_input(self, raw):
        self._image(raw)
        if tree_digest(raw) != self.raw_input_digest:
            raise ValueError("copy input differs from the observed-past request")

    def validate(self, payload):
        if (type(payload) is not dict or set(payload) != set(self.initial_payload())
                or payload["schema"] != "hepta.known-past-image-copy-state.v1"
                or payload["kind"] != "image" or payload["adapter_digest"] != self.identity):
            raise ValueError("copy comparator identity")
        history = payload["history"]
        if type(history) is not list or len(history) > 1:
            raise ValueError("one copy output maximum")
        if payload["phase"] == "NEW":
            if payload["action_index"] != 0 or history:
                raise ValueError("uninitialized copy state")
        elif payload["phase"] == "TERMINAL":
            if payload["action_index"] != 1:
                raise ValueError("one admitted copy or stop")
        else:
            raise ValueError("copy has no hidden generation or advance")
        for value in history:
            self._image(value)
        return tree_digest(payload)

    def quote(self, action, payload):
        self.validate(payload)
        if payload["phase"] != "NEW" or action not in self.allowed_actions:
            raise ValueError("unavailable copy action")
        return dict(zip(AXES, (0, 0, 0, 3136 if action == "initialize" else 0)))

    def execute_admitted(self, action, payload, raw_input=None):
        quoted = self.quote(action, payload)
        start = time.perf_counter()
        output = clone_tree(payload)
        emission = None
        if action == "initialize":
            self.validate_raw_input(raw_input)
            output["history"] = [raw_input.detach().clone()]
            emission = raw_input.detach().clone()
        elif raw_input is not None:
            raise ValueError("stop has no raw input")
        output.update(phase="TERMINAL", action_index=1)
        self.validate(output)
        elapsed = time.perf_counter()-start
        self.host_history.append({"action": action, "wall_seconds": elapsed,
                                  "explicit_output_clone_bytes": 6272 if emission is not None else 0,
                                  "neural_calls": 0, "not_zero_total_cpu_cost": True})
        return {"payload": output, "emission": emission, "observed_cost": quoted,
                "elapsed_seconds": elapsed, "state_digest": tree_digest(output)}
