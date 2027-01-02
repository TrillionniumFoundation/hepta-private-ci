"""Seven-file, stdlib-only binding for the frozen rank8 train-ray evidence.

This module does no model import, floating matmul, tanh, fitting, or root solve.
Returned bytes/word tuples are immutable snapshots. Its counters cover its own
input reads and validation only; the caller must separately count algebra and
wrapper I/O. Runtime provenance JSON does not require reading prior heldout
numeric results or deserializing either old checkpoint.
"""
from dataclasses import dataclass
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct

NAMES = (
    "INPUT_MANIFEST.json", "speech.train.s16le", "speech.train.valid.u32le",
    "HIDDEN.train.npy", "HIDDEN.train.META.private.json",
    "CANDIDATE.weight.npy", "CANDIDATE.bias.npy",
)
SHAPES = {"HIDDEN.train.npy": (64, 64),
          "CANDIDATE.weight.npy": (4096, 64), "CANDIDATE.bias.npy": (4096,)}
SOURCE_SHA = "e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4"
MANIFEST_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"
TRAIN_ROWS = tuple(block * 64 + offset for block in range(4) for offset in range(16))
MAX_FILE_BYTES = 4 * 1024**2
MAX_PAYLOAD_BYTES = 4 * 1024**2


class Meter:
    """Explicit bounded I/O/decoding counters; never a hardware FLOP claim."""
    def __init__(self):
        self.counts = {
            "files_read": 0, "filesystem_bytes_read": 0, "sha256_bytes": 0,
            "npy_header_bytes_parsed": 0, "binary64_words_validated": 0,
            "pcm_int16_decoded": 0, "length_words_decoded": 0,
            "pcm_padding_values_checked": 0, "pcm_prefix_sha256_bytes": 0,
            "metadata_rows_checked": 0,
        }

    def add(self, key, amount):
        if key not in self.counts or type(amount) is not int or amount < 0:
            raise ValueError("declared nonnegative counter")
        value = self.counts[key] + amount
        if value > 64 * 1024**2:
            raise ValueError("binding counter bound exceeded")
        self.counts[key] = value

    def snapshot(self):
        return dict(self.counts)


def identity(raw):
    if type(raw) is not bytes:
        raise TypeError("immutable byte snapshot required")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def decode_json(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_FILE_BYTES:
        raise ValueError("bounded JSON byte snapshot")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def constant(_):
        raise ValueError("nonfinite JSON constant")
    def finite_float(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("nonfinite JSON float")
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant,
                      parse_float=finite_float)


def pin_valid(pin):
    return (type(pin) is dict and set(pin) == {"bytes", "sha256"}
            and type(pin["bytes"]) is int and 0 < pin["bytes"] <= MAX_FILE_BYTES
            and type(pin["sha256"]) is str and len(pin["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in pin["sha256"]))


def canonical_file(path):
    if type(path) is not str or "\x00" in path:
        raise ValueError("explicit file path")
    p = Path(path)
    if not p.is_absolute() or ".." in p.parts or str(p) != path:
        raise ValueError("canonical absolute file path")
    for item in (p, *p.parents):
        if item.is_symlink():
            raise ValueError("symlink component is not an input")
    return p


def exact_read(path, pin, meter):
    if not pin_valid(pin):
        raise ValueError("exact bounded pin")
    p = canonical_file(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size != pin["bytes"]:
            raise ValueError("exact regular input size")
        parts, count = [], 0
        while count < pin["bytes"] + 1:
            chunk = os.read(fd, min(65536, pin["bytes"] + 1 - count))
            if not chunk:
                break
            parts.append(chunk)
            count += len(chunk)
            meter.add("filesystem_bytes_read", len(chunk))
        after = os.fstat(fd)
    finally:
        os.close(fd)
    meter.add("files_read", 1)
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, k) != getattr(after, k) for k in keys):
        raise ValueError("input changed during read")
    raw = b"".join(parts)
    meter.add("sha256_bytes", len(raw))
    if identity(raw) != pin:
        raise ValueError("input bytes differ from the frozen pin")
    return raw


@dataclass(frozen=True)
class NpyWords:
    shape: tuple
    words: tuple

    def float_values(self):
        """Exact word reinterpretation only; no arithmetic or NumPy import."""
        return tuple(struct.unpack("<d", struct.pack("<Q", word))[0]
                     for word in self.words)


def parse_npy_f64(raw, expected_shape, meter, hidden=False):
    if (type(raw) is not bytes or len(raw) < 12 or len(raw) > MAX_FILE_BYTES
            or raw[:8] != b"\x93NUMPY\x01\x00"):
        raise ValueError("only exact NPY v1 little-endian numeric format")
    header_bytes = struct.unpack("<H", raw[8:10])[0]
    if not 1 <= header_bytes <= 1024 or 10 + header_bytes > len(raw):
        raise ValueError("bounded NPY header")
    header = raw[10:10 + header_bytes]
    if not header.endswith(b"\n"):
        raise ValueError("NPY header newline")
    try:
        node = ast.parse(header.decode("ascii"), mode="eval").body
    except (UnicodeDecodeError, SyntaxError) as exc:
        raise ValueError("literal ASCII NPY header") from exc
    if not isinstance(node, ast.Dict) or len(node.keys) != 3:
        raise ValueError("exact three-key NPY header")
    keys = [ast.literal_eval(key) for key in node.keys]
    if len(set(keys)) != 3 or set(keys) != {"descr", "fortran_order", "shape"}:
        raise ValueError("exact unique NPY header keys")
    value = ast.literal_eval(node)
    shape = value["shape"]
    if (value["descr"] != "<f8" or value["fortran_order"] is not False
            or type(shape) is not tuple or shape != expected_shape
            or any(type(x) is not int or x <= 0 for x in shape)):
        raise ValueError("exact FP64 C-order shape")
    size = 1
    for dimension in shape:
        size *= dimension
    if len(raw) != 10 + header_bytes + size * 8:
        raise ValueError("NPY payload has exact shape with no trailing bytes")
    meter.add("npy_header_bytes_parsed", header_bytes)
    words = tuple(word for (word,) in struct.iter_unpack("<Q", raw[10 + header_bytes:]))
    for word in words:
        meter.add("binary64_words_validated", 1)
        if (word >> 52) & 0x7ff == 0x7ff:
            raise ValueError("nonfinite binary64 input")
        if hidden and (word & ((1 << 63) - 1)) > 0x3ff0000000000000:
            raise ValueError("saved tanh hidden outside [-1,1]")
    return NpyWords(shape=shape, words=words)


def check_bindings(bindings):
    if (type(bindings) is not dict
            or bindings.get("schema") != "hepta.speech-zero-direction-input-bindings.v1"
            or bindings.get("basis_source_freeze_sha256") != SOURCE_SHA
            or set(bindings.get("inputs", {})) != set(NAMES)
            or any(not pin_valid(p) for p in bindings["inputs"].values())
            or bindings["inputs"]["INPUT_MANIFEST.json"]["sha256"] != MANIFEST_SHA
            or bindings.get("train_source_rows") != list(TRAIN_ROWS)
            or bindings.get("exact_input_count") != 7):
        raise ValueError("frozen seven-input interpretation")
    total = sum(p["bytes"] for p in bindings["inputs"].values())
    if total != bindings.get("input_payload_bytes") or total > MAX_PAYLOAD_BYTES:
        raise ValueError("fixed payload bytes")
    provenance = bindings["candidate_provenance"]
    if (provenance.get("selected_ridge") != 1000 or provenance.get("rank") != 8
            or provenance.get("rank8_candidate_adopted") is not False
            or provenance.get("actual_selected") != "silence"
            or provenance.get("prior_result_cv_and_selection_are_frozen_provenance_not_runtime_numeric_inputs") is not True):
        raise ValueError("unadopted rank8 ray is distinct from selected silence")
    if len(bindings.get("original_speech_parameter_identities", {})) != 22:
        raise ValueError("all original speech parameter pins required")


def validate_train_metadata(manifest, meta, pcm_raw, lengths, bindings, meter):
    if (manifest.get("schema") != "hepta.global-ndu-development64-inputs.v1"
            or manifest.get("samples_per_modality_per_split") != 64
            or manifest.get("labels_fed_to_model") is not False
            or manifest.get("labels_used_for_selection") is not False
            or manifest.get("validation_test_previously_exposed") is not True
            or manifest.get("pristine_confirmation") is not False
            or manifest.get("same_semantic_multimodal_context") is not False):
        raise ValueError("unchanged development-only data contract")
    original = bindings["original_fourteen_input_pins"]
    if (set(original) != {"INPUT_MANIFEST.json", *manifest["files"]}
            or manifest["files"] != {k: v for k, v in original.items() if k != "INPUT_MANIFEST.json"}
            or original["INPUT_MANIFEST.json"] != bindings["inputs"]["INPUT_MANIFEST.json"]):
        raise ValueError("original fourteen identities are bound via manifest, not reread")
    train = manifest["speech"]["split_records"]["train"]
    if (train["source_rows"] != list(TRAIN_ROWS)
            or train["pcm_output"] != "speech.train.s16le"
            or train["valid_output"] != "speech.train.valid.u32le"
            or len(train["selected_records"]) != 64):
        raise ValueError("exact original train rows and files")
    if (meta.get("schema") != "hepta.speech-speakerfold-rank8-hidden-cache.v1"
            or meta.get("split") != "train" or meta.get("shape") != [64, 64]
            or meta.get("dtype") != "float64" or meta.get("hidden_file") != "HIDDEN.train.npy"
            or meta.get("hidden_identity") != bindings["inputs"]["HIDDEN.train.npy"]
            or meta.get("input_manifest_sha256") != MANIFEST_SHA
            or meta.get("scientific_source_freeze_sha256") != SOURCE_SHA
            or meta.get("original_checkpoint_identity") != original["speech.pt"]
            or meta.get("original_parameter_identities") != bindings["original_speech_parameter_identities"]
            or meta.get("extraction") != bindings["hidden_extraction"]
            or len(meta.get("rows", [])) != 64):
        raise ValueError("complete hidden provenance")
    for i, (record, row, length) in enumerate(zip(train["selected_records"], meta["rows"], lengths)):
        meter.add("metadata_rows_checked", 1)
        expected = {"local_row": i, "source_row": TRAIN_ROWS[i], "valid_samples": length,
                    "canonical_original_record_sha256": record["canonical_original_record_sha256"],
                    "pcm_prefix_sha256": record["pcm_prefix_sha256"]}
        if (record["source_row"] != TRAIN_ROWS[i] or record["valid_samples"] != length
                or row != expected):
            raise ValueError("train row ordering and original-record linkage")
        prefix = pcm_raw[i * 8192:(i + 1) * 8192]
        meter.add("pcm_prefix_sha256_bytes", len(prefix))
        if hashlib.sha256(prefix).hexdigest() != record["pcm_prefix_sha256"]:
            raise ValueError("raw padded 4096-sample PCM prefix differs")


@dataclass(frozen=True)
class BoundTrain:
    hidden: NpyWords
    weight: NpyWords
    bias: NpyWords
    pcm_int16: tuple
    lengths: tuple
    input_snapshots: tuple

    def snapshot_map(self):
        return dict(self.input_snapshots)


def load_train(paths, bindings, meter):
    check_bindings(bindings)
    if type(paths) is not dict or set(paths) != set(NAMES):
        raise ValueError("only seven explicitly mapped input paths")
    snapshots = tuple((name, exact_read(paths[name], bindings["inputs"][name], meter)) for name in NAMES)
    raw = dict(snapshots)
    manifest = decode_json(raw["INPUT_MANIFEST.json"])
    meta = decode_json(raw["HIDDEN.train.META.private.json"])
    if len(raw["speech.train.valid.u32le"]) != 256 or len(raw["speech.train.s16le"]) != 524288:
        raise ValueError("fixed raw train shapes")
    lengths = struct.unpack("<64I", raw["speech.train.valid.u32le"])
    meter.add("length_words_decoded", 64)
    if any(not 1 <= length <= 4096 for length in lengths):
        raise ValueError("positive bounded original masks")
    pcm = struct.unpack("<262144h", raw["speech.train.s16le"])
    meter.add("pcm_int16_decoded", len(pcm))
    for i, length in enumerate(lengths):
        for value in pcm[i * 4096 + length:(i + 1) * 4096]:
            meter.add("pcm_padding_values_checked", 1)
            if value != 0:
                raise ValueError("nonzero original masked padding")
    validate_train_metadata(manifest, meta, raw["speech.train.s16le"], lengths, bindings, meter)
    arrays = {name: parse_npy_f64(raw[name], shape, meter, hidden=name == "HIDDEN.train.npy")
              for name, shape in SHAPES.items()}
    return BoundTrain(arrays["HIDDEN.train.npy"], arrays["CANDIDATE.weight.npy"],
                      arrays["CANDIDATE.bias.npy"], pcm, lengths, snapshots)


def check_unchanged(paths, bindings, before, meter):
    """Count the second seven-file read; use snapshots, never mutable aliases."""
    expected = before.snapshot_map()
    for name in NAMES:
        after = exact_read(paths[name], bindings["inputs"][name], meter)
        if after != expected[name]:
            raise ValueError("input changed after algebra")
    return True

