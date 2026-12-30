"""Exact original models and prepared train-only batch4. Imported only during qualification."""
import hashlib
import importlib
import io
import json
from pathlib import Path
import struct
import sys

import torch
from prepare_train_batch4 import (FASHION_SUBSET, IMAGE_INDICES, IMAGE_ROWS,
    MODELS, SPEECH_LENGTHS, SPEECH_NAMES, SPEECH_ROWS, SPEECH_SUBSET,
    exact_file, identity)

GROUPS = ("input_encoder", "recurrent_or_mlp_body", "output_decoder")
EXPECTED = {
    "image": dict(allocated=68592, active=66480, group_counts=(928, 6336, 59216),
                  macs=312832, tokens=28, seed=2953),
    "speech": dict(allocated=285024, active=282912, group_counts=(2080, 6336, 274496),
                   macs=925696, tokens=64, seed=2963),
}
DEPENDENCY_PINS = {
    "text_models.py": "a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699",
    "image_reconstruction/image_models.py": "69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa",
    "speech_reconstruction/speech_models.py": "704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344",
}
RAW_SIZES = {"image.batch.u8": 3136, "speech.batch.s16le": 32768, "speech.valid.u32le": 16}
INACTIVE = {
    "stem.blocks.1.gate.weight", "stem.blocks.1.gate.bias",
    "stem.blocks.1.out.weight", "stem.blocks.1.out.bias",
}


def inputs(directory, manifest_sha256):
    directory = Path(directory).resolve()
    path = directory / "INPUT_MANIFEST.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("bounded prepared input manifest required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("prepared input manifest identity")
    manifest = json.loads(raw)
    if (manifest["schema"] != "hepta.content-gradient-batch4-inputs.v1" or
            manifest["is_private"] is not True or manifest["batch"] != 4 or
            manifest["labels_fed_to_model"] is not False or
            manifest["quality_confirmation_set"] is not False):
        raise ValueError("prepared input contract")
    if set(manifest["files"]) != set(MODELS) | set(RAW_SIZES):
        raise ValueError("exact seven prepared files required")
    image, speech = manifest["image"], manifest["speech"]
    if (image["archive"] != dict(bytes=FASHION_SUBSET[0], sha256=FASHION_SUBSET[1]) or
            image["rows"] != list(IMAGE_ROWS) or
            image["official_train_indices"] != list(IMAGE_INDICES) or
            speech["archive"] != dict(bytes=SPEECH_SUBSET[0], sha256=SPEECH_SUBSET[1])):
        raise ValueError("frozen source or image row selection")
    records = speech["records"]
    if (len(records) != 4 or [r["training_row"] for r in records] != list(SPEECH_ROWS) or
            [r["filename"] for r in records] != list(SPEECH_NAMES) or
            [r["valid_samples"] for r in records] != list(SPEECH_LENGTHS)):
        raise ValueError("frozen speech row selection")
    payloads, before = {}, {"INPUT_MANIFEST.json": identity(raw)}
    for name, declaration in manifest["files"].items():
        expected = (declaration["bytes"], declaration["sha256"])
        if name in MODELS and expected != MODELS[name]:
            raise ValueError("original checkpoint/config declared identity")
        if name in RAW_SIZES and expected[0] != RAW_SIZES[name]:
            raise ValueError("prepared batch byte length")
        payloads[name] = exact_file(directory / name, expected)
        before[name] = identity(payloads[name])
    if struct.unpack("<IIII", payloads["speech.valid.u32le"]) != SPEECH_LENGTHS:
        raise ValueError("actual valid lengths")
    for i, row in enumerate(records):
        piece = payloads["speech.batch.s16le"][i * 8192:(i + 1) * 8192]
        if (identity(piece)["sha256"] != row["pcm_prefix_sha256"] or
                piece[row["valid_samples"] * 2:] != b"\0" * ((4096-row["valid_samples"]) * 2)):
            raise ValueError("actual PCM prefix hash or padding")
    return dict(directory=directory, manifest=manifest, payloads=payloads, before=before)


def unchanged_inputs(loaded):
    for name, expected in loaded["before"].items():
        exact_file(loaded["directory"] / name, (expected["bytes"], expected["sha256"]))
    return True


def batch(kind, loaded):
    raw = loaded["payloads"]
    if kind == "image":
        value = torch.frombuffer(bytearray(raw["image.batch.u8"]), dtype=torch.uint8)
        value = value.reshape(4, 28, 28).float().div(255).double()
        lengths = None
        if not bool(((value >= 0) & (value <= 1)).all()):
            raise ValueError("normalized image range")
    elif kind == "speech":
        value = torch.frombuffer(bytearray(raw["speech.batch.s16le"]), dtype=torch.int16)
        value = value.reshape(4, 4096).float().div(32768).double()
        lengths = torch.tensor(SPEECH_LENGTHS, dtype=torch.long)
        if not bool(((value >= -1) & (value < 1)).all()):
            raise ValueError("normalized PCM range")
    else:
        raise ValueError("unknown content kind")
    return value.detach().clone().requires_grad_(True), value.detach().clone(), lengths


def module_types(repo):
    natural = Path(repo).resolve() / "research/ndu_portfolio_continuation_20261229/natural_inputs"
    for relative, digest in DEPENDENCY_PINS.items():
        path = natural / relative
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("original model dependency identity")
    for directory in (natural, natural/"image_reconstruction", natural/"speech_reconstruction"):
        sys.path.insert(0, str(directory))
    image = importlib.import_module("image_models")
    speech = importlib.import_module("speech_models")
    for module, relative in ((image, "image_reconstruction/image_models.py"),
                             (speech, "speech_reconstruction/speech_models.py")):
        if Path(module.__file__).resolve() != natural / relative:
            raise ValueError("unexpected already-imported model module")
    return {"image": image, "speech": speech}, image.pinned_types(repo)


def group(name):
    if name.startswith("stem.input_projection."):
        return "input_encoder"
    return "output_decoder" if name.startswith("decoder.") else "recurrent_or_mlp_body"


def construct(kind, loaded, modules, types):
    config = json.loads(loaded["payloads"][kind + ".config.json"])
    if (config["schema"] != "hepta." + kind + "-reconstruction-checkpoint.v1" or
            config["selected_step"] != 100 or config["seed"] != EXPECTED[kind]["seed"] or
            config["subset_sha256"] != (FASHION_SUBSET if kind == "image" else SPEECH_SUBSET)[1]):
        raise ValueError("exact original selected checkpoint contract")
    expected_pin = MODELS[kind + ".pt"]
    if config["checkpoint"] != dict(file="hcsn_state.pt", bytes=expected_pin[0], sha256=expected_pin[1]):
        raise ValueError("original checkpoint/config binding")
    before_rng = torch.get_rng_state().clone()
    with torch.random.fork_rng(devices=[]):
        model = modules[kind].make_model("hcsn_state", types)
        if model.configuration != config["model"]:
            raise ValueError("original model configuration mismatch")
        state = torch.load(io.BytesIO(loaded["payloads"][kind + ".pt"]),
                           map_location="cpu", weights_only=True)
        expected_state = model.state_dict()
        if not isinstance(state, dict) or set(state) != set(expected_state) or len(state) != 22:
            raise ValueError("original plain state_dict must have exact twenty-two tensors")
        for name, tensor in state.items():
            if (type(tensor) is not torch.Tensor or tensor.device.type != "cpu" or
                    tensor.dtype != torch.float32 or tensor.shape != expected_state[name].shape or
                    not bool(torch.isfinite(tensor).all())):
                raise ValueError("original checkpoint tensor schema: " + name)
        model.load_state_dict(state, strict=True)
        model.double().eval()
    if not torch.equal(before_rng, torch.get_rng_state()):
        raise ValueError("model construction changed global RNG")
    manifest = modules[kind].parameter_manifest(model)
    expected = EXPECTED[kind]
    if (manifest["allocated_parameters"] != expected["allocated"] or
            manifest["active_parameters"] != expected["active"]):
        raise ValueError("active parameter count")
    counts = {key: 0 for key in GROUPS}
    inactive = set()
    for name, value in model.named_parameters():
        if value.dtype != torch.float64 or value.device.type != "cpu":
            raise ValueError("FP64 model copy required")
        if value.requires_grad:
            counts[group(name)] += value.numel()
        else:
            inactive.add(name)
    if tuple(counts[key] for key in GROUPS) != expected["group_counts"] or inactive != INACTIVE:
        raise ValueError("original active/inactive groups changed")
    schema = [dict(name=name, shape=list(tensor.shape), original_dtype="float32",
                   execution_dtype="float64", active=name not in INACTIVE)
              for name, tensor in sorted(model.state_dict().items())]
    return model, dict(original_config=config, actual_state_dict_schema=schema,
                       parameters=manifest, group_counts=counts,
                       execution_dtype="float64", checkpoint_cast_only=True,
                       fixed_initial_boundary=.5, fixed_initial_ready=.5)
