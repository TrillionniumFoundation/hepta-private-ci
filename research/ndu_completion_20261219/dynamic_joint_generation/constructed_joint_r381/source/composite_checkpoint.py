"""SOURCE_ONLY: strict restoration of the retained original context_ndu CURRENT.

No model invocation, checkpoint construction, or fallback head initialization is
performed by this loader. The caller constructs pinned model types once; all 48
body/head tensors are overwritten before a new Fence can be created.
"""
import hashlib
import io
import json
import torch
from context_stream import ContextHead
from training_models import Fence, tensor_identity
from training_data import flat_tensors

BINDING_BYTES = 12031
BINDING_SHA256 = "dee88b52266072b23d4261387383f7e690428543dba227214b515f2b0727d778"
CHECKPOINT_BYTES = 3597523
CHECKPOINT_SHA256 = "3666b2c57055a86299e3e81bcf945e1f458b2f5588e81109cde4af8176851494"


def restore_complete_context(raw, binding_raw, predictors, loaded,
                             mean_image, label, journal):
    if type(journal) is not dict or journal:
        raise ValueError("a fresh caller-retained restore journal")
    journal.update(status="STARTED", tensors_validated=0, tensors_copied=0,
                   partial_restore_instances_must_be_discarded=False)
    try:
        if (type(raw) is not bytes or len(raw) != CHECKPOINT_BYTES
                or hashlib.sha256(raw).hexdigest() != CHECKPOINT_SHA256
                or type(binding_raw) is not bytes or len(binding_raw) != BINDING_BYTES
                or hashlib.sha256(binding_raw).hexdigest() != BINDING_SHA256):
            raise ValueError("complete original checkpoint and public binding identity")
        declaration = json.loads(binding_raw)
        if (set(predictors) != {"image", "speech"}
                or declaration["input_manifest"] != loaded["before"]["INPUT_MANIFEST.json"]):
            raise ValueError("two predictors and exact original data provenance")
        expected_values = {}
        for kind, seed in (("image", 3301), ("speech", 3302)):
            predictor = predictors[kind]
            if (predictor.architecture != "context" or predictor.kind != kind
                    or type(predictor.head) is not ContextHead
                    or predictor.head.kind != kind or predictor.head.seed != seed):
                raise ValueError("g001/original or absent head is unsupported")
            expected_values.update(predictor.parameters())
            expected_values.update(predictor.buffers())
        if len(expected_values) != 48:
            raise ValueError("44 body and four ContextHead tensors required")
        payload = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
        if (type(payload) is not dict
                or set(payload) != {"models", "accepted_steps", "generation"}
                or payload["accepted_steps"] != 6
                or payload["generation"] != declaration["generation"]
                or type(payload["models"]) is not dict
                or set(payload["models"]) != {"image", "speech"}):
            raise ValueError("exact original CURRENT container and terminal generation")
        values = {}
        for kind in ("image", "speech"):
            group = payload["models"][kind]
            if (type(group) is not dict or set(group) != {"model", "head"}
                    or type(group["model"]) is not dict
                    or type(group["head"]) is not dict):
                raise ValueError("full model and nonmissing head state_dict")
            values.update((kind + "." + n, t) for n, t in group["model"].items())
            values.update((kind + ".context_head." + n, t)
                          for n, t in group["head"].items())
        if set(values) != set(expected_values):
            raise ValueError("strict exact keys; no dropped or implicitly initialized head")
        identities = {}
        for name, target in expected_values.items():
            value = values[name]
            if (type(value) is not torch.Tensor or value.device.type != "cpu"
                    or value.dtype != torch.float64 or value.shape != target.shape
                    or target.dtype != torch.float64 or target.device.type != "cpu"
                    or not bool(torch.isfinite(value).all())):
                raise ValueError("exact finite CPU float64 tensor: " + name)
            identities[name] = tensor_identity(value)
            journal["tensors_validated"] += 1
        if identities != declaration["tensor_identities"]:
            raise ValueError("all 48 actual terminal parameter content identities")
        if (mean_image.shape != (1, 28, 28) or mean_image.dtype != torch.float64
                or mean_image.device.type != "cpu"
                or not torch.equal(mean_image,
                                   loaded["datasets"]["train"]["image"]["target"].mean(
                                       dim=0, keepdim=True))):
            raise ValueError("same-precision train-only mean-image baseline")
        with torch.no_grad():
            for name, target in expected_values.items():
                target.copy_(values[name])
                journal["tensors_copied"] += 1
        if {n: tensor_identity(t) for n, t in expected_values.items()} != identities:
            raise ArithmeticError("complete restoration readback")
        data = {}
        for split, dataset in loaded["datasets"].items():
            data.update((split + "." + name, tensor)
                        for name, tensor in flat_tensors(dataset).items())
        data["baseline.mean_image"] = mean_image
        fence = Fence(predictors, data, label)
        binding = {
            "architecture": "context", "generation": fence.generation,
            "parameter_identities": fence.values,
            "implicit_head_initialization": False,
            "head_origin": "complete_context_checkpoint",
            "checkpoint_sha256": CHECKPOINT_SHA256,
            "checkpoint_bytes": CHECKPOINT_BYTES,
            "original_generation": declaration["generation"],
            "original_accepted_steps": 6,
        }
        journal.update(status="COMPLETE", binding=binding)
        return fence, binding
    except BaseException as error:
        journal.update(
            status="FAILED", partial_restore_instances_must_be_discarded=True,
            primary_error={"type": type(error).__name__, "message": str(error)},
        )
        raise
