"""Compose the exact historical stores without changing a numerical kernel."""
from dataclasses import asdict
import hashlib
from pathlib import Path
import struct
import sys

import torch

from durable_state_v1.budget_types import Binding
from joint_real_forward_v1 import joint_bridge
from joint_state_v1 import joint_owner
from model_store import ModelStore
from real_adapters import NeuralAdapter
from state_codec import tree_digest
from video_adapter import VideoAdapter
from video_store import VideoStore

from . import four_contract as contract

THREE_GENERATION = "30da62fb1311a4486248bd25f20bbd314efd26690ac1c6172a36a302ed650366"
VIDEO_GENERATION = "cb70ff78a3638f53704692c3cda0a39de12eff7b0109273557e9321df366f77f"
THREE_MANIFEST = "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
VIDEO_MANIFEST = "622c9c8787fee289f9e1d86228947e474b2379ccd627c62b17da8030b6f96407"
VIDEO_MODEL_RELATIVE = "research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/original_video_v2/patch_models.py"
INPUT_DIGESTS = {
    "text": "ea9807c035aae281a9e71522aade8306de9c174babcc6cc6779ac3f4e71a10ed",
    "image": "091a076d33f70403c1e42e65b908d46c9420d7cc0bf3a14708643cb27906ef3d",
    "speech": "df526ae97249b368007cf649fc7fb3fb7fb4783e6c2f7cb8feaf3a3422645ce2",
    "video": "8eeb064d89ef451ebcb38fd8f70d003c0e03088404c83e87498b1fc42ae2c402",
}
FROZEN_IMPORTS = {
    "model_store": "35f88418ea27ba8dfe3c3ebb325616ca5f0f8427a1428ad69acefc348aa47825",
    "real_adapters": "1e1bfd763ff259093c9e8bccf50230dfa4c53706335c526059afb7b35fe4000f",
    "state_codec": "41ddfda5397c239081b800cba5bd2fe51b69182c04ae72e1f287504c180d70e4",
    "video_adapter": "6e00ef92abd2de9d0e09691febfa9e52441ff5fa5e56e078068eb45029f50edf",
    "video_store": "073c396f79b4f1b79f684685959c5a35a2d0af8275ccaedf25ec805d2afeef2f",
    "joint_real_forward_v1.joint_bridge": "fd5521cbe54d61a39e71b2fd38f7c7dfa068aa1bba7efdb0c02df45f4d6cd734",
    "joint_state_v1.joint_owner": "1e329e0813a0fc386aa61137c19d32e666e6b4093fe31d393c3786317a86e35d",
    "durable_state_v1.budget_types": "4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc",
    "durable_real_forward_v1.durable_bridge": "2cf30594196dd9ed62cd88af617e28698662923f5189182f54a7f5c069fc4bbd",
}


def source_identity():
    files = ("__init__.py", "four_contract.py", "four_registry.py", "functional_joint.py")
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in files}


def verify_frozen_imports():
    for name, expected in FROZEN_IMPORTS.items():
        module = sys.modules.get(name)
        if module is None or hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() != expected:
            raise ValueError("exact frozen dependency required: " + name)


class FourRegistry:
    def __init__(self, three, video):
        verify_frozen_imports()
        if (not isinstance(three, ModelStore) or not isinstance(video, VideoStore)
                or three.generation != THREE_GENERATION or video.generation != VIDEO_GENERATION
                or three.manifest_sha256 != THREE_MANIFEST or video.manifest_sha256 != VIDEO_MANIFEST
                or three.repo != video.repo):
            raise ValueError("original two frozen model stores and input manifests required")
        self.three, self.video = three, video
        self.sources = source_identity()
        self.generation = contract.digest(dict(schema="hepta.four-frozen-model-composition.v1",
            three_generation=three.generation, video_generation=video.generation,
            composition_sources=self.sources, frozen_imports=FROZEN_IMPORTS))
        self.resources = dict(contract.resource_manifest(), owner_profile="hepta.joint-forward-state.v1",
            composition_sources=self.sources, frozen_imports=FROZEN_IMPORTS,
            model_controller_and_outbox_commit_together=True)
        self.resource_digest = contract.digest(self.resources)
        self.raw_attempts = {kind: 0 for kind in contract.KINDS}
        self.raw_returns = {kind: 0 for kind in contract.KINDS}

    @classmethod
    def from_paths(cls, repo, three_inputs, video_inputs):
        three = ModelStore(repo, three_inputs, THREE_MANIFEST)
        video = VideoStore(repo, VIDEO_MODEL_RELATIVE, video_inputs, VIDEO_MANIFEST)
        return cls(three, video)

    def support(self):
        return dict(three_manifest=THREE_MANIFEST, video_manifest=VIDEO_MANIFEST,
            input_digests=INPUT_DIGESTS, independent_requests=True, shared_semantic_context=False,
            selected_video_seed=2993, selected_video_step=400, text_generator_seed=2991)

    def adapters(self, objective_digest):
        result = {}
        for kind in contract.KINDS:
            input_digest = INPUT_DIGESTS[kind]
            if kind == "video":
                _, original = self.video.adapter(input_digest, objective_digest)
            else:
                _, original = self.three.adapter(kind, input_digest, objective_digest)
            values = asdict(original)
            values.update(model_generation=self.generation, resource_profile_digest=self.resource_digest,
                support_digest=contract.digest(dict(original_support=original.support_digest,
                    original_generation=original.model_generation, kind=kind,
                    exact_requests=self.support())))
            binding = Binding(**values)
            adapter = (VideoAdapter(self.video.model, binding, input_digest) if kind == "video" else
                       NeuralAdapter(kind, self.three.models[kind], binding, input_digest, seed=2991))
            result[kind] = adapter, binding
        return result

    def raw_input(self, kind):
        if kind not in contract.KINDS:
            raise ValueError("required modality unavailable")
        self.raw_attempts[kind] += 1
        if kind == "video":
            value = self.video.raw_input()
        elif kind == "text":
            raw = self.three.read("text.tokens.u8")
            if len(raw) != 64:
                raise ValueError("frozen 64-byte prompt required")
            value = torch.tensor([list(raw)], dtype=torch.int64)
        elif kind == "image":
            raw = self.three.read("image.pixels.u8")
            if len(raw) != 784:
                raise ValueError("frozen grayscale request required")
            value = torch.frombuffer(bytearray(raw), dtype=torch.uint8).reshape(1, 28, 28).float().div(255)
        else:
            if sys.byteorder != "little":
                raise ValueError("frozen PCM conversion requires little endian")
            raw, lengths = self.three.read("speech.pcm.s16le"), self.three.read("speech.valid.u32le")
            if (len(raw), len(lengths)) != (8192, 4):
                raise ValueError("frozen PCM and valid-prefix metadata required")
            value = dict(waveforms=torch.frombuffer(bytearray(raw), dtype=torch.int16).reshape(1, 4096).float().div(32768),
                         lengths=torch.tensor(struct.unpack("<I", lengths), dtype=torch.int64))
        if tree_digest(value) != INPUT_DIGESTS[kind]:
            raise ValueError("raw tensor differs from the actual frozen request")
        self.raw_returns[kind] += 1
        return value

    def parameter_digests(self):
        return dict(self.three.parameter_digests(), video=self.video.parameter_digest())
