"""Load the already supplied private files under their original manifest."""
import json
from pathlib import Path
import struct
import sys

import torch
from state_codec import tree_digest

from .common import digest, read_file
from .contract import need, MANIFEST_SHA, CHECKPOINTS, INPUTS
from .input_profile import exact_file


class PrivateInputs:
    def __init__(self, root, m):
        self.root, self.m, self.raw = Path(root), m, {}
        self.manifest_sha = MANIFEST_SHA
        manifest_size, manifest_sha = exact_file("INPUT_MANIFEST.json")
        need(manifest_sha == MANIFEST_SHA, "SAME_ORIGINAL_MANIFEST")
        raw = read_file(self.root / "INPUT_MANIFEST.json", manifest_size, m,
                        "private_manifest", manifest_sha, manifest_size)
        m.record("input-manifest", raw, manifest_size)
        def manifest():
            value = json.loads(raw)
            need(type(value) is dict
                 and value.get("schema") == "hepta.real-forward-private-inputs.v1"
                 and type(value.get("models")) is dict
                 and set(value["models"]) == {"text", "image", "speech"}
                 and value.get("same_context_multimodal_claim") is False
                 and type(value.get("files")) is dict
                 and len(value["files"]) <= 256, "ORIGINAL_PRIVATE_MANIFEST")
            return value
        self.manifest = m.step("private_manifest", 32768, manifest)
        self.parents, self.configs, self.file_records = {}, {}, []
        for kind in ("image", "speech"):
            row = self.manifest["models"][kind]
            need(type(row) is dict and row.get("checkpoint_sha256") == CHECKPOINTS[kind]
                 and type(row.get("selected_step")) is int and row["selected_step"] == 100
                 and row.get("selected_trained") is True, "ORIGINAL_TRAINED_PARENT")
            self.parents[kind] = self.read(row["checkpoint_file"], 4 << 20)
            need(digest(self.parents[kind]) == CHECKPOINTS[kind], "PARENT_CHECKPOINT")
            conf = self.read(row["configuration_file"], 32768)
            self.configs[kind] = m.step("private_manifest", 32768,
                                      lambda conf=conf: json.loads(conf))
        image = self.read("image.pixels.u8", 784)
        speech = self.read("speech.pcm.s16le", 8192)
        valid = self.read("speech.valid.u32le", 4)
        need((len(image), len(speech), len(valid)) == (784, 8192, 4),
             "ORIGINAL_INPUT_LENGTHS")
        def convert():
            need(sys.byteorder == "little", "LITTLE_ENDIAN_F32")
            n = struct.unpack("<I", valid)[0]
            need(1 <= n <= 4096, "VALID_SPEECH_PREFIX")
            values = dict(
                image=torch.frombuffer(bytearray(image), dtype=torch.uint8)
                    .reshape(1, 28, 28).float().div(255),
                speech=dict(waveforms=torch.frombuffer(bytearray(speech), dtype=torch.int16)
                    .reshape(1, 4096).float().div(32768),
                    lengths=torch.tensor((n,), dtype=torch.int64)))
            need(all(tree_digest(values[k]) == INPUTS[k] for k in INPUTS),
                 "EXACT_FROZEN_INPUT_WORDS")
            return values, n
        self.values, self.valid_count = m.step("inputs", 65536, convert)

    def read(self, name, cap):
        need(type(name) is str and name == Path(name).name and name not in ("", ".", "..")
             and name in self.manifest["files"], "PRIVATE_FILE_WHITELIST")
        row = self.manifest["files"][name]
        need(type(row) is dict and type(row.get("bytes")) is int
             and 0 < row["bytes"] <= cap and type(row.get("sha256")) is str,
             "PRIVATE_FILE_DECLARED_CAP")
        size, sha = exact_file(name, row)
        need(size <= cap, "ORIGINAL_PRIVATE_CAP_STILL_APPLIES")
        raw = read_file(self.root / name, size, self.m, "private_file", sha, size)
        self.raw[name] = raw
        self.file_records.append(dict(name=name, bytes=len(raw), sha256=digest(raw)))
        self.m.record("private-" + str(len(self.file_records)), raw, size)
        return raw

    def check_values(self):
        def check():
            need(all(tree_digest(self.values[k]) == INPUTS[k] for k in INPUTS),
                 "TARGET_WORDS_UNCHANGED")
            need(int(self.values["speech"]["lengths"].item()) == self.valid_count,
                 "SPEECH_PREFIX_UNCHANGED")
        self.m.step("inputs", 65536, check)
