"""Pinned existing arrays and STEP600 only; no optimizer, tree or critic forward."""
import hashlib
import json
from pathlib import Path
import stat
import time

import numpy as np
import torch

from cost_trace import finite, need
from model import GENERATOR_SHAPES, JointLowCost


def file_identity(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_input")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode), "ordinary_input")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    after = path.stat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "input_changed_during_hash")
    return dict(bytes=after.st_size, sha256=digest.hexdigest())


def read_arrays(pin, records, role):
    need(file_identity(pin["path"]) == {k: pin[k] for k in ("bytes", "sha256")}, "pinned_array_file:" + role)
    event = dict(role=role, path=pin["path"], returned=False)
    records.append(event)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        with np.load(pin["path"], allow_pickle=False) as archive:
            values = {name: archive[name].copy() for name in archive.files}
        event["arrays"] = {k: dict(shape=list(v.shape), dtype=v.dtype.str, bytes=v.nbytes) for k, v in values.items()}
        need(all(not v.dtype.hasobject for v in values.values()), "no_object_input")
        need(file_identity(pin["path"]) == {k: pin[k] for k in ("bytes", "sha256")}, "array_file_unchanged")
        event["returned"] = True
        return values
    except BaseException as error:
        event.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        event.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)


def raw(value):
    if isinstance(value, torch.Tensor):
        value = value.detach().cpu().numpy()
    return np.ascontiguousarray(value).tobytes()


def model_identity(model):
    result = {}
    for kind, items in (("parameter::", model.named_parameters()), ("buffer::", model.named_buffers())):
        for name, value in items:
            finite(value, name)
            result[kind + name] = dict(shape=list(value.shape), dtype=str(value.dtype),
                                      sha256=hashlib.sha256(raw(value)).hexdigest())
    return result


def load_model(pins, seed, records):
    generator = read_arrays(pins["generator"], records, str(seed) + ":generator")
    actor = read_arrays(pins["actor"], records, str(seed) + ":actor")
    need(set(generator) == set(GENERATOR_SHAPES), "complete_original_generator")
    model = JointLowCost(generator, actor).requires_grad_(False).eval()
    saved = read_arrays(pins["checkpoint"], records, str(seed) + ":STEP600")
    metadata = json.loads(saved["metadata"].tobytes())
    need(metadata["schema"] == "hepta.ndu.selected-checkpoint.v1"
         and metadata["seed"] == seed and metadata["step"] == 600, "exact_STEP600_metadata")
    prefix, parameters = "parameter::model.", dict(model.named_parameters())
    need({k for k in saved if k.startswith(prefix)} == {prefix + k for k in parameters}, "all_STEP600_parameters")
    for name, value in parameters.items():
        actual, expected = value.detach().numpy(), saved[prefix + name]
        need(actual.shape == expected.shape and actual.dtype == expected.dtype and raw(actual) == raw(expected),
             "STEP600_parameter_bits:" + name)
    identities = model_identity(model)
    for name, _ in model.named_buffers():
        need(metadata["buffers"][name] == identities["buffer::" + name], "STEP600_buffer:" + name)
    return model, identities


def set_arm(model, original_alpha, original_beta, c):
    need(type(c) is float and c in (0.0, -10.0, -8.0) and not torch.is_grad_enabled(), "fixed_actor_edit")
    model.alpha.copy_(original_alpha)
    model.beta.copy_(original_beta)
    if c:
        model.alpha[90, 2].add_(c * model.scale[90])
        model.beta[2].add_(c * model.mean[90])
    mask = torch.ones_like(original_alpha, dtype=torch.bool)
    mask[90, 2] = False
    need(raw(model.alpha[mask]) == raw(original_alpha[mask])
         and raw(model.beta[:2]) == raw(original_beta[:2]), "only_two_actor_elements")
    if c == 0:
        need(raw(model.alpha) == raw(original_alpha) and raw(model.beta) == raw(original_beta), "baseline_restored_bits")


def input_rows(pin, records):
    values = read_arrays(pin, records, "public_inputs")
    need(set(values) == {"id", "x"}, "input_array_inventory")
    x, ids = values["x"], values["id"]
    need(x.shape == (10000, 128) and x.dtype == np.float32 and np.isfinite(x).all()
         and ids.shape == (10000,) and ids.dtype == np.int64
         and np.array_equal(ids, np.arange(2000000, 2010000, dtype=np.int64)), "fixed_input_order")
    need(((x >= 0) & (x <= 1)).all() and np.isin(x[:, 64:], [0, 1]).all()
         and (x[:, :64][x[:, 64:] == 0] == 0).all(), "fixed_observation_range")
    return torch.from_numpy(x[:32].astype(np.float64)), ids[:32].copy()


def target_rows(pin, records):
    values = read_arrays(pin, records, "post_return_targets")
    need(set(values) == {"id", "target", "label"}, "target_array_inventory")
    target, label, ids = (values[k] for k in ("target", "label", "id"))
    need(target.shape == (10000, 64) and target.dtype == np.float32 and np.isfinite(target).all()
         and ((target >= 0) & (target <= 1)).all() and label.shape == ids.shape == (10000,)
         and label.dtype == ids.dtype == np.int64 and ((0 <= label) & (label < 10)).all()
         and np.array_equal(ids, np.arange(2000000, 2010000, dtype=np.int64)), "fixed_target_order")
    return target[:32].astype(np.float64), label[:32].copy(), ids[:32].copy()


def saved_batch(pin, ids, records, seed):
    values = read_arrays(pin, records, str(seed) + ":saved_batch")
    need(values["id"].shape == (32,) and values["id"].dtype == np.int64
         and np.array_equal(values["id"], ids), "saved_batch_ids")
    shapes = {"image0": (32, 64), "image_i": (32, 10, 64), "image_ti": (32, 10, 64),
              "physical_p0_probability": (32, 10), "physical_pt_probability": (32, 10, 10),
              "physical_pit_probability": (32, 10, 10)}
    for arm in ("baseline", "edited"):
        shapes.update({arm + "_actor_0_probability": (32, 10, 3),
                       arm + "_actor_1_probability": (32, 10, 10, 3),
                       arm + "_actor_2_probability": (32, 10, 3)})
    for name, shape in shapes.items():
        a = values[name]
        need(a.shape == shape and a.dtype == np.float64 and np.isfinite(a).all()
             and ((0 <= a) & (a <= 1)).all(), "saved_array_layout:" + name)
        if name.endswith("_probability"):
            need((np.abs(a.sum(-1) - 1) <= 2e-13).all(), "saved_probability_mass")
    for arm in ("baseline", "edited"):
        need((values[arm + "_actor_1_probability"][..., 1] == 0).all()
             and (values[arm + "_actor_2_probability"][..., 2] == 0).all(), "saved_legal_menu")
    return values
