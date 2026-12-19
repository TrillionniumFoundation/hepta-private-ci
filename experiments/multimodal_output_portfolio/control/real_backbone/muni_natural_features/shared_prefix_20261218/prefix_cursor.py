"""Persistent state for one pinned 25-step MUNI feature-flow grid."""
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import zipfile

import numpy as np
import torch


def array_sha(value):
    if isinstance(value, torch.Tensor):
        value = value.detach().contiguous().cpu().numpy()
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(name + " must be an integer in the registered range")
    return value


class PrefixCursor:
    """Own a bounded path, fixed clock and nonrefundable forward allowance.

    The caller verifies the actual model/source/precision behind its binding.
    The caller retains the checkpoint digest separately from checkpoint bytes.
    Failed paths cannot retry; the external forward ledger records partial work.
    """

    def __init__(self, model, space, context, initial_noise, binding, nfe_budget=50):
        self.total_budget = integer(nfe_budget, 0, 50, "NFE budget")
        if not isinstance(binding, dict) or not binding:
            raise ValueError("A verified nonempty runtime binding is required")
        for name, value in (("context", context), ("initial noise", initial_noise)):
            if (not isinstance(value, torch.Tensor) or value.dtype != torch.float32
                    or value.device.type != "cpu" or tuple(value.shape) != (8, 1, 768)
                    or not torch.isfinite(value).all()):
                raise ValueError("Finite CPU float32 geometry required: " + name)
        if any(m.training for m in model.modules()) or any(p.requires_grad for p in model.parameters()):
            raise ValueError("The decoder must be frozen and in evaluation mode")
        self.model, self._model = model, model
        self.context = context.detach().clone()
        self.state = initial_noise.detach().clone()
        self.k, self.failed, self._failed_latched = 0, False, False
        scheduler = space["JiTFlowScheduler"](noise_scale=1., denom_eps=.05, pred_type="v")
        self.sampler = space["FlowSampler"](
            scheduler, steps=25, cfg_scale=4., cfg_rescale_phi=0.,
            denom_eps=.05, method="euler", schedule="linear")
        self.grid = self.sampler.make_timestep_grid(0., 1., torch.device("cpu"))
        if (self.grid.dtype != torch.float32 or tuple(self.grid.shape) != (26,)
                or self.grid[0].item() != 0. or self.grid[-1].item() != 1.
                or not torch.all(self.grid[1:] > self.grid[:-1])):
            raise ValueError("Exact monotone master grid required")
        self.grid_pos = space["make_sequence_grid_pos"](1, torch.device("cpu"))
        if not isinstance(self.grid_pos, torch.Tensor) or self.grid_pos.device.type != "cpu":
            raise ValueError("Pinned CPU grid positions required")
        self._grid_pos_shape, self._grid_pos_dtype = tuple(self.grid_pos.shape), self.grid_pos.dtype
        self.y = torch.zeros(8, dtype=torch.long)
        self.y_null = torch.full_like(self.y, model.num_classes)
        self.binding = json.loads(json.dumps(binding, sort_keys=True, allow_nan=False))
        self.binding.update(context_sha256=array_sha(self.context),
                            initial_noise_sha256=array_sha(initial_noise),
                            grid_sha256=array_sha(self.grid), grid_pos_sha256=array_sha(self.grid_pos),
                            labels_sha256=array_sha(self.y), null_labels_sha256=array_sha(self.y_null),
                            grid_steps=25, method="euler", cfg_scale=4., pred_type="v",
                            noise_scale=1., cfg_rescale_phi=0., scheduler_eps=.05, sampler_eps=.05)
        self._binding_json = json.dumps(self.binding, sort_keys=True, allow_nan=False)
        if len(self._binding_json.encode()) > 32768:
            raise ValueError("Runtime binding exceeds the finite checkpoint profile")
        self._expected_step, self._expected_budget = 0, self.total_budget
        self._state_sha = array_sha(self.state)

    def _validate(self):
        if self.failed or self._failed_latched:
            raise RuntimeError("A failed cursor cannot retry or export state")
        integer(self.k, 0, 25, "Current step")
        integer(self.total_budget, 0, 50, "Total budget")
        if (self.k != self._expected_step or self.total_budget != self._expected_budget
                or 2 * self.k > self.total_budget):
            raise ValueError("Owned clock or budget was modified")
        if json.dumps(self.binding, sort_keys=True, allow_nan=False) != self._binding_json:
            raise ValueError("Runtime binding was modified")
        for name, value, shape, dtype, expected in (
                ("state", self.state, (8, 1, 768), torch.float32, self._state_sha),
                ("context", self.context, (8, 1, 768), torch.float32, self.binding["context_sha256"]),
                ("grid", self.grid, (26,), torch.float32, self.binding["grid_sha256"]),
                ("grid positions", self.grid_pos, self._grid_pos_shape, self._grid_pos_dtype, self.binding["grid_pos_sha256"]),
                ("labels", self.y, (8,), torch.int64, self.binding["labels_sha256"]),
                ("null labels", self.y_null, (8,), torch.int64, self.binding["null_labels_sha256"])):
            if (not isinstance(value, torch.Tensor) or tuple(value.shape) != shape
                    or value.dtype != dtype or value.device.type != "cpu"
                    or array_sha(value) != expected):
                raise ValueError("Owned tensor was modified: " + name)
        s = self.sampler
        if ((s.steps, s.method, s.schedule, s.cfg_scale, s.cfg_rescale_phi,
             s.denom_eps, s.scheduler.noise_scale, s.scheduler.pred_type,
             s.scheduler.denom_eps) != (25, "euler", "linear", 4., 0., .05, 1., "v", .05)
                or self.model is not self._model or any(m.training for m in self.model.modules())
                or any(p.requires_grad for p in self.model.parameters())):
            raise ValueError("Sampler or frozen-model mode was modified")

    @property
    def remaining_nfe(self):
        return self.total_budget - 2 * self.k

    @torch.no_grad()
    def advance_to(self, target):
        self._validate()
        target = integer(target, self.k, 25, "Target step")
        if 2 * (target - self.k) > self.remaining_nfe:
            raise ValueError("Insufficient NFE allowance before any model call")
        while self.k < target:
            self.failed = self._failed_latched = True
            updated = self.sampler.step(
                self.state, self.grid_pos, self.grid[self.k], self.grid[self.k + 1],
                self.model, self.y, self.y_null, z_cond=self.context, method="euler")
            if (not isinstance(updated, torch.Tensor) or tuple(updated.shape) != (8, 1, 768)
                    or updated.dtype != torch.float32 or updated.device.type != "cpu"
                    or not torch.isfinite(updated).all()):
                raise RuntimeError("Invalid flow state; actual calls remain recorded")
            self.state = updated
            self.k += 1
            self._expected_step, self._state_sha = self.k, array_sha(updated)
            self.failed = self._failed_latched = False
        return self

    def save(self, path):
        self._validate()
        path = Path(path)
        metadata = {"schema": "muni-fixed-grid-prefix-v1", "binding": json.loads(self._binding_json),
                    "step": self.k, "u": float(self.grid[self.k]),
                    "total_nfe_budget": self.total_budget, "spent_nfe": 2 * self.k,
                    "remaining_nfe": self.remaining_nfe, "state_sha256": array_sha(self.state),
                    "terminal": self.k == 25}
        with path.open("xb") as handle:
            np.savez_compressed(handle, state=self.state.detach().cpu().numpy(),
                                metadata=np.asarray(json.dumps(metadata, sort_keys=True, allow_nan=False)))
        return {"file": path.name, "bytes": path.stat().st_size,
                "sha256": file_sha(path), "metadata": metadata}

    def restore(self, path, expected_file_sha256):
        self._validate()
        if self.k != 0:
            raise ValueError("Restore into a new cursor only")
        with Path(path).open("rb") as handle:
            payload = handle.read(1048577)
        if len(payload) > 1048576:
            raise ValueError("Checkpoint exceeds the one MiB input cap")
        if hashlib.sha256(payload).hexdigest() != expected_file_sha256:
            raise ValueError("Checkpoint bytes differ from the caller-held digest")
        with zipfile.ZipFile(BytesIO(payload)) as archive:
            entries = archive.infolist()
            if (len(entries) != 2 or {row.filename for row in entries} != {"state.npy", "metadata.npy"}
                    or sum(row.file_size for row in entries) > 262144):
                raise ValueError("Checkpoint NPZ members exceed the finite profile")
        with np.load(BytesIO(payload), allow_pickle=False) as archive:
            raw_metadata, state = archive["metadata"], archive["state"].copy()
            if raw_metadata.shape != () or raw_metadata.dtype.kind != "U":
                raise ValueError("Checkpoint metadata must be one Unicode scalar")
            metadata = json.loads(raw_metadata.item())
        if not isinstance(metadata, dict):
            raise ValueError("Checkpoint metadata object required")
        k = integer(metadata.get("step"), 0, 25, "Checkpoint step")
        for field in ("total_nfe_budget", "spent_nfe", "remaining_nfe"):
            integer(metadata.get(field), 0, 50, field)
        if type(metadata.get("terminal")) is not bool or type(metadata.get("u")) is not float or not math.isfinite(metadata["u"]):
            raise ValueError("Strict terminal and clock metadata types required")
        required = {"schema": "muni-fixed-grid-prefix-v1", "binding": self.binding,
                    "step": k, "u": float(self.grid[k]), "total_nfe_budget": self.total_budget,
                    "spent_nfe": 2 * k, "remaining_nfe": self.total_budget - 2 * k,
                    "state_sha256": array_sha(state), "terminal": k == 25}
        if (json.dumps(metadata, sort_keys=True, allow_nan=False) != json.dumps(required, sort_keys=True, allow_nan=False)
                or 2 * k > self.total_budget or state.dtype != np.float32
                or state.shape != (8, 1, 768) or not np.isfinite(state).all()):
            raise ValueError("Checkpoint identity, clock, geometry or budget mismatch")
        self.state = torch.from_numpy(state)
        self.k = self._expected_step = k
        self._state_sha = array_sha(state)
        return self

    def terminal_output(self):
        self._validate()
        if self.k != 25:
            raise ValueError("Intermediate latent is not a registered terminal output")
        return self.state.squeeze(1).detach().clone()
