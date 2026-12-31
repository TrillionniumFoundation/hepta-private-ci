"""Read real producer identities and shape metadata, never call a neural forward."""
from dataclasses import asdict, replace
import hashlib
from pathlib import Path
import sys
from durable_state_v1.budget_types import action_set_digest
from .wire_contract import Unsupported, digest, hex_digest
from shared_capture_copy_retained_v1.method_origin import declared_method

PINS = {
    "ImageChoiceAdapter": "67f6ba326b0293bea094cbf545cdfe99789c5be67be9c02a6dfd3a1e00987eec",
    "DeferredVideoAdapter": "28b244468eae80066055db8b774016805a96eeda7d8dbacf51bcb07526e038bd",
    "NeuralAdapter": "1e1bfd763ff259093c9e8bccf50230dfa4c53706335c526059afb7b35fe4000f",
    "KnownImageCopyAdapter": "e2a97a92bfa553173d7d2de96d3139f3160ac0ad484b536b1d302c48eafd60bb",
    "VideoAdapter": "6e00ef92abd2de9d0e09691febfa9e52441ff5fa5e56e078068eb45029f50edf",
    "HCSNImage": "69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa",
    "HCSNPatches": "41972e4cddc30cf28c394f92e5c223ae2365b1e1842b9bf00b91fd9a0f2a267b",
    "HCSNStem": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
}

def _source(value, name, methods):
    cls = type(value)
    module = sys.modules.get(cls.__module__)
    if cls.__name__ != name or module is None or getattr(module, name, None) is not cls:
        raise Unsupported("original nominal producer class: " + name)
    path = Path(module.__file__).resolve(strict=True)
    if name in ("ImageChoiceAdapter","DeferredVideoAdapter"):
        filename={"ImageChoiceAdapter":"three_image.py","DeferredVideoAdapter":"three_video.py"}[name]
        expected_path=Path(__file__).resolve().with_name(filename)
        if path!=expected_path:raise Unsupported("the actual new three-member producer module")
        expected=hashlib.sha256(expected_path.read_bytes()).hexdigest()
    else:expected=PINS[name]
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise Unsupported("original producer source: "+name)
    for method in methods:
        if method in getattr(value,"__dict__",{}):
            raise Unsupported("per-instance producer method replacement")
        declared_method(cls,method,getattr(cls,method,None),path,expected)
    return {"class":name,"source_sha256":expected}

def _model(value, name, input_shape, head_name, head_shapes):
    import torch
    model = _source(value, name, ("__init__", "forward", "decode"))
    stem = _source(value.stem, "HCSNStem", ("__init__", "forward"))
    if len(value.stem.blocks) != 2 or tuple(value.stem.input_projection.weight.shape) != input_shape:
        raise Unsupported("original two-layer stem width and input dimension")
    head = getattr(value, head_name)
    if any(tuple(head[index].weight.shape) != shape for index, shape in head_shapes):
        raise Unsupported("original output head shape")
    parameters = list(value.named_parameters())
    if len(parameters) > 128 or any(p.device.type != "cpu" or p.dtype != torch.float32
                                    or p.requires_grad for _, p in parameters):
        raise Unsupported("original inference-only CPU F32 parameters")
    if any(module.training for module in value.modules()):
        raise Unsupported("eval-only producer")
    return {"model": model, "stem": stem, "input_projection_shape": list(input_shape),
            "head_shapes": [[index, list(shape)] for index, shape in head_shapes],
            "parameter_shape_sha256": digest([(n, list(p.shape), str(p.dtype), p.requires_grad)
                                              for n, p in parameters])}

def observe_producers(joint):
    image, video = joint.members["image"], joint.members["video"]
    i, v = image.adapter, video.adapter
    rows = {"image_adapter": _source(i, "ImageChoiceAdapter",
                ("__init__", "validate", "execute_admitted")),
            "video_adapter": _source(v, "DeferredVideoAdapter",
                ("__init__", "validate", "execute_admitted")),
            "learned_delegate": _source(i.learned, "NeuralAdapter",
                ("__init__", "validate", "execute_admitted")),
            "copy_delegate": _source(i.copy, "KnownImageCopyAdapter",
                ("__init__", "validate", "execute_admitted")),
            "video_delegate": _source(v.original, "VideoAdapter",
                ("__init__", "validate", "execute_admitted"))}
    if (i.binding != asdict(image.binding) or v.binding != asdict(video.binding)
            or i.learned.binding != asdict(image.binding)
            or v.original.binding != asdict(video.binding) or i.joint is not joint or v.joint is not joint):
        raise Unsupported("the actual registered producer objects and full Bindings")
    copy_binding = replace(image.binding,
        legal_actions_digest=action_set_digest(i.copy.allowed_actions),
        support_digest=digest(dict(parent_support=image.binding.support_digest,
            internal_delegate="known-frame3-copy", registered_as_separate_member=False)))
    if i.copy.binding != asdict(copy_binding) or i.learned.kind != "image":
        raise Unsupported("the original internal copy delegate binding")
    if not (i.raw_input_digest == i.learned.raw_input_digest == i.copy.raw_input_digest):
        raise Unsupported("same original known-past image identity")
    for raw_digest in (i.raw_input_digest, v.original.raw_input_digest):
        hex_digest(raw_digest, "real producer raw identity")
    rows["image_model"] = _model(i.learned.model, "HCSNImage", (32, 28),
                                "decoder", ((0, (64, 128)), (2, (784, 64))))
    rows["video_model"] = _model(v.original.model, "HCSNPatches", (16, 50),
                                "head", ((0, (32, 64)), (2, (48, 32))))
    rows.update(schema="hepta.copy-three-producer-shape-observation.v1",
                model_invocations=0, authority="DENY_ALL",
                trust_scope="frozen loaded modules and immutable original parameters; not an arbitrary-code sandbox")
    return rows
