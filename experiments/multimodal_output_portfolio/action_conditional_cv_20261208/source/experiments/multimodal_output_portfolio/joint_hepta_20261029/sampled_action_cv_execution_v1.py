# Explicit independent action-CV/logmass owner; inherited source remains byte exact.
"""Closed research execution identities for the new sampled-model profile.

This is an application contract, not a sandbox against arbitrary same-process
Python/native tampering. It closes the concrete unregistered-observer,
unbound-attribute, module-hook and instance-method substitution paths. Private
target values are never returned in the observer snapshot or passed to policy.
"""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from types import MappingProxyType

import torch
from torch import nn

from .hepta_core import _HeptaLayer
from .media import utility as _registered_utility
from .model import ACTIONS, CLASSES, MODALITIES, SHAPES, tensor_digest
from .model_v3 import META_WIDTH, OBSERVATIONS
from .sampled_action_cv_core_v1 import PROFILE as CORE_PROFILE, ActionCvHeptaCoreV1
from .sampled_action_cv_model_v1 import (
    PROFILE as MODEL_PROFILE,
    ActionCvJointGeneratorV1,
)


OBSERVER_PROFILE = "hepta.action-cv-logmass.fixed-restoration-observer.v1"
EXECUTION_PROFILE = "hepta.action-cv-logmass.closed-model-execution-snapshot.v1"


def _source_pins(names):
    return {
        name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in names
    }


def _source_id(value):
    if (type(value) is int and value >= 0) or (type(value) is str and value.strip()):
        return value
    raise ValueError("A nonempty string or nonnegative integer source_id is required")


def _validate_bundle(bundle):
    expected = {**{name: (1, *shape) for name, shape in SHAPES.items()}, "text": (1, 2)}
    if not isinstance(bundle, (dict, MappingProxyType)) or set(bundle) != set(expected):
        raise ValueError("Observer requires exactly the registered four-output schema")
    for name, shape in expected.items():
        value = bundle[name]
        if (
            not torch.is_tensor(value)
            or tuple(value.shape) != shape
            or value.device.type != "cpu"
            or not bool(torch.isfinite(value).all())
        ):
            raise ValueError(
                "Observer target/readback must be finite CPU tensors of registered shapes"
            )
        if name == "text":
            if value.dtype not in (torch.int32, torch.int64):
                raise ValueError("Observer text labels must be discrete integers")
            if any(
                not bool(((value[:, i] >= 0) & (value[:, i] < count)).all())
                for i, count in enumerate(CLASSES)
            ):
                raise ValueError("Observer labels are outside the registered ontology")
        else:
            lower = -1.0 if name == "audio" else 0.0
            if value.dtype not in (torch.float32, torch.float64) or not bool(
                ((value >= lower) & (value <= 1.0)).all()
            ):
                raise ValueError(
                    "Observer media are outside the declared numeric range"
                )


@dataclass(frozen=True, init=False, slots=True)
class RestorationObserver:
    """Owned immutable registration, cloned private target, fixed known metric.

    Tensor storage is rehashed on every snapshot and call; mutating private
    storage is rejected. Cloning prevents changes to the caller's target from
    changing the registered observer. Source identities are also rechecked.
    """

    namespace: str
    source_id: str | int
    _target: object
    _target_sha256: str
    _source_sha256: object

    def __init__(self, target, *, namespace, source_id):
        if type(namespace) is not str or not namespace.strip():
            raise ValueError("A nonempty target namespace is required")
        _source_id(source_id)
        _validate_bundle(target)
        owned = {name: value.detach().clone() for name, value in target.items()}
        object.__setattr__(self, "namespace", namespace)
        object.__setattr__(self, "source_id", source_id)
        object.__setattr__(self, "_target", MappingProxyType(owned))
        object.__setattr__(self, "_target_sha256", tensor_digest(owned))
        object.__setattr__(
            self,
            "_source_sha256",
            MappingProxyType(
                _source_pins(("media.py", "sampled_action_cv_execution_v1.py"))
            ),
        )

    def __call__(self, readback):
        observer_snapshot(self)
        _validate_bundle(readback)
        with torch.no_grad():
            value = float(_registered_utility(readback, self._target).item())
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Registered restoration utility is outside [0,1]")
        return value


_OBSERVER_CALL = RestorationObserver.__call__
_UTILITY_CODE = _registered_utility.__code__


def observer_snapshot(observer):
    """Revalidate and rehash; returned audit metadata contains no private target."""
    if (
        type(observer) is not RestorationObserver
        or RestorationObserver.__call__ is not _OBSERVER_CALL
    ):
        raise ValueError(
            "Only the exact registered RestorationObserver class is accepted"
        )
    if _registered_utility.__code__ is not _UTILITY_CODE:
        raise ValueError("The registered metric implementation changed in memory")
    _validate_bundle(observer._target)
    target_sha = tensor_digest(dict(observer._target))
    if target_sha != observer._target_sha256:
        raise ValueError("Owned observer target storage changed after registration")
    current_source = _source_pins(tuple(observer._source_sha256))
    if current_source != dict(observer._source_sha256):
        raise ValueError("Registered observer source changed after construction")
    return {
        "schema": OBSERVER_PROFILE,
        "namespace": observer.namespace,
        "source_id": observer.source_id,
        "target_tensor_tree_sha256": target_sha,
        "source_sha256": current_source,
        "metric": "joint_restore_v1_post_codec",
        "media_weight": 0.65,
        "media_exponent": -4.0,
        "text_weight": 0.35,
        "text_rule": "mean_of_two_registered_categorical_correctness_indicators",
        "utility_bounds": [0.0, 1.0],
        "failure_utility_owned_by_runtime": -1.0,
        "target_cloned_and_detached": True,
        "target_values_in_policy_features": False,
        "semantic_qualification": False,
    }


def validate_observer(observer, *, source_id=None):
    result = observer_snapshot(observer)
    if source_id is not None and _source_id(source_id) != result["source_id"]:
        raise ValueError("Runtime source_id differs from the registered private target")
    return result


_OVERRIDE_NAMES = (
    "forward",
    "_call_impl",
    "_wrapped_call_impl",
    "__call__",
    "step",
    "encode",
    "outputs",
    "features",
    "action_mask",
    "policy",
    "advance",
    "sample",
    "initial_state",
    "validate_state",
    "state_from_tensors",
)


def _no_hidden_hooks(module, name):
    for key, value in vars(module).items():
        if "hook" in key and isinstance(value, dict) and value:
            raise ValueError(f"Hidden module hooks are unsupported: {name}.{key}")
    if any(key in vars(module) for key in _OVERRIDE_NAMES):
        raise ValueError(f"Instance method overrides are unsupported: {name}")
    if getattr(module, "_compiled_call_impl", None) is not None:
        raise ValueError(f"Compiled call overrides are unsupported: {name}")
    if type(module.training) is not bool:
        raise ValueError("A module training flag must be an explicit Boolean")


def model_execution_snapshot(model):
    """Validate the supported architecture and all declared behavior attributes.

    This function is deterministic and consumes no random draws. Call it at
    entry and after delivery, compare the complete returned snapshots, and keep
    any resulting failure in the executed population. Global hardware state,
    arbitrary Python/native monkeypatches and physical transition-law stationarity
    are not certified by this contract.
    """
    if type(model) is not ActionCvJointGeneratorV1 or type(model.config) is not dict:
        raise ValueError(
            "Only the exact sampled model and configuration are registered"
        )
    config = json.loads(json.dumps(model.config, sort_keys=True, allow_nan=False))
    expected_keys = {
        "width",
        "depth",
        "mode",
        "boundary",
        "observation",
        "controller_width",
        "matched_to",
        "token_limit",
        "execution_profile",
        "core_profile",
        "numerical_precision",
        "core_random_stream",
    }
    if set(config) != expected_keys:
        raise ValueError("Unregistered sampled-model configuration fields")
    width, depth, hidden, limit = (
        config[key] for key in ("width", "depth", "controller_width", "token_limit")
    )
    if (
        any(
            type(value) is not int or value < 1
            for value in (width, depth, hidden, limit)
        )
        or limit > 128
    ):
        raise ValueError("Invalid sampled-model dimensions")
    if (
        config["mode"] not in {"dual", "single", "no_adaptation", "ordinary"}
        or config["boundary"] not in {"direct", "fixed"}
        or config["observation"] not in OBSERVATIONS
        or config["matched_to"] not in {"full_public", "ordered_core"}
        or config["execution_profile"] != MODEL_PROFILE
        or config["core_profile"] != CORE_PROFILE
        or config["numerical_precision"] != "cpu_float64"
        or config["core_random_stream"] != "runtime_owned"
    ):
        raise ValueError("Unsupported sampled execution configuration")

    global_hooks = {
        key: value
        for key, value in vars(torch.nn.modules.module).items()
        if key.startswith("_global_") and "hook" in key and isinstance(value, dict)
    }
    if any(global_hooks.values()):
        raise ValueError(
            "Global module hooks are unsupported by this closed execution profile"
        )
    for name, parameter in model.named_parameters():
        if getattr(parameter, "_backward_hooks", None):
            raise ValueError(f"Parameter hooks are unsupported: {name}")

    ordered = (6 + 4 * depth) * width
    public_width = (
        2 * sum(math.prod(shape) for shape in SHAPES.values()) + 128 * limit + 1
    )
    target = (
        config["matched_to"]
        if config["observation"] == "summary_matched"
        else config["observation"]
    )
    latent_width = ordered + (public_width if target == "full_public" else 0)
    features = (
        2 * width + 5
        if config["observation"] == "summary_small"
        else latent_width + META_WIDTH
    )
    actual_attributes = {
        "width": width,
        "observation": config["observation"],
        "token_limit": limit,
        "ordered_width": ordered,
        "public_width": public_width,
        "feature_width": features,
    }
    if any(
        getattr(model, key, None) != value for key, value in actual_attributes.items()
    ):
        raise ValueError("Actual model behavior attributes disagree with configuration")
    rows = {}

    def add(path, expected_type, children=(), attributes=None):
        module = model if not path else model.get_submodule(path)
        if type(module) is not expected_type:
            raise ValueError(f"Unsupported/substituted module type at {path}")
        if tuple(module._modules) != tuple(children):
            raise ValueError(f"Unexpected module structure at {path}")
        _no_hidden_hooks(module, path)
        attributes = {} if attributes is None else attributes
        if any(
            getattr(module, key, None) != value for key, value in attributes.items()
        ):
            raise ValueError(
                f"Actual module attributes disagree with configuration at {path}"
            )
        rows[path] = {
            "type": expected_type.__module__ + "." + expected_type.__qualname__,
            "children": list(children),
            "training": module.training,
            "behavior_attributes": attributes,
        }
        return module

    def linear(path, incoming, outgoing, bias=True):
        module = add(
            path,
            nn.Linear,
            attributes={"in_features": incoming, "out_features": outgoing},
        )
        if (
            tuple(module.weight.shape) != (outgoing, incoming)
            or (module.bias is not None) != bias
            or module.bias is not None
            and tuple(module.bias.shape) != (outgoing,)
        ):
            raise ValueError(f"Linear parameter shape/bias differs at {path}")
        rows[path]["behavior_attributes"]["bias_present"] = bias

    def sequence(path, specification):
        add(path, nn.Sequential, [str(i) for i in range(len(specification))])
        for i, item in enumerate(specification):
            child = f"{path}.{i}"
            if item == "tanh":
                add(child, nn.Tanh)
            else:
                linear(child, *item)

    add(
        "",
        ActionCvJointGeneratorV1,
        (
            "image_encoder",
            "audio_encoder",
            "video_encoder",
            "token_encoder",
            "encoder_fusion",
            "initial_slots",
            "core",
            "action_embedding",
            "feedback_projection",
            "transition_input",
            "adapters",
            "emissions",
            "actor",
            "critic",
            "delivery_critic",
        ),
        actual_attributes,
    )
    sequence("image_encoder", [(1536, width), "tanh"])
    sequence("audio_encoder", [(2048, width), "tanh"])
    sequence("video_encoder", [(4 * width, width), "tanh"])
    sequence("encoder_fusion", [(4 * width, width), "tanh"])
    for name, count in (("token_encoder", 128), ("action_embedding", 5)):
        embedding = add(
            name,
            nn.Embedding,
            attributes={
                "num_embeddings": count,
                "embedding_dim": width,
                "padding_idx": None,
                "max_norm": None,
                "norm_type": 2.0,
                "scale_grad_by_freq": False,
                "sparse": False,
            },
        )
        if tuple(embedding.weight.shape) != (count, width):
            raise ValueError("Embedding parameter shape differs")
    linear("initial_slots", width, 4 * width)
    linear("feedback_projection", 3, width)
    linear("transition_input", 3 * width, width)
    add("adapters", nn.ModuleDict, MODALITIES)
    for modality in MODALITIES:
        sequence(f"adapters.{modality}", [(3 * width, width), "tanh"])
    add("emissions", nn.ModuleDict, MODALITIES)
    for modality, middle, outgoing in (
        ("image", 64, 768),
        ("audio", 64, 1024),
        ("video", 96, 3072),
    ):
        sequence(
            f"emissions.{modality}", [(2 * width, middle), "tanh", (middle, outgoing)]
        )
    linear("emissions.text", 2 * width, sum(CLASSES))
    for name, outgoing in (
        ("actor", len(ACTIONS)),
        ("critic", 1),
        ("delivery_critic", 1),
    ):
        sequence(name, [(features, hidden), "tanh", (hidden, outgoing)])

    add(
        "core",
        ActionCvHeptaCoreV1,
        ("layers",),
        {
            "width": width,
            "depth": depth,
            "mode": config["mode"],
            "boundary_mode": config["boundary"],
            "sampled_profile": CORE_PROFILE,
        },
    )
    add("core.layers", nn.ModuleList, [str(i) for i in range(depth)])
    for i in range(depth):
        prefix = f"core.layers.{i}"
        layer = add(
            prefix,
            _HeptaLayer,
            (
                "drift_input",
                "channel_gates",
                "content_input",
                "content_state",
                "output",
                "norm",
            ),
            {
                "width": width,
                "mode": config["mode"],
                "boundary_mode": config["boundary"],
            },
        )
        linear(prefix + ".drift_input", width, width, False)
        linear(
            prefix + ".channel_gates",
            2 * width,
            width if config["mode"] == "single" else 2 * width,
        )
        linear(prefix + ".content_input", width, width)
        linear(prefix + ".content_state", width, width, False)
        linear(prefix + ".output", width, width, False)
        norm = add(
            prefix + ".norm",
            nn.LayerNorm,
            attributes={
                "normalized_shape": (width,),
                "eps": 1e-5,
                "elementwise_affine": True,
            },
        )
        if (
            norm.weight is None
            or norm.bias is None
            or tuple(norm.weight.shape) != (width,)
            or tuple(norm.bias.shape) != (width,)
        ):
            raise ValueError("LayerNorm affine parameters differ")
        parameters = {"drift_bias", "raw_diffusion", "raw_recovery", "raw_content_rate"}
        buffers = set()
        for name, enabled in (
            ("raw_regeneration", config["mode"] != "single"),
            ("raw_adaptation", config["mode"] != "no_adaptation"),
            ("raw_adaptation_decay", config["mode"] != "no_adaptation"),
        ):
            (parameters if enabled else buffers).add(name)
        (parameters if config["boundary"] == "direct" else buffers).add(
            "raw_boundary" if config["boundary"] == "direct" else "fixed_boundary"
        )
        if set(layer._parameters) != parameters or set(layer._buffers) != buffers:
            raise ValueError("Core scalar parameter/buffer registration differs")
        if any(
            tuple(getattr(layer, name).shape) != (width,)
            for name in parameters | buffers
        ):
            raise ValueError("Core scalar parameter shape differs")

    if set(rows) != {name for name, _ in model.named_modules()}:
        raise ValueError("The model contains unregistered shared/hidden modules")
    if (
        set(model._buffers) != {"_lift_indices", "_lift_scales"}
        or model._non_persistent_buffers_set != {"_lift_indices", "_lift_scales"}
        or tuple(model._lift_indices.shape) != (latent_width,)
        or tuple(model._lift_scales.shape) != (latent_width,)
        or model._lift_indices.dtype != torch.int64
        or not torch.equal(
            model._lift_indices, torch.arange(latent_width) % (2 * width)
        )
        or not bool((model._lift_scales > 0).all())
    ):
        raise ValueError("Unsupported redundant-lift buffer structure")

    parameter_metadata, buffer_metadata = {}, {}
    for name, value in model.named_parameters():
        if (
            value.device.type != "cpu"
            or value.dtype != torch.float64
            or not bool(torch.isfinite(value).all())
        ):
            raise ValueError("All model parameters must be finite CPU float64")
        parameter_metadata[name] = {
            "shape": list(value.shape),
            "dtype": str(value.dtype),
            "requires_grad": value.requires_grad,
        }
    for name, value in model.named_buffers():
        if value.device.type != "cpu" or not bool(torch.isfinite(value).all()):
            raise ValueError("All model buffers must be finite CPU tensors")
        if name != "_lift_indices" and value.dtype != torch.float64:
            raise ValueError("Floating model buffers must be CPU float64")
        owner, _, local = name.rpartition(".")
        parent = model if not owner else model.get_submodule(owner)
        buffer_metadata[name] = {
            "shape": list(value.shape),
            "dtype": str(value.dtype),
            "persistent": local not in parent._non_persistent_buffers_set,
            "tensor_sha256": tensor_digest(value),
        }
    snapshot = {
        "schema": EXECUTION_PROFILE,
        "config": config,
        "modules": rows,
        "parameter_metadata": parameter_metadata,
        "buffers": buffer_metadata,
        "parameter_state_sha256": tensor_digest(model.state_dict()),
        "global_hooks_absent": sorted(global_hooks),
        "instance_overrides_absent": True,
        "torch_version": str(torch.__version__),
        "torch_num_threads": torch.get_num_threads(),
        "torch_num_interop_threads": torch.get_num_interop_threads(),
        "torch_deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "source_sha256": _source_pins(
            (
                "sampled_action_cv_execution_v1.py",
                "sampled_action_cv_model_v1.py",
                "sampled_action_cv_core_v1.py",
                "sampled_hepta_torch_v3.py",
                "sampled_hepta_torch_logmass_v4.py",
                "sampled_hepta_inference_v3.py",
                "sampled_hepta_kernel_v3.py",
                "hepta_transport_stability_v3.py",
                "hepta_core.py",
                "model.py",
                "model_v3.py",
            )
        ),
        "scope": "closed declared Python module profile; not arbitrary-process or physical-law attestation",
    }
    # Keep direct comparisons valid after an audit JSON round trip (notably
    # LayerNorm's normalized_shape, which is a tuple on the live module).
    return json.loads(json.dumps(snapshot, sort_keys=True, allow_nan=False))
