"""Same owner, original models and typed codec for one paid pruned decision."""
from dataclasses import asdict
from pathlib import Path
import time
from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from shared_capture_copy_retained_v1.storage_joint_bridge import JointForward
from shared_capture_copy_retained_v1.storage_bindings import BindingScope
from shared_capture_copy_retained_v1.storage_bindings import source_generation as retained_source_generation
from shared_capture_copy_retained_v1.retained_contract import MEMBERS
from joint_state_v1.joint_owner import JointOwner, CONTROL_ACTIONS
from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
from video_adapter import VideoAdapter, ALLOWED_ACTIONS
from shared_capture_conditional_selector_v1.return_contract import digest, sha, canonical
from shared_capture_copy_catalog_v1.copy_catalog import AXES, FULL_LIMITS, PRICE_SPEC, PROFILE_SPEC, catalog_identity
from .pruned_selector import objective_manifest, execution_generation, RETAINED_SOURCE_GENERATION
from .pruned_contract import source_generation as actual_source_generation, strict_object
from .pruned_factory import FrozenPrunedSelectorFactory
from .pruned_decision import PrunedPaidDecisionAdapter, strict_json
from .pruned_image import ImageChoiceAdapter
from .pruned_video import DeferredVideoAdapter
from . import pruned_dispatch
from .pruned_storage import observe_producers, metrics

class PrunedCatalogSession:
    run_id = "copy-pruned"
    batch_prefix = "pruned"
    def __init__(self, pool, bank, request_id, directory, *, bank_path, bank_pin,
                 bank_canonical_digest, collector_sha, scorer_sha, source_generation,
                 binary, restore=False):
        started = time.perf_counter()
        for value in (bank_canonical_digest, collector_sha, scorer_sha, source_generation):
            sha(value, "externally pinned task and original bank provenance")
        if type(restore) is not bool: raise ValueError("explicit create or restore")
        if (source_generation != actual_source_generation()
                or retained_source_generation() != RETAINED_SOURCE_GENERATION):
            raise ValueError("complete new source pin and unchanged qualified typed-storage source")
        self.source_generation = source_generation
        self.registry = CaptureRegistry(pool, bank, request_id)
        self.directory = Path(directory)
        family = self.registry.generation
        self.generation = execution_generation(family, source_generation)
        self.objective = objective_manifest(family, bank_canonical_digest, source_generation)
        objective = digest(self.objective)
        resources = dict(schema="hepta.copy-pruned-real-resources.v1",
            original_model_resources=self.registry.resources, hard_limits=list(FULL_LIMITS),
            owner_operations_limit=32, prices=PRICE_SPEC, profile=PROFILE_SPEC,
            registered_copy_is_not_free=True, copy_quote=[0,0,0,3136],
            copy_raw_and_normalization_after_real_admission=True,
            copy_explicit_output_clones_bytes=6272,
            model_asset_loading_is_already_performed_and_not_erased=True,
            host_read_hash_normalize_clone_serialize_and_replay_measured_separately=True,
            physical_axis_scope="original dense neural MAC/root/event plus logical production bytes",
            aggregate_host_cpu_instructions_not_claimed=True,
            model_family_generation=family, execution_generation=self.generation,
            source_generation=source_generation, retained_source_generation=RETAINED_SOURCE_GENERATION,
            no_proof_host_cost_is_erased_or_claimed_to_be_native_work=True)
        self.resources, self.resource_digest = resources, digest(resources)
        request = self.registry.support()
        def binding(actions, role):
            return Binding(self.generation, objective, action_set_digest(actions),
                digest(dict(request=request, role=role, catalog_identity=catalog_identity(),
                    original_decoder_family=family, source_generation=source_generation)),
                self.resource_digest)
        image_binding = binding(ImageChoiceAdapter.allowed_actions, "image_choice")
        video_binding = binding(ALLOWED_ACTIONS, "video_original_with_admitted_raw")
        decision_binding = binding(PrunedPaidDecisionAdapter.allowed_actions, "paid_plan")
        control_binding = binding(CONTROL_ACTIONS, "controller")
        original = dict(controller=control_binding, decision=decision_binding,
                        image=image_binding, video=video_binding)
        self.storage_binding = BindingScope(tuple((key, original[key]) for key in MEMBERS))
        bound = self.storage_binding.bound()
        control_binding, decision_binding = bound["controller"], bound["decision"]
        image_binding, video_binding = bound["image"], bound["video"]
        self.base_resource_digest = self.resource_digest
        self.resource_digest = control_binding.resource_profile_digest
        typed = self.registry.request["input_tensor_digests"]
        image = ImageChoiceAdapter(self.registry.models["image"], image_binding, typed["image"],
            None if restore else lambda: self.registry.raw_input("image"))
        video = DeferredVideoAdapter(
            VideoAdapter(self.registry.models["video"], video_binding, typed["video"]), video_binding,
            None if restore else lambda: self.registry.raw_input("video"))
        self.factory = None if restore else FrozenPrunedSelectorFactory(bank_path, bank_pin,
            bank_canonical_digest, family, collector_sha, scorer_sha, source_generation,
            binary, self.directory/"native")
        decision = PrunedPaidDecisionAdapter(decision_binding, self.registry.request["capture_id"],
            self.registry.request["past_sha256"], family, source_generation, self.factory,
            None if restore else lambda: self.registry.bank.raw(request_id, "video"), self.storage_binding)
        adapters = dict(image=(image, image_binding), video=(video, video_binding),
                        decision=(decision, decision_binding))
        self.owner = JointOwner(self.directory/"owner.sqlite3") if restore else JointOwner.create(
            self.directory/"owner.sqlite3")
        if restore:
            self.joint = JointForward.restore(self.owner, "copy-pruned", control_binding, adapters,
                                              self.storage_binding)
        else:
            self.owner.create_run("copy-pruned", Cost(**dict(zip(AXES, FULL_LIMITS))), objective,
                                 maximum_operations=32, maximum_retained_bytes=4*1024*1024)
            control = dict(schema="hepta.joint-controller-state.v1", phase="NEW",
                profile="hepta.copy-catalog-real.v1", objective_digest=objective,
                execution_generation=self.generation, original_decoder_family=family,
                catalog_identity=catalog_identity(), source_generation=source_generation)
            self.joint = JointForward.register(self.owner, "copy-pruned", control_binding,
                                               control, adapters, self.storage_binding)
        for adapter in (decision, image, video): adapter.attach(self.joint)
        self.producer_observation = observe_producers(self.joint)
        if restore:
            saved = self.joint.members["decision"].payload
            if saved["value_json"] is None:
                raise ValueError("restore consumes an existing paid plan; no raw/bank/native replanning")
            proof = strict_object(saved["storage_proof_json"], 16384)
            if canonical(proof["scope"]["producers"]) != canonical(self.producer_observation):
                raise ValueError("restored producers differ from the original persisted observation")
        self.bindings = dict(controller=asdict(control_binding),
            members={k: asdict(m.binding) for k,m in self.joint.members.items()})
        self.before_parameters = pool.parameter_digests()
        self.session_prepare_wall_seconds = time.perf_counter() - started

    def setup(self):
        return pruned_dispatch.setup(self.joint, "pruned.setup")

    def plan(self):
        return pruned_dispatch.plan_once(self.joint, "pruned.plan")

    def step(self):
        slot = self.joint.control.get("conditional_slot")
        return pruned_dispatch.dispatch_slot(self.joint, "pruned.slot."+str(slot))

    def finish(self):
        results = []
        if self.joint.control["phase"] == "READY":
            results.append(pruned_dispatch.cleanup(self.joint, "pruned.cleanup"))
        if self.joint.control["phase"] == "CLEANED":
            results.append(pruned_dispatch.close(self.joint, "pruned.close"))
        if self.joint.control["phase"] != "TERMINAL":
            raise ValueError("no successful terminal cleanup")
        return tuple(results)

    def value(self):
        text = self.joint.members["decision"].payload["value_json"]
        return None if text is None else strict_json(text)

    def verify_models_unchanged(self):
        self.registry.pool.verify_unchanged()
        if self.registry.parameter_digests() != self.before_parameters:
            raise ValueError("no parameter update or model-family substitution")

    def observation(self):
        j = self.joint
        value = dict(owner=self.owner.inspect(j.frontier.run_id),
            controller=dict(j.control), bindings=self.bindings,
            frontiers=dict(controller=asdict(j.frontier),
                **{k:asdict(m.frontier) for k,m in j.members.items()}),
            progress={k:dict(phase=m.payload["phase"], action_index=m.payload["action_index"],
                outputs=len(m.payload.get("history", []))) for k,m in j.members.items()},
            raw_attempts=dict(self.registry.raw_attempts), raw_returns=dict(self.registry.raw_returns),
            bank_read_log=list(self.registry.bank.read_log),
            native_history=j.members["decision"].adapter.history,
            image_host_history=j.members["image"].adapter.host_history,
            video_host_history=j.members["video"].adapter.host_history,
            neural_calls={k:m.adapter.physical_calls for k,m in j.members.items()},
            storage_binding=self.storage_binding.as_record(),
            storage_observation_metrics=metrics(),
            producer_observation=self.producer_observation,
            session_prepare_wall_seconds=self.session_prepare_wall_seconds,
            retained_source_generation=RETAINED_SOURCE_GENERATION,
            failed=j.failed, pending=j.pending is not None,
            external_delivery_acknowledged=False, true_conditional_error_bound=None)
        return strict_object(canonical(value).decode(), 1048576)
