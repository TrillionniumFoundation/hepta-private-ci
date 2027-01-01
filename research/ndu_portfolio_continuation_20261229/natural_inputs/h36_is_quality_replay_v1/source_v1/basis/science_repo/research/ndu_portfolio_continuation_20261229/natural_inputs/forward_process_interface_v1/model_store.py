"""Load exact historical selected weights; fresh resumes never read raw inputs."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import torch

from experiments.multimodal_output_portfolio.forward_process_interface_20261229.budget_types import Binding, action_set_digest
from real_adapters import NeuralAdapter, canonical_digest
from state_codec import tree_digest

MODEL_SOURCES = {
    "text_models.py": "a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699",
    "image_reconstruction/image_models.py": "69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa",
    "speech_reconstruction/speech_models.py": "704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344",
}
CHECKPOINTS = {
    "text": "c0f2b1bf1a2df3a34e92b395d9aabd6517904c7351b61899fff92e1f7e88fd3b",
    "image": "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185",
    "speech": "3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018",
}
RESOURCE_PROFILE = dict(schema="hepta.real-forward-resource-profile.v1", batch=1,
    units=dict(dense_macs="executed dense matrix multiply-accumulates", neural_calls="root neural module calls",
               events="executed HCSN input events including padded speech suffix",
               output_bytes="committed tensor payload bytes returned by bridge; no external delivery acknowledgement"),
    text=dict(initialize=[1048576,1,64,0], advance=[16384,1,1,0], readout=[0,0,0,1], max_output_bytes=16),
    image=dict(initialize=[254464,1,28,0], readout=[58368,1,0,3136], terminal_after_readout=True),
    speech=dict(initialize=[655360,1,64,0], readout=[270336,1,0,16384], terminal_after_readout=True),
    stop=[0,0,0,0], wall_seconds_separately_observed=True,
    excluded_from_dense_macs=["scan", "nonlinearities", "sampling", "validation", "I/O", "loading"],
    owner_reservation_is_not_a_proof_of_physical_execution=True)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class ModelStore:
    def __init__(self, repo, private_inputs, manifest_sha256):
        self.repo, self.private_inputs = Path(repo).resolve(), Path(private_inputs).resolve()
        manifest_raw = (self.private_inputs/"INPUT_MANIFEST.json").read_bytes()
        if len(manifest_raw) > 32768 or sha(manifest_raw) != manifest_sha256:
            raise ValueError("frozen input manifest identity")
        self.manifest, self.manifest_sha256 = json.loads(manifest_raw), manifest_sha256
        if (self.manifest["schema"] != "hepta.real-forward-private-inputs.v1"
                or set(self.manifest["models"]) != set(CHECKPOINTS)
                or self.manifest["same_context_multimodal_claim"] is not False):
            raise ValueError("independent-request input manifest contract")
        source = self.repo/"research/ndu_portfolio_continuation_20261229/natural_inputs"
        for rel, expected in MODEL_SOURCES.items():
            if sha((source/rel).read_bytes()) != expected:
                raise ValueError("historical model source changed: " + rel)
        for path in (source, source/"image_reconstruction", source/"speech_reconstruction"):
            sys.path.insert(0, str(path))
        from text_models import hcsn_types, UPSTREAM_SHA256
        from image_models import HCSNImage
        from speech_models import HCSNSpeech
        for name,rel in (("text_models","text_models.py"),("image_models","image_reconstruction/image_models.py"),
                         ("speech_models","speech_reconstruction/speech_models.py")):
            if Path(sys.modules[name].__file__).resolve() != (source/rel).resolve():
                raise ValueError("historical model module was imported from another source")
        Config, LanguageModel = hcsn_types(self.repo)
        Stem = sys.modules[LanguageModel.__module__].HCSNStem
        with torch.random.fork_rng(devices=[]):
            self.models = dict(text=LanguageModel(Config(width=32,layers=2,vocab_size=256,scan_mode="parallel")),
                               image=HCSNImage((Config,Stem)), speech=HCSNSpeech((Config,Stem)))
        for kind, model in self.models.items():
            record = self.manifest["models"][kind]
            if (record["checkpoint_sha256"] != CHECKPOINTS[kind] or record["selected_step"] != 100
                    or record["selected_trained"] is not True):
                raise ValueError("selected trained checkpoint contract")
            raw = self.read(record["checkpoint_file"])
            if sha(raw) != CHECKPOINTS[kind]:
                raise ValueError("selected checkpoint identity")
            import io
            model.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu"), strict=True)
            if kind != "text":
                configuration = json.loads(self.read(record["configuration_file"]))
                if configuration["model"] != model.configuration or configuration["checkpoint"]["sha256"] != CHECKPOINTS[kind]:
                    raise ValueError("independent reload changed the historical architecture")
            model.eval().requires_grad_(False)
        adapter_sources = {name:sha(Path(__file__).with_name(name).read_bytes())
                           for name in ("model_store.py","real_adapters.py","state_codec.py")}
        self.generation = canonical_digest(dict(models=CHECKPOINTS, model_sources=MODEL_SOURCES,
                                               upstream=UPSTREAM_SHA256, adapter_sources=adapter_sources))

    def read(self, name):
        if name != Path(name).name or name not in self.manifest["files"]:
            raise ValueError("private input whitelist")
        path = self.private_inputs/name
        if path.is_symlink() or path.stat().st_size > 4*1024*1024:
            raise ValueError("private input shape")
        raw = path.read_bytes()
        row = self.manifest["files"][name]
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("frozen private file identity")
        return raw

    def raw_inputs(self):
        if sys.byteorder != "little":
            raise ValueError("frozen PCM tensor encoding is little endian")
        text = self.read("text.tokens.u8")
        image = self.read("image.pixels.u8")
        speech = self.read("speech.pcm.s16le")
        lengths = self.read("speech.valid.u32le")
        if tuple(map(len,(text,image,speech,lengths))) != (64,784,8192,4):
            raise ValueError("frozen raw input lengths")
        return dict(text=torch.tensor([list(text)],dtype=torch.int64),
            image=torch.frombuffer(bytearray(image),dtype=torch.uint8).reshape(1,28,28).float().div(255),
            speech=dict(waveforms=torch.frombuffer(bytearray(speech),dtype=torch.int16).reshape(1,4096).float().div(32768),
                        lengths=torch.tensor(struct.unpack("<I",lengths),dtype=torch.int64)))

    def adapter(self, kind, input_digest, objective_digest):
        if kind not in self.models:
            raise ValueError("required modality unavailable: " + str(kind))
        actions = ("initialize","readout","advance","stop") if kind == "text" else ("initialize","readout","stop")
        support = canonical_digest(dict(input_manifest=self.manifest_sha256,kind=kind,input_digest=input_digest,
            original_model_evidence=self.manifest["models"][kind], input_provenance=self.manifest["selection"][kind]))
        binding = Binding(self.generation, objective_digest, action_set_digest(actions), support,
                          canonical_digest(RESOURCE_PROFILE))
        return NeuralAdapter(kind,self.models[kind],binding,input_digest), binding

    def parameter_digests(self):
        return {kind:tree_digest(dict(model.state_dict())) for kind,model in self.models.items()}
