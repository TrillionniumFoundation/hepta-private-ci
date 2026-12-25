"""Read only the pinned retained bytes required by the two HPCA audit gates.

The mapping is finite. Arbitrary CLI inputs retain bounded regular-file reads.
A missing registered logical input may use its exact carrier; an existing wrong
input never falls back to a different file. No producer or model code executes.
"""
import hashlib
import os
from pathlib import Path
import stat
import zlib

INPUT_ROOT = Path(__file__).resolve().parent
MAX_BYTES = 2 * 1024 * 1024

INPUTS = {
    "ACTUAL_OOD_FORWARD_RESULT.json": {
        "original_bytes": 98459,
        "original_sha256": "3002553ec485b19247f510863e9c78d2cce7747434ad7737f68b7dd3f9a74a2a",
        "storage": "gzip",
        "stored_bytes": 9551,
        "stored_path": "ACTUAL_OOD_FORWARD_RESULT.json.evidence.gz",
        "stored_sha256": "322774bc51b4381c9220ff47de44fc69325906978f76f2dd6e98b9c820a79295"
    },
    "BASE_OUTPUT_PLAN.json": {
        "original_bytes": 2511,
        "original_sha256": "ae4b53e867380d5cd582679612ed0a0970fe89d36eadef19ae7a2b243000b555",
        "storage": "raw",
        "stored_bytes": 2511,
        "stored_path": "chat-native-cpu-evidence-20261112/original-sources-4669280/BASE_OUTPUT_PLAN.json.original",
        "stored_sha256": "ae4b53e867380d5cd582679612ed0a0970fe89d36eadef19ae7a2b243000b555"
    },
    "CHAT_WRAPPER_PLAN.json": {
        "original_bytes": 603,
        "original_sha256": "5ab417097980e4f878d77288d932319bbb6ea31605acd1ca3b801227aeb33f95",
        "storage": "raw",
        "stored_bytes": 603,
        "stored_path": "chat-native-cpu-evidence-20261112/original-sources-4669280/CHAT_WRAPPER_PLAN.json.original",
        "stored_sha256": "5ab417097980e4f878d77288d932319bbb6ea31605acd1ca3b801227aeb33f95"
    },
    "HPCA_V2_OOD_PLAN.json": {
        "original_bytes": 4705,
        "original_sha256": "acb16047e5942d317262ddb8273a2d62e9131e758d6627dcf1c2f42081d98043",
        "storage": "raw",
        "stored_bytes": 4705,
        "stored_path": "chat-native-cpu-evidence-20261112/original-sources-4669280/HPCA_V2_OOD_PLAN.json.original",
        "stored_sha256": "acb16047e5942d317262ddb8273a2d62e9131e758d6627dcf1c2f42081d98043"
    },
    "HPCA_V2_PROCESS_REPLAY_RESULT.json": {
        "original_bytes": 98465,
        "original_sha256": "a5e40b990dc2b02b7c689c3ed5332a0c10348d04f0ee8e6bcc8d49b3b58dcc4b",
        "storage": "gzip",
        "stored_bytes": 9580,
        "stored_path": "HPCA_V2_PROCESS_REPLAY_RESULT.json.evidence.gz",
        "stored_sha256": "6bfb633d997f61c7ff5cec0f43b6b91e7db8f473b04a4b7eb5cfbfb139103f58"
    },
    "chat-native-cpu-evidence-20261112/execution/PREEXECUTION.json": {
        "original_bytes": 20036,
        "original_sha256": "10a68d75e5608b494977eb8d2d923fe908fa74c18e2e0ebd40cb93f39c839d3e",
        "storage": "gzip",
        "stored_bytes": 2634,
        "stored_path": "chat-native-cpu-evidence-20261112/execution/PREEXECUTION.json.evidence.gz",
        "stored_sha256": "bb7d919cd0a62a8fc2488e651eb16fce6b644eaa58f4e44e1f4005ecc919e9a2"
    },
    "chat-native-cpu-evidence-20261112/execution/RESULT.json": {
        "original_bytes": 10904,
        "original_sha256": "93bb1be598d8f5964ce4de890a34a48bfd606be130c2a383b5b9c962dd6c58de",
        "storage": "gzip",
        "stored_bytes": 1984,
        "stored_path": "chat-native-cpu-evidence-20261112/execution/RESULT.json.evidence.gz",
        "stored_sha256": "b3db6c7e4918d65ee1c8bc5ee4a04238f9a9bdf51003e8a2fca58b4ded8fbf1b"
    },
    "chat_wrapper_probe.py": {
        "original_bytes": 9559,
        "original_sha256": "ddd53e863301fdbc58600f7f90c12e153f2217d3fa527be933fc4130607e4d28",
        "storage": "raw",
        "stored_bytes": 9559,
        "stored_path": "chat-native-cpu-evidence-20261112/original-sources-4669280/chat_wrapper_probe.py.original",
        "stored_sha256": "ddd53e863301fdbc58600f7f90c12e153f2217d3fa527be933fc4130607e4d28"
    },
    "native_lora_ood_probe.py": {
        "original_bytes": 12637,
        "original_sha256": "b9f61e8133f67af2d126c3730588c1386efcfb2788259f618e092081c2454af8",
        "storage": "raw",
        "stored_bytes": 12637,
        "stored_path": "chat-native-cpu-evidence-20261112/original-sources-4669280/native_lora_ood_probe.py.original",
        "stored_sha256": "b9f61e8133f67af2d126c3730588c1386efcfb2788259f618e092081c2454af8"
    }
}

def _identity(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_mode, value.st_nlink)


def _relative(value):
    if not isinstance(value, str) or not value or "\\" in value or "\0" in value:
        raise ValueError("noncanonical recorded-input path")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise ValueError("noncanonical recorded-input path")
    return path


def _regular(path, limit):
    if type(limit) is not int or not 0 <= limit <= MAX_BYTES:
        raise ValueError("invalid recorded-input limit")
    path = Path(path).absolute()
    if ".." in path.parts or any(parent.is_symlink() for parent in path.parents):
        raise ValueError("recorded-input parent must be regular")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("recorded input must be a regular single-link file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if _identity(os.fstat(stream.fileno())) != _identity(before):
            raise ValueError("recorded input changed before reading")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if (_identity(after) != _identity(before)
            or _identity(path.lstat()) != _identity(before) or len(data) > limit):
        raise ValueError("recorded input changed or exceeds byte limit")
    return data


def _original(data, binding):
    if (len(data) != binding["original_bytes"]
            or hashlib.sha256(data).hexdigest() != binding["original_sha256"]):
        raise ValueError("recorded original length or checksum mismatch")
    return data


def read_recorded_input(path, *, limit=MAX_BYTES):
    if type(limit) is not int or not 0 <= limit <= MAX_BYTES:
        raise ValueError("invalid recorded-input limit")
    path = Path(path).absolute()
    if ".." in path.parts:
        raise ValueError("noncanonical recorded-input path")
    try:
        relative = path.relative_to(INPUT_ROOT).as_posix()
    except ValueError:
        relative = None
    binding = INPUTS.get(relative)
    if path.exists() or path.is_symlink():
        data = _regular(path, limit)
        return _original(data, binding) if binding else data
    if binding is None:
        raise FileNotFoundError("missing regular input: " + str(path))
    if binding["original_bytes"] > limit:
        raise ValueError("recorded original exceeds requested limit")
    carrier = INPUT_ROOT / _relative(binding["stored_path"])
    stored = _regular(carrier, binding["stored_bytes"])
    if (len(stored) != binding["stored_bytes"]
            or hashlib.sha256(stored).hexdigest() != binding["stored_sha256"]):
        raise ValueError("recorded carrier length or checksum mismatch")
    if binding["storage"] == "raw":
        data = stored
    elif binding["storage"] == "gzip":
        decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            data = decoder.decompress(stored, binding["original_bytes"] + 1)
        except zlib.error as error:
            raise ValueError("invalid recorded gzip") from error
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError("truncated, oversized or concatenated recorded gzip")
    else:
        raise ValueError("unsupported recorded-input storage")
    return _original(data, binding)
