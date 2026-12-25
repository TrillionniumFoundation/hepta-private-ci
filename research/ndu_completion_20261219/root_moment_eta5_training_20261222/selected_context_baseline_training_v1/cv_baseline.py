"""The paid initial full score supplies one detached, immutable b(x) per context."""
import hashlib
import numpy as np
import torch
from common import require

class FrozenBaseline:
    def __init__(self, work):
        self.work, self.value, self.ids = work, None, None

    def _pin(self, value):
        raw = value.tobytes(order="C")
        w = self.work
        require(len(raw) <= 8624 and w["baseline_hash_attempted"] < 604
                and w["baseline_hash_bytes_reserved"] + len(raw) <= 341696,
                "Fixed baseline hashing budget")
        w["baseline_hash_attempted"] += 1
        w["baseline_hash_bytes_reserved"] += len(raw)
        result = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        w["baseline_hash_returned"] += 1
        w["baseline_hash_bytes_returned"] += len(raw)
        return result

    def observe(self, phase):
        require(phase in ("before", "after") and self.work["baseline"][phase] is None,
                "One baseline observation per phase")
        row = dict(values=None, ids=None, finite_range_checked=False, error=None)
        self.work["baseline"][phase] = row
        try:
            require(type(self.value) is torch.Tensor and self.value.device.type == "cpu"
                    and self.value.dtype == torch.float64 and tuple(self.value.shape) == (1078,)
                    and not self.value.requires_grad and self.value.grad_fn is None,
                    "Detached initial baseline table")
            require(type(self.ids) is np.ndarray and self.ids.dtype == np.dtype("<i8")
                    and self.ids.shape == (1078,), "Complete original context IDs")
            row["values"] = self._pin(self.value.numpy())
            row["ids"] = self._pin(self.ids)
            require(bool(torch.isfinite(self.value).all())
                    and bool(((self.value >= 0) & (self.value <= 2)).all()),
                    "Initial moment baseline range")
            row["finite_range_checked"] = True
            if phase == "after":
                require(row == self.work["baseline"]["before"], "Initial baseline bytes unchanged")
        except BaseException as error:
            row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            raise

    def initialize(self, scored, data):
        require(self.value is None and set(("id", "root_moment_eta5")) <= set(scored),
                "One paid initial-score baseline")
        values = scored["root_moment_eta5"]
        require(type(values) is np.ndarray and values.dtype == np.dtype("<f8")
                and values.shape == (1078,) and np.array_equal(scored["id"], data["id"]),
                "Full initial moment and ID alignment")
        self.value = torch.from_numpy(values.copy(order="C")).detach()
        self.ids = data["id"]
        self.observe("before")
        self.work["baseline_ready"] = True

    def take(self, indices, event):
        require(self.work["baseline_ready"] and type(indices) is np.ndarray
                and indices.dtype == np.dtype("<i8") and indices.shape == (64,),
                "Original fixed batch baseline gather")
        self.work["baseline_gather_attempted_elements"] += 64
        value = self.value[torch.from_numpy(indices)]
        self.work["baseline_gather_returned_elements"] += 64
        event["baseline_values"] = self._pin(value.numpy())
        return value

    def finish(self):
        if self.value is not None:
            self.observe("after")
        else:
            self.work["baseline_after_scope"] = "not_created_before_failure"
