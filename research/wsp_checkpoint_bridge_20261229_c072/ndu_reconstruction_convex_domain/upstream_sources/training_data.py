"""Load the fixed development64 raw bytes; labels never enter a model Tensor."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import torch
from training_models import KINDS, tensor_identity

SPLITS = ("train", "validation", "test")
CONTRACT = dict(bytes=12505, sha256="1d7933aac3669a93c066ee91668c2eba8a16e6f64deb1969376530dc1d53dc6e")
PREPARE_FREEZE = "8bd42e53764d6d9d87cb26f511cbc37162248053f9c0c570392a774a0b92c4fe"
MODEL_PINS = {
    "image.pt": (282357, "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185"),
    "image.config.json": (1267, "15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"),
    "speech.pt": (1148085, "3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018"),
    "speech.config.json": (1388, "d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"),
}
SPEECH_TRAIN_ROWS = tuple(block * 64 + offset for block in range(4) for offset in range(16))


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def exact(path, expected, maximum=4 * 1024 * 1024):
    path = Path(path)
    if (set(expected) != {"bytes", "sha256"} or type(expected["bytes"]) is not int
            or not 0 < expected["bytes"] <= maximum or path.is_symlink()
            or not path.is_file() or path.stat().st_size != expected["bytes"]):
        raise ValueError("bounded exact input file")
    raw = path.read_bytes()
    if identity(raw) != expected:
        raise ValueError("input identity mismatch: " + str(path))
    return raw


def flat_tensors(dataset):
    result = {}
    for kind in KINDS:
        for name, value in dataset[kind].items():
            if isinstance(value, torch.Tensor):
                result[kind + "." + name] = value
    return result


def keys(split, dataset):
    return tuple(kind + "." + split + ".row." + str(row)
                 for kind in KINDS for row in dataset[kind]["rows"])


def load(directory, manifest_sha256):
    root = Path(directory).resolve()
    if root.is_symlink() or not root.is_dir() or sys.byteorder != "little":
        raise ValueError("regular input directory on little-endian host")
    path = root / "INPUT_MANIFEST.json"
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 262144:
        raise ValueError("bounded prepared input manifest")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("externally frozen prepared manifest")
    manifest = json.loads(raw)
    if (manifest["schema"] != "hepta.global-ndu-development64-inputs.v1"
            or manifest["data_contract"] != CONTRACT
            or manifest["source_freeze_sha256"] != PREPARE_FREEZE
            or manifest["samples_per_modality_per_split"] != 64
            or manifest["is_private"] is not True
            or manifest["labels_used_for_selection"] is not False
            or manifest["labels_fed_to_model"] is not False
            or manifest["heldout_kind"] != "development_heldout"
            or manifest["pristine_confirmation"] is not False
            or manifest["validation_test_previously_exposed"] is not True
            or manifest["same_semantic_multimodal_context"] is not False
            or manifest["selection_fixed_before_new_training"] is not True
            or manifest["sample_selection_depends_on_metrics"] is not False
            or manifest["original_checkpoints_unchanged"] is not True):
        raise ValueError("fixed development data interpretation")
    sizes = dict((name, pin[0]) for name, pin in MODEL_PINS.items())
    for split in SPLITS:
        sizes.update({f"image.{split}.u8": 50176,
                      f"speech.{split}.s16le": 524288,
                      f"speech.{split}.valid.u32le": 256})
    if set(manifest["files"]) != set(sizes) or len(sizes) != 13:
        raise ValueError("exact thirteen non-manifest inputs")
    before, payloads = {"INPUT_MANIFEST.json": identity(raw)}, {}
    for name, declared in manifest["files"].items():
        if declared["bytes"] != sizes[name]:
            raise ValueError("prepared input shape")
        if name in MODEL_PINS and (declared["bytes"], declared["sha256"]) != MODEL_PINS[name]:
            raise ValueError("original checkpoint/config identity")
        payloads[name] = exact(root / name, declared)
        before[name] = identity(payloads[name])
    if ({p.name for p in root.iterdir()} != set(before)
            or sum(row["bytes"] for row in before.values()) > 8 * 1024 * 1024):
        raise ValueError("fourteen-file inclusive input contract")
    datasets = {}
    for split in SPLITS:
        irow = manifest["image"]["split_records"][split]
        srow = manifest["speech"]["split_records"][split]
        expected_srows = SPEECH_TRAIN_ROWS if split == "train" else tuple(range(64))
        if (tuple(irow["source_rows"]) != tuple(range(64))
                or tuple(srow["source_rows"]) != expected_srows
                or irow["output"] != f"image.{split}.u8"
                or srow["pcm_output"] != f"speech.{split}.s16le"
                or srow["valid_output"] != f"speech.{split}.valid.u32le"):
            raise ValueError("fixed sample row and byte-file ordering")
        image = torch.frombuffer(bytearray(payloads[f"image.{split}.u8"]), dtype=torch.uint8)
        image = image.reshape(64, 28, 28).float().div(255).double()
        speech = torch.frombuffer(bytearray(payloads[f"speech.{split}.s16le"]), dtype=torch.int16)
        speech = speech.reshape(64, 4096).float().div(32768).double()
        lengths = torch.tensor(struct.unpack("<64I", payloads[f"speech.{split}.valid.u32le"]),
                               dtype=torch.int64)
        if (not bool(((image >= 0) & (image <= 1)).all())
                or not bool(((speech >= -1) & (speech < 1)).all())
                or not bool(((lengths > 0) & (lengths <= 4096)).all())):
            raise ValueError("normalized original pixel/PCM support")
        mask = torch.arange(4096)[None, :] < lengths[:, None]
        if not bool((speech[~mask] == 0).all()):
            raise ValueError("original zero padding")
        if len(srow["selected_records"]) != 64:
            raise ValueError("complete selected speech records")
        for i, record in enumerate(srow["selected_records"]):
            if record["source_row"] != expected_srows[i] or record["valid_samples"] != int(lengths[i]):
                raise ValueError("per-example source row/length binding")
        datasets[split] = dict(
            image=dict(source=image.detach(), target=image.detach().clone(), lengths=None,
                       rows=tuple(range(64))),
            speech=dict(source=speech.detach(), target=speech.detach().clone(), lengths=lengths,
                        rows=expected_srows))
    normalized = {split: {name: tensor_identity(p) for name, p in flat_tensors(data).items()}
                  for split, data in datasets.items()}
    return dict(directory=root, manifest=manifest, before=before, payloads=payloads,
                datasets=datasets, normalized_identities=normalized)


def unchanged(loaded):
    for name, expected in loaded["before"].items():
        exact(loaded["directory"] / name, expected)
    current = {split: {name: tensor_identity(p) for name, p in flat_tensors(data).items()}
               for split, data in loaded["datasets"].items()}
    if current != loaded["normalized_identities"]:
        raise ValueError("normalized dataset content changed")
    return True
