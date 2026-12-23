"""Pinned existing model, public input and post-return saved-array reads."""
import hashlib
import json
from pathlib import Path
import stat
import time
import numpy as np
import torch
from forward_ledger import finite, need
from model import GENERATOR_SHAPES, JointLowCost
from exact_law import SHAPES

SEEDS = (7103, 8207, 9301)
C_HEX = {7103: "-0x1.a588bc2868952p-1", 8207: "-0x1.9758540a79b68p-1",
         9301: "-0x1.9f23b7b4f91c1p-1"}


def identity_file(path):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p, "canonical_input")
    a = p.stat()
    need(stat.S_ISREG(a.st_mode), "ordinary_input")
    digest = hashlib.sha256()
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    b = p.stat()
    need(all(getattr(a, k) == getattr(b, k) for k in
             ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_input_identity")
    return dict(bytes=b.st_size, sha256=digest.hexdigest())


def pinned(pin):
    need(identity_file(pin["path"]) == {k: pin[k] for k in ("bytes", "sha256")}, "input_pin")
    return Path(pin["path"])


def read_json(pin, limit=2097152):
    p = pinned(pin)
    need(pin["bytes"] <= limit, "bounded_json")
    with p.open("rb") as stream:
        value = stream.read(limit + 1)
    need(len(value) == pin["bytes"], "complete_json")
    result = json.loads(value)
    pinned(pin)
    return result


def arrays(pin, records, role, names=None, inventory=None):
    event = dict(role=role, path=pin["path"], returned=False, opened=False)
    records.append(event)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        p = pinned(pin)
        with np.load(p, allow_pickle=False) as archive:
            event["opened"] = True
            need(len(archive.files) == len(set(archive.files)), "unique_npz_members")
            if inventory is not None:
                need(set(archive.files) == set(inventory), "npz_inventory")
            chosen = list(archive.files) if names is None else list(names)
            need(len(chosen) == len(set(chosen)) and set(chosen) <= set(archive.files), "selected_npz_members")
            values = {n: archive[n].copy() for n in chosen}
        event["selected"] = {k: dict(shape=list(v.shape), dtype=v.dtype.str, bytes=v.nbytes) for k, v in values.items()}
        need(all(not v.dtype.hasobject for v in values.values()), "no_object_array")
        pinned(pin)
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
    for prefix, members in (("parameter::", model.named_parameters()), ("buffer::", model.named_buffers())):
        for name, value in members:
            finite(value, name)
            result[prefix + name] = dict(shape=list(value.shape), dtype=str(value.dtype),
                                        sha256=hashlib.sha256(raw(value)).hexdigest())
    return result


def load_model(pins, seed, records):
    generator = arrays(pins["generator"], records, str(seed) + ":generator")
    actor = arrays(pins["actor"], records, str(seed) + ":actor")
    need(set(generator) == set(GENERATOR_SHAPES), "generator_inventory")
    model = JointLowCost(generator, actor).requires_grad_(False).eval()
    saved = arrays(pins["checkpoint"], records, str(seed) + ":STEP600")
    metadata = json.loads(saved["metadata"].tobytes())
    need(metadata["schema"] == "hepta.ndu.selected-checkpoint.v1"
         and metadata["seed"] == seed and metadata["step"] == 600, "STEP600_identity")
    parameters, prefix = dict(model.named_parameters()), "parameter::model."
    need({k for k in saved if k.startswith(prefix)} == {prefix + k for k in parameters}, "complete_parameters")
    for name, value in parameters.items():
        expected = saved[prefix + name]
        need(value.shape == expected.shape and value.detach().numpy().dtype == expected.dtype
             and raw(value) == raw(expected), "STEP600_bits:" + name)
    identity = model_identity(model)
    for name, _ in model.named_buffers():
        need(metadata["buffers"][name] == identity["buffer::" + name], "STEP600_buffer:" + name)
    return model, identity, metadata

class Arms:
    def __init__(self, model, seed, proposal_pin):
        proposal = read_json(proposal_pin, 150000)
        need(seed in SEEDS and type(proposal["c"]) is float and proposal["c_hex"] == C_HEX[seed]
             and proposal["c"].hex() == C_HEX[seed], "exact_saved_V3_c")
        self.model, self.c = model, proposal["c"]
        self.alpha, self.beta = model.alpha.detach().clone(), model.beta.detach().clone()
        self.original, self.edited, self.calls = model_identity(model), None, 0

    def __call__(self, arm):
        need(arm in ("baseline", "edited") and not torch.is_grad_enabled()
             and not self.model.training and not any(p.requires_grad for p in self.model.parameters()), "frozen_arm")
        c = self.c if arm == "edited" else 0.0
        model = self.model
        model.alpha.copy_(self.alpha)
        model.beta.copy_(self.beta)
        if c:
            model.alpha[90, 2].add_(c * model.scale[90])
            model.beta[2].add_(c * model.mean[90])
        mask = torch.ones_like(self.alpha, dtype=torch.bool)
        mask[90, 2] = False
        need(raw(model.alpha[mask]) == raw(self.alpha[mask]) and raw(model.beta[:2]) == raw(self.beta[:2]),
             "only_two_actor_elements")
        observed = model_identity(model)
        keep = lambda v: {k: x for k, x in v.items() if k not in ("parameter::alpha", "parameter::beta")}
        need(keep(observed) == keep(self.original), "other_model_bytes")
        if arm == "baseline":
            need(observed == self.original, "baseline_restoration")
        elif self.edited is None:
            self.edited = observed
        else:
            need(observed == self.edited, "same_V3_edit_each_time")
        self.calls += 1
        return observed


def public_rows(pin, records):
    data = arrays(pin, records, "public_x_id", ("x", "id"), ("x", "id", "target", "label"))
    x, ids = data["x"], data["id"]
    need(x.shape == (512, 128) and x.dtype == np.float32 and np.isfinite(x).all()
         and ids.shape == (512,) and ids.dtype == np.int64 and len(set(ids.tolist())) == 512, "public_layout")
    need(((0 <= x) & (x <= 1)).all() and np.isin(x[:, 64:], (0, 1)).all()
         and (x[:, :64][x[:, 64:] == 0] == 0).all(), "public_observation")
    return torch.from_numpy(x.astype(np.float64)), ids


def target_rows(pin, records, witnesses):
    need(len(witnesses) == 30 and all(w["complete"] for w in witnesses), "targets_only_after_30_returns")
    data = arrays(pin, records, "post_return_target_label", ("target", "label"), ("x", "id", "target", "label"))
    target, label = data["target"], data["label"]
    need(target.shape == (512, 64) and target.dtype == np.float32 and np.isfinite(target).all()
         and ((0 <= target) & (target <= 1)).all() and label.shape == (512,) and label.dtype == np.int64
         and ((0 <= label) & (label < 10)).all(), "target_layout")
    return target.astype(np.float64), label


def saved_batch(pin, ids, records, seed, start):
    names = ["ids", "quality", "reward"] + [n + "_probability" for n in SHAPES]
    names += [n + "_logits" for n in SHAPES if "_actor_" in n] + [n + "_counts" for n in SHAPES] + ["valid"]
    need(len(names) == 28 and Path(pin["path"]).name == "BATCH_" + str(start).zfill(3) + ".npz", "old_batch_roles")
    data = arrays(pin, records, str(seed) + ":V3_batch:" + str(start), names)
    need(data["ids"].shape == (32,) and data["ids"].dtype == np.int64
         and np.array_equal(data["ids"], ids[start:start + 32]), "old_batch_input_order")
    need(data["valid"].shape == (2, 2, 32) and data["valid"].dtype == np.bool_ and data["valid"].all(), "V3_valid_rows")
    for name in ("quality", "reward"):
        value = data[name]
        need(value.shape == (32, 320) and value.dtype == np.float64 and np.isfinite(value).all(), "old_" + name)
    need(((0 <= data["quality"]) & (data["quality"] <= 1)).all(), "old_quality_range")
    for name, shape in SHAPES.items():
        for kind in ("probability", "counts", "logits") if "_actor_" in name else ("probability", "counts"):
            value = data[name + "_" + kind]
            dtype = np.int64 if kind == "counts" else np.float64
            need(value.shape == (32,) + shape and value.dtype == dtype and np.isfinite(value).all(), "old_node_layout")
            if kind in ("probability", "counts"):
                need((value >= 0).all() and (value <= ((1 << 52) if kind == "counts" else 1)).all(), "old_node_range")
    for arm in ("baseline", "edited"):
        for family, slot in (("_actor_1", 1), ("_actor_2", 2)):
            for kind in ("probability", "counts"):
                need((data[arm + family + "_" + kind][..., slot] == 0).all(), "old_used_action_zero")
    return data


