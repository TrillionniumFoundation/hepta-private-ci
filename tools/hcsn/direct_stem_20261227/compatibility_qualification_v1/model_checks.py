"""Actual smoke model accounting and observations; imported after source admission."""
from copy import deepcopy
import hashlib
import math
import numpy as np
import torch

from ..consumer import forward_checked
from ..upstream.model import HCSNBlock
from .evidence import PARAMETERS, canonical, digest


def configure():
    import platform
    if platform.python_version() != "3.12.3" or str(torch.__version__) != "2.9.1+cpu":
        raise RuntimeError("qualification requires Python 3.12.3 / Torch 2.9.1+cpu")
    if torch.version.cuda is not None:
        raise RuntimeError("CPU-only Torch build required")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.backends.cuda.matmul.allow_tf32 = False
    return dict(python=platform.python_version(), torch=str(torch.__version__),
                numpy=np.__version__, device="cpu", dtype="float32",
                torch_threads=torch.get_num_threads(),
                interop_threads=torch.get_num_interop_threads())


def inputs_and_state():
    inputs = (((np.arange(320, dtype=np.int64) % 17) - 8) / 8.).astype("<f4").reshape(2, 5, 32)
    state = []
    j = np.arange(64, dtype=np.int64)[None, :]
    b = np.arange(2, dtype=np.int64)[:, None]
    for layer in range(2):
        state.append(tuple(torch.from_numpy(
            (((j + 3 * layer + 5 * b + 7 * component) % 17) / 16.).astype("<f4"))
            for component in range(2)))
    return inputs, state


def parameter_digest(model):
    rows = []
    for name, parameter in model.named_parameters():
        a = parameter.detach().cpu().numpy()
        rows.append(dict(name=name, shape=list(a.shape), dtype=str(a.dtype),
                         bytes=a.nbytes, sha256=digest(a.tobytes(order="C")),
                         requires_grad=parameter.requires_grad, grad_none=parameter.grad is None))
    return dict(sha256=digest(canonical(rows)), tensors=rows,
                scalars=sum(p.numel() for p in model.parameters()))


def observe(model, meter, evidence):
    evidence.observations += 1
    return dict(parameters=parameter_digest(model), meter=meter.snapshot(),
                cpu_rng_sha256=digest(torch.random.get_rng_state().numpy().tobytes()))


def inventory(model, reader):
    expected_shapes = {"input_projection.weight": (64, 32), "input_projection.bias": (64,)}
    for layer in range(2):
        for site in ("drive", "time", "gate", "out"):
            expected_shapes[f"blocks.{layer}.{site}.weight"] = (64, 64)
            expected_shapes[f"blocks.{layer}.{site}.bias"] = (64,)
    for family in ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN"):
        expected_shapes[f"heads.{family}.weight"] = (4, 64)
        expected_shapes[f"heads.{family}.bias"] = (4,)
    if {name: tuple(p.shape) for name, p in model.named_parameters()} != expected_shapes:
        raise AssertionError("independent smoke parameter layout")
    rows = []
    for name, parameter in model.named_parameters():
        value = parameter.detach().cpu().numpy()
        expected = reader.read_slice(name, 0, parameter.numel())
        if value.dtype != np.dtype("<f4") or value.tobytes() != expected.tobytes():
            raise AssertionError("actual parameter bytes differ: " + name)
        rows.append(dict(name=name, shape=list(value.shape), numel=parameter.numel(),
                         payload_sha256=digest(value.tobytes())))
    if (len(rows) != 32 or sum(r["numel"] for r in rows) != PARAMETERS or
            list(model.named_buffers()) or
            any(p.requires_grad or p.grad is not None or p.device.type != "cpu"
                for p in model.parameters())):
        raise AssertionError("actual parameter inventory")
    return dict(parameters=PARAMETERS, parameter_tensors=32, buffers=0, rows=rows)


class Meter:
    def __init__(self):
        self.totals = dict(root_entries=0, root_completed=0, linear_entries=0,
                          dense_macs=0, cell_updates=0, returned_tensor_bytes=0)
        self.rows = []
        self.handles = []

    def snapshot(self):
        return deepcopy(dict(totals=self.totals, rows=self.rows))

    def attach(self, model, label):
        def root_hook(_module, arguments):
            self.totals["root_entries"] += 1
            self.rows.append(dict(kind="root", label=label, shape=list(arguments[0].shape)))
        self.handles.append(model.register_forward_pre_hook(root_hook))
        for name, module in model.named_modules():
            if isinstance(module, torch.nn.Linear):
                def linear_hook(mod, args, site=name):
                    x = args[0]
                    macs = math.prod(x.shape[:-1]) * mod.in_features * mod.out_features
                    self.totals["linear_entries"] += 1
                    self.totals["dense_macs"] += macs
                    self.rows.append(dict(kind="linear", label=label, site=site, macs=macs))
                self.handles.append(module.register_forward_pre_hook(linear_hook))
            if isinstance(module, HCSNBlock):
                def block_hook(mod, args, site=name):
                    events = math.prod(args[0].shape[:-1]) * mod.config.width
                    self.totals["cell_updates"] += events
                    self.rows.append(dict(kind="block", label=label, site=site, events=events))
                self.handles.append(module.register_forward_pre_hook(block_hook))

    def complete(self, packed):
        self.totals["root_completed"] += 1
        self.totals["returned_tensor_bytes"] += sum(a.nbytes for a in packed.values())

    def detach(self):
        for handle in self.handles:
            handle.remove()
        self.handles.clear()


def pack(output):
    result = dict(hidden=output["hidden"].detach().cpu().numpy().copy(),
                  state=np.stack([[b.detach().cpu().numpy(), a.detach().cpu().numpy()]
                                  for b, a in output["state"]]))
    result.update({"head." + name: value.detach().cpu().numpy().copy()
                   for name, value in output["heads"].items()})
    return result


def actual_hidden_bound(model):
    def array(p): return p.detach().cpu().numpy().astype(np.float64)
    bound = np.abs(array(model.input_projection.weight)).sum(axis=1)
    bound += np.abs(array(model.input_projection.bias))
    for block in model.blocks:
        bound += abs(block.residual_scale) * (
            3.75 * np.abs(array(block.out.weight)).sum(axis=1) + np.abs(array(block.out.bias)))
    return float(bound.max())


def call(model, inputs, state, meter, evidence, label, mode="sequential"):
    evidence.remaining()
    evidence.live["current_call"] = label
    evidence.live["meter"] = meter.totals
    result = forward_checked(model, torch.from_numpy(inputs), state=state, scan_mode=mode)
    packed = pack(result)
    meter.complete(packed)
    artifact = evidence.arrays(label + ".npz", packed)
    state_array = packed["state"]
    finite = all(np.isfinite(value).all() for value in packed.values())
    bounded_state = bool(finite and (state_array >= -3e-6).all() and (state_array <= 1+3e-6).all())
    hidden_bound = actual_hidden_bound(model)
    hidden_ok = bool(finite and hidden_bound <= 8. and
                     np.max(np.abs(packed["hidden"])) <= hidden_bound + 2e-4)
    row = dict(label=label, mode=mode, artifact=artifact, finite=finite,
               state_in_roundoff_box=bounded_state, hidden_within_bound=hidden_ok,
               real_arithmetic_hidden_bound=hidden_bound, meter=meter.snapshot())
    evidence.event("model_call", row)
    if not (bounded_state and hidden_ok):
        raise AssertionError("output/state finite-domain gate")
    return packed, result["state"]


def compare(left, right, *, exact=False):
    if set(left) != set(right):
        raise AssertionError("output fields differ")
    rows = {}
    for name in left:
        a, b = left[name], right[name]
        finite = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        error = np.abs(a.astype(np.float64)-b.astype(np.float64)) if finite else None
        passed = bool(finite and (a.tobytes() == b.tobytes() if exact else
                      np.all(error <= 2e-4 + 2e-5*np.abs(b.astype(np.float64)))))
        rows[name] = dict(passed=passed, maximum_absolute_difference=float(error.max()) if finite else None)
    return dict(passed=all(row["passed"] for row in rows.values()), exact=exact,
                atol=0. if exact else 2e-4, rtol=0. if exact else 2e-5, outputs=rows)


def need(check, label):
    if not check:
        raise AssertionError(label)


def load_bound(directory, label, meter, evidence):
    from ...foundation_20261227.artifacts import CheckpointReader
    from ..consumer import load_direct_stem
    evidence.remaining()
    evidence.live["current_loader"] = label
    evidence.event("loader_enter", dict(label=label, checkpoint=str(directory)))
    model, receipt = load_direct_stem(directory)
    evidence.arrays(label + "_parameters.npz",
                    {name: p.detach().cpu().numpy() for name, p in model.named_parameters()})
    with CheckpointReader(directory, cache_chunks=1) as reader:
        checked = inventory(model, reader)
    meter.attach(model, label)
    evidence.event("loader_complete", dict(label=label, receipt=receipt, inventory=checked))
    return model, receipt, checked


def make_binding(model, receipt):
    from ..session_state_v1 import numerical_profile
    return dict(base_manifest_sha256=receipt["manifest_sha256"],
                consumer_source_sha256=receipt["consumer_source_sha256"], head_edit=None,
                encoder_id="numeric-smoke-formula-v1", preprocess_id="exact-dyadic-input-v1",
                projection_id="direct-input32", generation=0, session_id="direct-compat-smoke-v1",
                state_shape=[2, 2, 64], numerical_profile=numerical_profile(model))
