"""Separate observation admission and reward-target access for the saved bank."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
import torch
import neural_media_codecs as codec
from memory_codec import admit

BANK_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"


@dataclass(frozen=True)
class Observation:
    index: int
    split: str
    embedding: torch.Tensor
    mask: torch.Tensor
    memories: tuple


class Bank:
    def __init__(self, root):
        self.root = Path(root)
        raw = (self.root/"BANK_MANIFEST.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != BANK_SHA:
            raise ValueError("Original completed bank manifest required")
        self.manifest = json.loads(raw)
        if (self.manifest["schema"] != "epic16-neural-media-bank-v1"
                or self.manifest["actual_forward_count"] != 64
                or self.manifest["first12_synthetic_rows_used"] != 0
                or self.manifest["model_parameters_changed"] is not False
                or len(self.manifest["packets"]) != 16):
            raise ValueError("Original natural four-modality bank contract")
        self.reads = []
        self.identities = {}

    def take(self, descriptor, cap, kind, index):
        name = descriptor["name"]
        relative = Path(name)
        if (relative.is_absolute() or ".." in relative.parts or str(relative) != name
                or set(descriptor) != {"name", "bytes", "sha256"}):
            raise ValueError("Exact canonical relative bank descriptor")
        path = self.root/relative
        if any(p.is_symlink() for p in (path, *path.parents)) or not 0 <= descriptor["bytes"] <= cap:
            raise ValueError("Bounded regular private-bank input")
        raw = path.read_bytes()
        if len(raw) != descriptor["bytes"] or hashlib.sha256(raw).hexdigest() != descriptor["sha256"]:
            raise ValueError("Saved bank bytes changed")
        self.identities[name] = dict(descriptor)
        self.reads.append({"kind": kind, "context": index, "sha256": descriptor["sha256"]})
        return raw

    def selected(self, split):
        if split not in ("train", "eval"):
            raise ValueError("Development split required")
        rows = tuple((i, p) for i, p in enumerate(self.manifest["packets"]) if p["split"] == split)
        if tuple(i for i, _ in rows) != tuple(range(8, 16) if split == "train" else range(8)):
            raise ValueError("Complete fixed original split, without exclusions")
        return rows

    def observations(self, split):
        result = []
        for index, packet in self.selected(split):
            if packet["mask"] != [1, 1, 1, 1] or len(packet["inputs"]) != 4:
                raise ValueError("Four original present observations")
            memories = tuple(admit(m, self.take(d, codec.PAYLOAD_CAP, "observation", index))
                             for m, d in enumerate(packet["inputs"]))
            raw = self.take(packet["embedding"], 12288, "embedding", index)
            numbers = struct.unpack("<3072f", raw)
            embedding = torch.tensor(numbers, dtype=torch.float32).reshape(4, 768)
            if not bool(torch.isfinite(embedding).all()) or len(packet["encoder_rows"]) != 4:
                raise ValueError("Finite saved four-modality features")
            for mode, row in enumerate(packet["encoder_rows"]):
                if (row["modality"] != codec.MODES[mode]
                        or row["input_sha256"] != memories[mode].sha256
                        or row["unit_f32_sha256"] != hashlib.sha256(raw[3072*mode:3072*(mode+1)]).hexdigest()
                        or abs(sum(v*v for v in numbers[768*mode:768*(mode+1)])-1) > 1e-4):
                    raise ValueError("Actual saved encoder-to-observation linkage")
            result.append(Observation(index, split, embedding, torch.ones(4, dtype=torch.float32), memories))
        return tuple(result)

    def reward_targets(self, split):
        """Call only after the corresponding target-free trees were generated."""
        return tuple(tuple(codec.decode(mode, self.take(d, codec.PAYLOAD_CAP, "reward-target", index))
                           for mode, d in enumerate(packet["targets"])) for index, packet in self.selected(split))

    def postcheck(self):
        if hashlib.sha256((self.root/"BANK_MANIFEST.json").read_bytes()).hexdigest() != BANK_SHA:
            raise ValueError("Bank manifest changed")
        for name, descriptor in self.identities.items():
            raw = (self.root/name).read_bytes()
            if len(raw) != descriptor["bytes"] or hashlib.sha256(raw).hexdigest() != descriptor["sha256"]:
                raise ValueError("Used private input changed")
