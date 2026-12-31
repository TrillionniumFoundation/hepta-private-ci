"""Strict custody for the HIA shared linker; contains no ELF output algorithm."""
import ctypes
import hashlib
import json
from pathlib import Path
import sys

from build_kernel import COMPILER_SHA256, REVISION

HERE = Path(__file__).resolve().parent
LIMIT = 1 << 20
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate receipt field: " + key)
        result[key] = value
    return result


class Kernel:
    def __init__(self, hepta, receipt, expected_sha256):
        self.receipt = Path(receipt).resolve(strict=True)
        raw = self.receipt.read_bytes()
        if sha(raw) != expected_sha256:
            raise ValueError("kernel receipt identity differs")
        record = json.loads(raw, object_pairs_hook=unique)
        required = {"schema": "codex.hia.experimental-native-elf-shared-kernel.v1",
                    "status": "built", "revision": REVISION, "compiler_sha256": COMPILER_SHA256,
                    "source_sha256": sha((HERE / "link_shared.hepta").read_bytes()),
                    "contract_sha256": sha((HERE / "contract.json").read_bytes()),
                    "build_driver_sha256": sha((HERE / "build_kernel.py").read_bytes()),
                    "compiler_fixed_point": True, "source_unchanged": True,
                    "image_object_text_equal": True}
        for key, expected in required.items():
            if type(record.get(key)) is not type(expected) or record[key] != expected:
                raise ValueError("kernel receipt differs: " + key)
        generations = record["bootstrap_generations"]
        if len(generations) != 3 or any(row["produced_sha256"] != COMPILER_SHA256 for row in generations):
            raise ValueError("three actual pinned generations required")
        self.record = record
        self.image = self.receipt.parent / record["image_path"]
        self.object = self.receipt.parent / record["object_path"]
        image = self.image.read_bytes()
        if (sha(image) != record["image_sha256"]
                or sha(self.object.read_bytes()) != record["object_sha256"]
                or sha(Path(record["compiler_path"]).read_bytes()) != COMPILER_SHA256):
            raise ValueError("captured kernel or compiler bytes differ")
        sys.path.insert(0, str(Path(hepta).resolve(strict=True)))
        from hepta.hia_json_preflight_native import NativeHiaJsonImage
        self.handle = NativeHiaJsonImage(image, record["image_sha256"])
        self.function = self.handle._entry
        self.function.restype = ctypes.c_uint64
