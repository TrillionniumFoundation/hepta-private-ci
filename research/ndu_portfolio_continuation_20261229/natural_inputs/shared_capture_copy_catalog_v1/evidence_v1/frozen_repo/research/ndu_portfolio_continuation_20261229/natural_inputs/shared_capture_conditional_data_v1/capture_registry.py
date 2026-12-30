"""New per-capture support over the two exact already-qualified model classes."""
from dataclasses import asdict
import hashlib
from pathlib import Path

import torch

from durable_state_v1.budget_types import Binding, action_set_digest
from real_adapters import NeuralAdapter
from state_codec import tree_digest
from video_adapter import VideoAdapter, ALLOWED_ACTIONS
from shared_capture_joint_v1.shared_capture_registry import SharedCaptureRegistry

from . import bank_contract as contract

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

class ModelPool:
    """The old registry is used only to reload original model assets, never its raw views."""
    def __init__(self, repo, bank):
        self.repo = Path(repo).resolve()
        self.legacy = SharedCaptureRegistry(self.repo, bank.model_assets_root,
            contract.MODEL_INPUT_MANIFEST["sha256"])
        if (self.legacy.raw_attempts != {"image":0,"video":0}
                or self.legacy.raw_returns != {"image":0,"video":0}):
            raise ValueError("model asset loading unexpectedly consumed an original request")
        self.models = dict(self.legacy.models)
        self.sources = {"capture_registry.py":sha(Path(__file__).read_bytes()),
            "bank_contract.py":sha(Path(__file__).with_name("bank_contract.py").read_bytes())}
        self.generation = contract.digest(dict(schema="hepta.shared-capture-model-pool.v1",
            original_generation=self.legacy.generation, checkpoint_sha256=contract.CHECKPOINTS,
            new_composition_sources=self.sources, input_context_not_part_of_model_generation=True))
        self.resources = dict(schema="hepta.shared-capture-trajectory-resources.v1",
            units=dict(dense_macs="actual executed dense forward multiply-accumulates",
                neural_calls="actual stem or learned decoder root entries", events="batch times stem events",
                output_bytes="new committed logical float32 output bytes"),
            action_costs=contract.COSTS, full_path=contract.FULL_COST,
            model_load_and_feature_and_host_work_counted_separately=True,
            retained_storage_additional_to_four_axes=True, source_identity=self.sources,
            original_resource_identity=self.legacy.resource_digest)
        self.resource_digest = contract.digest(self.resources)
        self.before_parameters = self.parameter_digests()
        self.bank_identity = bank.manifest_identity

    def parameter_digests(self):
        return {kind:tree_digest(dict(model.state_dict())) for kind,model in self.models.items()}

    def verify_unchanged(self):
        if self.parameter_digests() != self.before_parameters:
            raise ValueError("frozen selected model weights changed")
        if (self.legacy.raw_attempts != {"image":0,"video":0}
                or self.legacy.raw_returns != {"image":0,"video":0}):
            raise ValueError("the historical bear request was read instead of the current capture")

class CaptureRegistry:
    def __init__(self, pool, bank, request_id):
        if type(pool) is not ModelPool or pool.bank_identity != bank.manifest_identity:
            raise ValueError("one frozen pool and the same prepared policy bank")
        self.pool, self.bank = pool, bank
        self.request = bank.request(request_id)
        self.models, self.generation = dict(pool.models), pool.generation
        self.sources = dict(pool.sources)
        self.resources, self.resource_digest = dict(pool.resources), pool.resource_digest
        self.raw_attempts = {kind:0 for kind in contract.KINDS}
        self.raw_returns = {kind:0 for kind in contract.KINDS}

    def support(self):
        row = self.request
        return dict(schema="hepta.shared-capture-current-request-support.v1",
            policy_manifest=self.bank.manifest_identity, source_digest=self.bank.source_digest,
            feature_schema_digest=self.bank.feature_schema_digest,
            score_schema_digest=contract.digest(contract.score_rule()), request_id=row["request_id"],
            capture_id=row["capture_id"], split=row["split"], window_start=0,
            past_frames=[0,1,2,3], image_target_frame=3, future_video_frames=[4,5,6,7],
            past_sha256=row["past_sha256"], image_sha256=row["image_sha256"],
            future_target_identity_supplied=False, future_payload_read=False,
            input_tensor_digests=dict(row["input_tensor_digests"]),
            image_is_known_past_reconstruction=True, independent_sensor_pair=False,
            unavailable_modalities=["text","speech"], semantic_quality_claim=False,
            current_request_not_the_original_bear_loader_metadata=True)

    def adapters(self, objective_digest):
        result = {}
        for kind in contract.KINDS:
            actions = ("initialize","readout","stop") if kind=="image" else ALLOWED_ACTIONS
            support = dict(request=self.support(), consumed_view=kind,
                output_frames=[3] if kind=="image" else [4,5,6,7])
            binding = Binding(self.generation, objective_digest, action_set_digest(actions),
                contract.digest(support), self.resource_digest)
            typed = self.request["input_tensor_digests"][kind]
            adapter = (NeuralAdapter("image", self.models[kind], binding, typed) if kind=="image"
                else VideoAdapter(self.models[kind], binding, typed))
            result[kind] = (adapter,binding)
        return result

    def raw_input(self, kind):
        if kind not in contract.KINDS:
            raise ValueError("only actual image and video context views")
        self.raw_attempts[kind] += 1
        if self.raw_attempts[kind] != 1:
            raise ValueError("collector initializes each member exactly once")
        raw = self.bank.raw(self.request["request_id"], kind)
        if kind=="image":
            value = torch.frombuffer(bytearray(raw),dtype=torch.uint8).reshape(1,28,28).float()/255
        else:
            value = torch.frombuffer(bytearray(raw),dtype=torch.uint8).reshape(
                1,4,32,32,3).permute(0,1,4,2,3).contiguous().float()/255
        if tree_digest(value) != self.request["input_tensor_digests"][kind]:
            raise ValueError("actual typed input differs from prepared current-capture identity")
        self.raw_returns[kind] += 1
        return value

    def parameter_digests(self):
        return self.pool.parameter_digests()
