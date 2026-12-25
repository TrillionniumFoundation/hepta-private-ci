"""Same STEP600 model construction and data semantics with bounded in-memory NPZ reads."""
import hashlib
import numpy as np
import torch
from e96_arithmetic import need
from e96_arrays import identical, npz, raw
from e96_input_io import strict_json
from model import GENERATOR_SHAPES, JointLowCost
from pinned_inputs import model_identity


def identity(value):
    array = value.detach().numpy() if isinstance(value, torch.Tensor) else value
    return dict(shape=list(array.shape), dtype=array.dtype.str,
                sha256=hashlib.sha256(raw(array)).hexdigest())


def training(reader):
    data = npz(reader, "data", ("x","id","target","label"))
    x, ids, target, label = (data[k] for k in ("x","id","target","label"))
    need(x.shape == (512,128) and x.dtype == np.float32 and np.isfinite(x).all()
         and ((x >= 0) & (x <= 1)).all() and np.isin(x[:,64:], (0,1)).all()
         and (x[:,:64][x[:,64:] == 0] == 0).all(), "same_public_observation")
    need(ids.shape == label.shape == (512,) and ids.dtype == label.dtype == np.int64
         and len(set(ids.tolist())) == 512 and ((label >= 0) & (label < 10)).all(),
         "same_training_ID_and_label_domain")
    need(target.shape == (512,64) and target.dtype == np.float32 and np.isfinite(target).all()
         and ((target >= 0) & (target <= 1)).all(), "same_training_teacher_domain")
    return dict(public=torch.from_numpy(x.astype(np.float64)), ids=ids.copy(),
                targets=target.astype(np.float64), labels=label.copy())


def admitted_model(reader, seed, saved_cost):
    key = str(seed) + "/model/"
    generator, actor = npz(reader, key+"generator"), npz(reader, key+"actor")
    need(set(generator) == set(GENERATOR_SHAPES), "same_generator_inventory")
    model = JointLowCost(generator, actor).requires_grad_(False).eval()
    saved = npz(reader, key+"checkpoint")
    metadata = strict_json(saved["metadata"].tobytes())
    need(metadata["schema"] == "hepta.ndu.selected-checkpoint.v1"
         and type(metadata["seed"]) is int and metadata["seed"] == seed
         and type(metadata["step"]) is int and metadata["step"] == 600, "original_STEP600")
    parameters, prefix = dict(model.named_parameters()), "parameter::model."
    need({k for k in saved if k.startswith(prefix)} == {prefix+k for k in parameters},
         "same_complete_checkpoint_parameters")
    for name, value in parameters.items():
        expected = saved[prefix+name]
        actual = value.detach().numpy()
        need(actual.shape == expected.shape and actual.dtype == expected.dtype
             and raw(actual) == raw(expected), "same_STEP600_parameter_words:" + name)
    original = model_identity(model)
    for name, _ in model.named_buffers():
        need(identical(metadata["buffers"][name], original["buffer::"+name]),
             "same_STEP600_buffer:" + name)
    need(len(original) == 21 and identical(original, saved_cost["model_roles"]["original_identity"]),
         "all_twenty_one_saved_cost_model_roles")
    pin = reader.pins[key+"checkpoint"]
    need(saved_cost["model_roles"]["STEP600_whole_file_identity"]
         == {k:pin[k] for k in ("bytes","sha256")}, "same_cost_STEP600_pin")
    bias = model.theta["image_refiner__2__bias"]
    need([float(v).hex() for v in bias.detach()] == saved_cost["original_bias_hex"],
         "same_original_64_bias_words")
    weight = model.theta["image_refiner__2__weight"]
    need(tuple(weight.shape) == (64,32) and not weight.requires_grad
         and identity(weight)["sha256"] == original["parameter::theta.image_refiner__2__weight"]["sha256"],
         "same_original_fixed_output_weight")
    source = dict(parameter="theta.image_refiner__2__weight", identity=identity(weight),
        full_model_identity=original, STEP600={k:pin[k] for k in ("bytes","sha256")},
        scope="Existing original STEP600; parameter values unchanged. This weight anchors the new cost columns.")
    reader.checkpoint()
    return model, original, source
