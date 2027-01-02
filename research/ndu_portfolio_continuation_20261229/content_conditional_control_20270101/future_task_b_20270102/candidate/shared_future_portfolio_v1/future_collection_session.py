"""Original transactional owner collecting a fixed future-output plan."""
from dataclasses import asdict
from pathlib import Path
from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import JointOwner, CONTROL_ACTIONS
from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from .future_catalog import AXES, FULL_LIMITS, PRICE_SPEC, PROFILE_SPEC, catalog_identity
from .future_choice import FutureChoiceAdapter
from .future_collection_decision import FutureCollectionDecision
from .future_json import strict_json
from . import future_dispatch


class FutureCollectionSession:
    def __init__(self, pool, bank, request_id, directory, *, fixed_plan_key,
                 source_generation, last_frame_tensor_digest, restore=False):
        sha(source_generation, 'complete frozen future collection source')
        sha(last_frame_tensor_digest, 'past-only normalized frame3 digest')
        if type(restore) is not bool:
            raise ValueError('explicit create or active checkpoint restore')
        self.registry = CaptureRegistry(pool, bank, request_id)
        self.directory = Path(directory)
        self.log_start = len(bank.read_log)
        family = self.registry.generation
        self.generation = digest(dict(schema='hepta.future-collection-execution.v1',
            original_decoder_family=family, new_source_generation=source_generation,
            catalog_identity=catalog_identity(), weights_changed=False))
        self.objective = dict(schema='hepta.future-collection-objective.v1',
            purpose='collect paired training outcomes before any NDU choice is fitted',
            original_decoder_family=family, source_generation=source_generation,
            future_task=PROFILE_SPEC, prices=PRICE_SPEC, catalog_identity=catalog_identity(),
            optimality_claim=False, learned_image_is_original_reconstruction_decoder=True)
        objective = digest(self.objective)
        self.resources = dict(schema='hepta.future-collection-resources.v1',
            original_model_resources=self.registry.resources, hard_limits=list(FULL_LIMITS),
            owner_operations_limit=32, prices=PRICE_SPEC,
            physical_axis_scope='dense neural MAC/root/event plus logical produced bytes',
            host_read_hash_normalize_clone_serialize_restore_measured_separately=True,
            persistence_is_not_zero_cpu_cost=True, model_load_already_performed=True,
            input_preparation_is_separate_measured_work=True,
            model_family_generation=family, execution_generation=self.generation)
        self.resource_digest = digest(self.resources)
        row = self.registry.request
        request = dict(schema='hepta.future-collection-request-support.v1',
            original_past_only_policy_manifest=bank.manifest_identity,
            request_id=request_id, capture_id=row['capture_id'], split=row['split'],
            window_start=0, past_frames=[0, 1, 2, 3],
            image_input_frame=3, image_target_frame=4, video_target_frames=[4, 5, 6, 7],
            past_sha256=row['past_sha256'], observed_image_sha256=row['image_sha256'],
            input_tensor_digests=row['input_tensor_digests'],
            observed_last_frame_tensor_digest=last_frame_tensor_digest,
            future_payload_read=False, independent_sensor_pair=False,
            unavailable_modalities=['text', 'speech'], semantic_quality_claim=False)
        def binding(actions, role):
            return Binding(self.generation, objective, action_set_digest(actions),
                digest(dict(request=request, role=role, catalog_identity=catalog_identity(),
                    original_decoder_family=family, source_generation=source_generation)),
                self.resource_digest)
        image_binding = binding(('initialize', 'readout', 'stop'), 'image_choice')
        video_binding = binding(('initialize', 'readout', 'advance', 'stop'), 'video_choice')
        decision_binding = binding(FutureCollectionDecision.allowed_actions, 'paid_fixed_plan')
        control_binding = binding(CONTROL_ACTIONS, 'controller')
        typed = row['input_tensor_digests']
        image = FutureChoiceAdapter('image', self.registry.models['image'], image_binding, typed['image'],
            None if restore else lambda: self.registry.raw_input('image'))
        video = FutureChoiceAdapter('video', self.registry.models['video'], video_binding, typed['video'],
            None if restore else lambda: self.registry.raw_input('video'), last_frame_tensor_digest)
        decision = FutureCollectionDecision(decision_binding, row['capture_id'], row['past_sha256'],
            family, fixed_plan_key, None if restore else lambda: bank.raw(request_id, 'video'))
        adapters = dict(image=(image, image_binding), video=(video, video_binding),
                        decision=(decision, decision_binding))
        self.owner = JointOwner(self.directory/'owner.sqlite3') if restore else JointOwner.create(
            self.directory/'owner.sqlite3')
        if restore:
            self.joint = JointForward.restore(self.owner, 'future-collection', control_binding, adapters)
        else:
            self.owner.create_run('future-collection', Cost(**dict(zip(AXES, FULL_LIMITS))), objective,
                                 maximum_operations=32, maximum_retained_bytes=4*1024*1024)
            control = dict(schema='hepta.joint-controller-state.v1', phase='NEW',
                profile='hepta.future-collection.v1', objective_digest=objective,
                execution_generation=self.generation, original_decoder_family=family,
                catalog_identity=catalog_identity(), source_generation=source_generation)
            self.joint = JointForward.register(self.owner, 'future-collection', control_binding,
                                               control, adapters)
        for adapter in (decision, image, video):
            adapter.attach(self.joint)
        self.bindings = dict(controller=asdict(control_binding),
            members={k: asdict(m.binding) for k, m in self.joint.members.items()})
        self.before_parameters = pool.parameter_digests()

    def setup(self):
        return future_dispatch.setup(self.joint, 'future.setup')

    def plan(self):
        return future_dispatch.plan_once(self.joint, 'future.plan')

    def step(self):
        slot = self.joint.control.get('conditional_slot')
        return future_dispatch.dispatch_slot(self.joint, 'future.slot.'+str(slot))

    def finish(self):
        results = []
        if self.joint.control['phase'] == 'READY':
            results.append(future_dispatch.cleanup(self.joint, 'future.cleanup'))
        if self.joint.control['phase'] == 'CLEANED':
            results.append(future_dispatch.close(self.joint, 'future.close'))
        if self.joint.control['phase'] != 'TERMINAL':
            raise ValueError('complete future-output cleanup required')
        return tuple(results)

    def value(self):
        text = self.joint.members['decision'].payload['value_json']
        return None if text is None else strict_json(text)

    def verify_models_unchanged(self):
        self.registry.pool.verify_unchanged()
        if self.registry.parameter_digests() != self.before_parameters:
            raise ValueError('original selected decoder weights changed')

    def observation(self):
        j = self.joint
        value = dict(owner=self.owner.inspect(j.frontier.run_id), controller=dict(j.control),
            bindings=self.bindings, frontiers=dict(controller=asdict(j.frontier),
                **{k: asdict(m.frontier) for k, m in j.members.items()}),
            progress={k: dict(phase=m.payload['phase'], action_index=m.payload['action_index'],
                             outputs=len(m.payload.get('history', []))) for k, m in j.members.items()},
            raw_attempts=dict(self.registry.raw_attempts), raw_returns=dict(self.registry.raw_returns),
            bank_read_log=list(self.registry.bank.read_log[self.log_start:]),
            decision_history=j.members['decision'].adapter.history,
            member_host_history={k: j.members[k].adapter.host_history for k in ('image', 'video')},
            neural_calls={k: m.adapter.physical_calls for k, m in j.members.items()},
            failed=j.failed, pending=j.pending is not None,
            optimality_claim=False, external_delivery_acknowledged=False)
        return strict_json(canonical(value).decode())
