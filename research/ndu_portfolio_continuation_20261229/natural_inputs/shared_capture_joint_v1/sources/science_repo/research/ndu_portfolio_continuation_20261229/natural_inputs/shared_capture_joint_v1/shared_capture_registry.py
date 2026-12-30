"""Exact two-checkpoint registry with a new, explicit derived-capture support."""
from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path
import sys

import torch

from durable_state_v1.budget_types import Binding, action_set_digest
from joint_real_forward_v1 import joint_bridge
from joint_state_v1 import joint_owner
from real_adapters import NeuralAdapter
from state_codec import tree_digest
from video_adapter import VideoAdapter, ALLOWED_ACTIONS
from video_store import VideoStore

from . import capture_contract as contract
from .context_contract import required_context_capabilities

IMAGE_SOURCE = "69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa"
TEXT_LOADER_SOURCE = "a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699"
VIDEO_SOURCE_RELATIVE = "research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/original_video_v2/patch_models.py"
FROZEN_IMPORTS = {
    "real_adapters":"1e1bfd763ff259093c9e8bccf50230dfa4c53706335c526059afb7b35fe4000f",
    "state_codec":"41ddfda5397c239081b800cba5bd2fe51b69182c04ae72e1f287504c180d70e4",
    "video_adapter":"6e00ef92abd2de9d0e09691febfa9e52441ff5fa5e56e078068eb45029f50edf",
    "video_store":"073c396f79b4f1b79f684685959c5a35a2d0af8275ccaedf25ec805d2afeef2f",
    "joint_real_forward_v1.joint_bridge":"fd5521cbe54d61a39e71b2fd38f7c7dfa068aa1bba7efdb0c02df45f4d6cd734",
    "joint_state_v1.joint_owner":"1e329e0813a0fc386aa61137c19d32e666e6b4093fe31d393c3786317a86e35d",
    "durable_state_v1.budget_types":"4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc",
    "durable_real_forward_v1.durable_bridge":"2cf30594196dd9ed62cd88af617e28698662923f5189182f54a7f5c069fc4bbd"}


def sha(raw):return hashlib.sha256(raw).hexdigest()


def source_identity():
    return {name:sha(Path(__file__).with_name(name).read_bytes()) for name in
        ("__init__.py","context_contract.py","capture_contract.py","prepare_capture_inputs.py",
         "shared_capture_registry.py","functional_capture.py")}


def verify_frozen_imports():
    for name,expected in FROZEN_IMPORTS.items():
        module=sys.modules.get(name)
        if module is None or sha(Path(module.__file__).read_bytes())!=expected:
            raise ValueError("exact historical dependency: "+name)


class SharedCaptureRegistry:
    def __init__(self,repo,private_inputs,manifest_sha256,required=("image","video"),deny_raw=False):
        required_context_capabilities(required)
        if type(deny_raw) is not bool or not contract.hex64(manifest_sha256):
            raise ValueError("explicit immutable input/run contract")
        verify_frozen_imports()
        self.repo,self.private_inputs=Path(repo).resolve(),Path(private_inputs).resolve()
        p=self.private_inputs/"INPUT_MANIFEST.json"
        if p.is_symlink() or not p.is_file() or p.stat().st_size>32768:
            raise ValueError("bounded new shared-capture manifest")
        raw=p.read_bytes()
        if sha(raw)!=manifest_sha256:raise ValueError("new shared-capture input identity")
        self.manifest=contract.validate_manifest(json.loads(raw));self.manifest_sha256=manifest_sha256
        self.context=contract.validate_metadata(json.loads(self.read("CONTEXT_MANIFEST.json")))
        if (self.context["context_digest"]!=self.manifest["context_digest"] or
            self.context["views"]["image"]["sha256"]!=self.manifest["files"]["image.derived.u8"]["sha256"]):
            raise ValueError("prepared source/view record differs")
        original=self.read("ORIGINAL_THREE_INPUT_MANIFEST.json")
        if sha(original)!=contract.THREE_MANIFEST_SHA:
            raise ValueError("original image checkpoint provenance")
        self.original_image=json.loads(original)["models"]["image"]
        if (self.original_image["checkpoint_sha256"]!=contract.CHECKPOINTS["image"] or
            self.original_image["selected_step"]!=100 or self.original_image["selected_trained"] is not True):
            raise ValueError("selected image model is unchanged")
        natural=self.repo/"research/ndu_portfolio_continuation_20261229/natural_inputs"
        image_path=natural/"image_reconstruction/image_models.py"
        text_path=natural/"text_models.py"
        for file,expected in ((image_path,IMAGE_SOURCE),(text_path,TEXT_LOADER_SOURCE)):
            if file.is_symlink() or sha(file.read_bytes())!=expected:
                raise ValueError("original image model/loader source")
        for directory in (natural,natural/"image_reconstruction"):
            sys.path.insert(0,str(directory))
        from text_models import hcsn_types
        from image_models import HCSNImage
        if (Path(sys.modules["text_models"].__file__).resolve()!=text_path.resolve() or
            Path(sys.modules["image_models"].__file__).resolve()!=image_path.resolve()):
            raise ValueError("image model imported from another source")
        Config,LanguageModel=hcsn_types(self.repo)
        Stem=sys.modules[LanguageModel.__module__].HCSNStem
        with torch.random.fork_rng(devices=[]):
            self.image=HCSNImage((Config,Stem))
        checkpoint=self.read("image.pt")
        if len(checkpoint)!=282357 or sha(checkpoint)!=contract.CHECKPOINTS["image"]:
            raise ValueError("unchanged image weights")
        self.image.load_state_dict(torch.load(io.BytesIO(checkpoint),weights_only=True,map_location="cpu"),strict=True)
        configuration=json.loads(self.read("image.config.json"))
        if (configuration["model"]!=self.image.configuration or
            configuration["checkpoint"]["sha256"]!=contract.CHECKPOINTS["image"]):
            raise ValueError("independent image architecture reload")
        self.image.eval().requires_grad_(False)
        self.video=VideoStore(self.repo,VIDEO_SOURCE_RELATIVE,self.private_inputs,contract.VIDEO_MANIFEST_SHA)
        self.models={"image":self.image,"video":self.video.model}
        if any(p.dtype!=torch.float32 or p.device.type!="cpu" for model in self.models.values() for p in model.parameters()):
            raise ValueError("original float32 CPU selected models")
        self.sources=source_identity()
        self.generation=contract.digest({"schema":"hepta.shared-capture-two-original-models.v1",
            "checkpoint_sha256":contract.CHECKPOINTS,"image_source":IMAGE_SOURCE,
            "image_loader_source":TEXT_LOADER_SOURCE,"video_generation":self.video.generation,
            "composition_sources":self.sources,"frozen_imports":FROZEN_IMPORTS})
        self.resources=dict(contract.resource_manifest(),owner_profile=joint_owner.PROFILE,
            composition_sources=self.sources,frozen_imports=FROZEN_IMPORTS,
            model_controller_and_outbox_commit_together=True)
        self.resource_digest=contract.digest(self.resources)
        self.raw_attempts={k:0 for k in contract.KINDS}
        self.raw_returns={k:0 for k in contract.KINDS}
        self.deny_raw=deny_raw

    def read(self,name):
        if name not in self.manifest["files"] or Path(name).name!=name:
            raise ValueError("exact prepared file whitelist")
        p=self.private_inputs/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>4*1024*1024:
            raise ValueError("bounded prepared regular file")
        raw=p.read_bytes();row=self.manifest["files"][name]
        if {"bytes":len(raw),"sha256":sha(raw)}!=row:raise ValueError("prepared bytes changed")
        return raw

    def support(self):
        return {"input_manifest_sha256":self.manifest_sha256,"context":self.context,
            "input_tensor_digests":dict(self.manifest["input_tensor_digests"]),
            "shared_capture_derived_views":True,"independent_sensor_pair":False,
            "semantic_alignment_measured":False,"unavailable_modalities":["text","speech"],
            "original_image_model":self.original_image,"original_video_model":self.video.manifest["selected_model"]}

    def adapters(self,objective_digest):
        result={}
        for kind in contract.KINDS:
            actions=("initialize","readout","stop") if kind=="image" else ALLOWED_ACTIONS
            input_digest=self.manifest["input_tensor_digests"][kind]
            support={"shared_context":self.support(),"consumed_view":kind,
                "input_frames":self.context["views"][kind]["input_frame_indices"],
                "output_frames":self.context["views"][kind]["output_frame_indices"]}
            binding=Binding(self.generation,objective_digest,action_set_digest(actions),
                contract.digest(support),self.resource_digest)
            adapter=(NeuralAdapter("image",self.image,binding,input_digest) if kind=="image"
                else VideoAdapter(self.video.model,binding,input_digest))
            result[kind]=(adapter,binding)
        return result

    def raw_input(self,kind):
        if kind not in contract.KINDS:raise ValueError("required shared context unavailable")
        self.raw_attempts[kind]+=1
        if self.deny_raw:raise ValueError("fresh recovery forbids every raw view read")
        raw=self.read(contract.RAW_FILES[kind])
        if kind=="image":
            value=torch.frombuffer(bytearray(raw),dtype=torch.uint8).reshape(1,28,28).float().div(255)
        else:
            value=torch.frombuffer(bytearray(raw),dtype=torch.uint8).reshape(1,4,32,32,3).permute(0,1,4,2,3).contiguous().float()/255
        if tree_digest(value)!=self.manifest["input_tensor_digests"][kind]:
            raise ValueError("actual normalized view differs from the prepared typed identity")
        self.raw_returns[kind]+=1
        return value

    def parameter_digests(self):
        return {"image":tree_digest(dict(self.image.state_dict())),"video":self.video.parameter_digest()}
