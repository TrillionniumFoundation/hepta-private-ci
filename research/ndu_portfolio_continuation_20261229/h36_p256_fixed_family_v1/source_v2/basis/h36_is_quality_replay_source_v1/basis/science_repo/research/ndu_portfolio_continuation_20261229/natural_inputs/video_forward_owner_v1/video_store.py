"""Load the prespecified primary video checkpoint without reopening raw frames."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys

import torch

from durable_state_v1.budget_types import Binding, action_set_digest
from durable_state_v1 import durable_owner
from durable_real_forward_v1 import durable_bridge
from real_adapters import canonical_digest
from state_codec import MAX_BYTES, tree_digest
from video_adapter import VideoAdapter, ACTION_COSTS, ALLOWED_ACTIONS

MODEL_SOURCE = "41972e4cddc30cf28c394f92e5c223ae2365b1e1842b9bf00b91fd9a0f2a267b"
UPSTREAM = {"model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
            "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e"}
CHECKPOINT = "8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6"
PARAMETERS = "a830a48f9b786f1fd89807a42aedf1d8fa09c1d794fdfc97d72f767ea1d86f1e"
SELECTION = "745d4cbda47f265e4a036d7aebf142fbf6c4fee08fe271fba1b76370c20ace21"
DATA_MANIFEST = "c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d"
TRAIN_SPLIT = "8a74d5b7fdf7e016318fa7cef7764ce74585518e2c170add67174e63e3f487f0"
PRIVATE_FILES = {"video.pt", "video.context.u8", "SEALED_SELECTION.json", "DATA_MANIFEST.json"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def original_parameter_digest(model):
    """Exactly the original video V2 parameter checksum, not tree_digest."""
    value = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        value.update(name.encode()+b"\0")
        value.update(str((str(tensor.dtype), tuple(tensor.shape))).encode()+b"\0")
        value.update(tensor.detach().contiguous().cpu().numpy().tobytes())
    return value.hexdigest()


def resource_profile():
    return dict(schema="hepta.durable-video-forward-resource-profile.v1", batch=1,
        units=dict(dense_macs="executed dense multiply-accumulates including unused stem projections",
            neural_calls="stem or learned head root calls", events="HCSN input batch times time events",
            output_bytes="newly produced logical tensor bytes committed once to durable outbox; replay reads are not new production"),
        video=ACTION_COSTS, max_output_frames=4, output_frame_shape=[1,3,32,32],
        owner_profile=durable_owner.PROFILE,
        owner_source_sha256=sha(Path(durable_owner.__file__).read_bytes()),
        bridge_source_sha256=sha(Path(durable_bridge.__file__).read_bytes()),
        serializer_maximum_bytes=MAX_BYTES, retained_payload_storage_is_additional_to_four_axes=True,
        external_delivery_acknowledgement=False, owner_reservation_is_not_proof_of_execution=True,
        wall_and_process_memory_separately_observed=True,
        excluded_from_dense_macs=["scan","GELU/tanh/clip","patch layout","validation","serialization","database","loading"])


class VideoStore:
    def __init__(self, repo, model_source_relative, private_inputs, manifest_sha256):
        self.repo, self.private_inputs = Path(repo).resolve(), Path(private_inputs).resolve()
        relative=Path(model_source_relative)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("video model source must stay in frozen repository")
        source=self.repo/relative
        if source.is_symlink() or self.repo not in source.resolve().parents or sha(source.read_bytes()) != MODEL_SOURCE:
            raise ValueError("original video V2 model source identity")
        for name, expected in UPSTREAM.items():
            path=source.with_name("pinned_upstream")/name
            if path.is_symlink() or self.repo not in path.resolve().parents or sha(path.read_bytes()) != expected:
                raise ValueError("video upstream dependency identity")
        manifest_path=self.private_inputs/"VIDEO_INPUT_MANIFEST.json"
        if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_size>32768:
            raise ValueError("bounded video private input manifest")
        raw=manifest_path.read_bytes()
        if len(raw)>32768 or sha(raw)!=manifest_sha256:
            raise ValueError("video private input manifest identity")
        self.manifest, self.manifest_sha256=json.loads(raw),manifest_sha256
        m=self.manifest
        expected_model=dict(kind="hcsn",seed=2993,selected_step=400,checkpoint_file="video.pt",
            checkpoint_sha256=CHECKPOINT,selected_state_dict_digest=PARAMETERS)
        expected_input=dict(split="train",capture="bear",capture_index=0,frame_indices=[0,1,2,3],
            encoding="uint8-C-NTHWC",shape=[1,4,32,32,3],file="video.context.u8",source_split_sha256=TRAIN_SPLIT)
        if (m["schema"]!="hepta.video-forward-private-inputs.v1" or set(m["files"])!=PRIVATE_FILES
                or m["selected_model"]!=expected_model or m["input_selection"]!=expected_input
                or m["same_context_multimodal_claim"] is not False):
            raise ValueError("prespecified video model or four-frame input selection changed")
        seal=json.loads(self.read("SEALED_SELECTION.json"))
        if (m["files"]["SEALED_SELECTION.json"]["sha256"]!=SELECTION
                or seal["test_split_loaded"] is not False
                or seal["all_training_and_qualification_complete"] is not True
                or seal["choices"]["hcsn_2993"]["step"]!=400
                or seal["choices"]["hcsn_2993"]["checkpoint_identity"]!={"bytes":33313,"sha256":CHECKPOINT}
                or seal["choices"]["hcsn_2993"]["state_dict_digest"]!=PARAMETERS):
            raise ValueError("original validation-selected checkpoint seal")
        data=json.loads(self.read("DATA_MANIFEST.json"))
        if (m["files"]["DATA_MANIFEST.json"]["sha256"]!=DATA_MANIFEST
                or data["splits"]["train"][0]!="bear" or data["files"]["train.npz"]["sha256"]!=TRAIN_SPLIT):
            raise ValueError("original train capture provenance")
        name="hepta_forward_selected_video_v2"
        if name not in sys.modules:
            spec=importlib.util.spec_from_file_location(name,source)
            module=importlib.util.module_from_spec(spec);sys.modules[name]=module
            spec.loader.exec_module(module)
        module=sys.modules[name]
        if Path(module.__file__).resolve()!=source.resolve():
            raise ValueError("selected video module imported from a different path")
        with torch.random.fork_rng(devices=[]):
            self.model=module.model_factory("hcsn")
        checkpoint=self.read("video.pt")
        if len(checkpoint)!=33313 or sha(checkpoint)!=CHECKPOINT:
            raise ValueError("selected original video checkpoint bytes")
        self.model.load_state_dict(torch.load(io.BytesIO(checkpoint),weights_only=True,map_location="cpu"),strict=True)
        self.model.eval().requires_grad_(False)
        if original_parameter_digest(self.model)!=PARAMETERS:
            raise ValueError("video selected learned parameter identity")
        self.module=module
        sources={n:sha(Path(__file__).with_name(n).read_bytes()) for n in ("video_store.py","video_adapter.py")}
        self.generation=canonical_digest(dict(model_source=MODEL_SOURCE,upstream=UPSTREAM,
            checkpoint=CHECKPOINT,selected_seed=2993,selected_step=400,selection_seal=SELECTION,
            adapter_sources=sources,state_codec_sha256=sha(Path(sys.modules["state_codec"].__file__).read_bytes())))

    def read(self, name):
        if name not in PRIVATE_FILES or name!=Path(name).name:
            raise ValueError("video private file whitelist")
        path=self.private_inputs/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size>4*1024*1024:
            raise ValueError("bounded video private regular file")
        raw=path.read_bytes();identity=dict(bytes=len(raw),sha256=sha(raw))
        if identity!=self.manifest["files"][name]:
            raise ValueError("video private bytes changed")
        return raw

    def raw_input(self):
        raw=self.read("video.context.u8")
        if len(raw)!=4*32*32*3:
            raise ValueError("video request contains more than four RGB32 frames")
        return torch.frombuffer(bytearray(raw),dtype=torch.uint8).reshape(1,4,32,32,3).permute(
            0,1,4,2,3).contiguous().float()/255

    def adapter(self, input_digest, objective_digest):
        support=canonical_digest(dict(input_manifest=self.manifest_sha256,input_digest=input_digest,
            original_model=self.manifest["selected_model"],input_selection=self.manifest["input_selection"]))
        binding=Binding(self.generation,objective_digest,action_set_digest(ALLOWED_ACTIONS),support,
                        canonical_digest(resource_profile()))
        return VideoAdapter(self.model,binding,input_digest),binding

    def parameter_digest(self):
        return original_parameter_digest(self.model)
