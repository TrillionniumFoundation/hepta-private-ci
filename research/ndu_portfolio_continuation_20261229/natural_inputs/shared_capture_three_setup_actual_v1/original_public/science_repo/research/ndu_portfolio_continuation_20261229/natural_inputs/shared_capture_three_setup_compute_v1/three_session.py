"""Actual three-member owner wiring. No model, raw or native call occurs before setup admission."""
from dataclasses import asdict
import hashlib
from pathlib import Path
import time
from durable_state_v1.budget_types import Binding,Cost,action_set_digest
from joint_state_v1.joint_owner import JointOwner,CONTROL_ACTIONS
from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
from video_adapter import VideoAdapter,ALLOWED_ACTIONS
from state_codec import tree_digest
from .three_contract import (AXES,FULL_LIMITS,MEMBERS,CONTROL_PROFILE,POLICIES,
    PRICE_SPEC,MAX_RETAINED,Unsupported,digest,canonical,sha,catalog_identity)
from .identity import source_identity,objective,BindingScope
from .three_bridge import JointForward
from .three_image import ImageChoiceAdapter
from .three_video import DeferredVideoAdapter
from .setup_planner import SetupPlanner
from .bounded_codec import decode,metrics as codec_metrics
from .value_state import validate_control,read_value
from .host_events import call
from . import controller_dispatch as dispatch

class ThreeSetupSession:
    def __init__(self,pool,policy_inputs,request_id,directory,*,policy,bank_path,bank_pin,
                 bank_canonical_digest,collector_sha,scorer_sha,binary,restore=False):
        self.records=[];started=time.perf_counter_ns()
        row=dict(stage="registration" if not restore else "fresh-restore",host_events=[],
            admitted_setup_fee_ticks=None,pre_admission_host_work_is_not_zero=True)
        self.records.append(row)
        if policy not in POLICIES or type(restore) is not bool:raise Unsupported("fixed route and restore mode")
        for word in (bank_canonical_digest,collector_sha,scorer_sha):sha(word,"frozen task/data identity")
        if (type(bank_pin) is not dict or set(bank_pin)!={"bytes","sha256"} or type(bank_pin["bytes"]) is not int
                or not 0<bank_pin["bytes"]<=1048576):raise Unsupported("bounded immutable train bank pin")
        sha(bank_pin["sha256"],"train bank raw bytes")
        self.registry=call(row,"original-current-capture-registry",CaptureRegistry,pool,policy_inputs,request_id)
        self.directory=Path(directory);self.policy=policy
        if not restore:self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        family=self.registry.generation;source=source_identity();obj=objective(family,bank_canonical_digest)
        self.objective=obj;self.objective_digest=digest(obj)
        self.generation=digest(dict(schema="hepta.copy-three-execution.v1",
            family=family,source_generation=source,model_parameters_changed=False))
        request=self.registry.support()
        resources=digest(dict(schema="hepta.copy-three-original-resource-map.v1",
            original=self.registry.resources,hard_limits=list(FULL_LIMITS),maximum_operations=32,
            prices=PRICE_SPEC,known_image_copy_output_bytes=3136,model_loading_not_erased=True))
        def bind(actions,role):
            return Binding(self.generation,self.objective_digest,action_set_digest(actions),
                digest(dict(request=request,role=role,computation_policy=policy,
                    catalog_identity=catalog_identity(),source_generation=source)),resources)
        originals=(("controller",bind(CONTROL_ACTIONS,"controller")),
            ("image",bind(ImageChoiceAdapter.allowed_actions,"immutable_image_choice")),
            ("video",bind(ALLOWED_ACTIONS,"original_video")))
        self.binding_scope=BindingScope(originals);bound=self.binding_scope.bound()
        typed=self.registry.request["input_tensor_digests"]
        image=ImageChoiceAdapter(self.registry.models["image"],bound["image"],typed["image"],
            None if restore else lambda:self.registry.raw_input("image"))
        video=DeferredVideoAdapter(VideoAdapter(self.registry.models["video"],bound["video"],typed["video"]),
            bound["video"],None if restore else lambda:self.registry.raw_input("video"))
        adapters=dict(image=(image,bound["image"]),video=(video,bound["video"]))
        request_row=self.registry.request
        self.planner=None if restore else SetupPlanner(policy=policy,capture_id=request_row["capture_id"],
            past_sha256=request_row["past_sha256"],past_provider=lambda:self.registry.bank.raw(request_id,"video"),
            model_family_generation=family,bank_path=bank_path,bank_pin=bank_pin,
            bank_canonical_digest=bank_canonical_digest,collector_sha256=collector_sha,
            scorer_sha256=scorer_sha,binary=binary,native_directory=self.directory/"native")
        planner_identity=digest(dict(schema="hepta.copy-three-setup-planner.v1",
            objective_digest=self.objective_digest,policy=policy,capture_id=request_row["capture_id"],
            past_sha256=request_row["past_sha256"],bank_pin=bank_pin))
        if self.planner is not None and self.planner.identity!=planner_identity:
            raise Unsupported("same immutable planner identity")
        self.run_id="copy-three"
        self.owner=JointOwner(self.directory/"owner.sqlite3") if restore else JointOwner.create(self.directory/"owner.sqlite3")
        if restore:
            # Validate payload schemas before requesting an epoch change; no new planner/raw capability.
            call(row,"read-only-before-fence",self._pre_restore,bound,adapters,planner_identity)
            self.joint=call(row,"original-owner-all-three-fence",JointForward.restore,
                self.owner,self.run_id,bound["controller"],adapters,self.binding_scope)
        else:
            self.owner.create_run(self.run_id,Cost(**dict(zip(AXES,FULL_LIMITS))),self.objective_digest,
                maximum_operations=32,maximum_retained_bytes=MAX_RETAINED)
            control=dict(schema="hepta.joint-controller-state.v1",phase="NEW",profile=CONTROL_PROFILE,
                objective_digest=self.objective_digest,execution_generation=self.generation,
                original_decoder_family=family,catalog_identity=catalog_identity(),source_generation=source,
                policy=policy,planner_identity=planner_identity,slot=0,value_json=None,value_digest=None,
                storage_proof_json=None,storage_proof_digest=None,member_digests=None,declared_charged_fee_ticks=0)
            self.joint=call(row,"register-three-complete-snapshots",JointForward.register,
                self.owner,self.run_id,bound["controller"],control,adapters,self.binding_scope)
        for adapter in (image,video):adapter.attach(self.joint)
        self.joint.setup_planner=self.planner
        self.bindings=dict(controller=asdict(bound["controller"]),
            members={k:asdict(bound[k]) for k in ("image","video")})
        row.update(complete=True,wall_ns=time.perf_counter_ns()-started,
            source_generation=source,codec_metrics=codec_metrics(),
            no_setup_admission_implied_by_registration=True)

    def _pre_restore(self,bound,adapters,planner_identity):
        with self.owner._connect() as db:
            db.execute("BEGIN")
            processes={r["process_id"]:dict(r) for r in db.execute(
                "SELECT * FROM processes WHERE run_id=?",(self.run_id,))}
            if set(processes)!=set(MEMBERS):raise Unsupported("fresh restore requires all three")
            for k in MEMBERS:
                row=processes[k]
                import json
                if json.loads(row["binding"])!=asdict(bound[k]):raise Unsupported("same fixed source/task/bindings")
                saved=db.execute("SELECT * FROM snapshots WHERE run_id=? AND process_id=?",
                                 (self.run_id,k)).fetchone()
                raw=saved["payload"]
                if hashlib.sha256(raw).hexdigest()!=saved["payload_digest"]:raise Unsupported("snapshot SHA")
                value=decode(raw)
                if tree_digest(value)!=row["state_digest"]:raise Unsupported("snapshot state")
                if k=="controller":
                    validate_control(value)
                    if (value["phase"] not in ("READY","CLEANED") or value["planner_identity"]!=planner_identity):
                        raise Unsupported("restore only an existing committed plan, never replay setup")
                    chosen=read_value(value["value_json"])["selected_plan"]
                    if any(a=="initialize" for step in chosen["steps"][value["slot"]:] for k,a in step["actions"]):
                        raise Unsupported("raw-free fresh restore requires all selected initializers already committed")
                else:adapters[k][0].validate(value)
            db.execute("COMMIT")

    def _run(self,stage,function,*args):
        row=dict(stage=stage,complete=False,host_events=[],codec_before=codec_metrics())
        self.records.append(row)
        started=time.perf_counter_ns();primary=None
        try:
            row["owner_before"]=call(row,"owner-before",self.owner.inspect,self.run_id)
            result=call(row,"real-owner-operation",function,self.joint,*args)
            row["owner_after"]=call(row,"owner-after",self.owner.inspect,self.run_id)
            row.update(complete=True,declared_charged_fee_ticks=self.joint.control["declared_charged_fee_ticks"])
            return result
        except BaseException as error:
            primary=error;row.update(error_type=type(error).__name__,error=str(error)[:2048],
                complete_measured_failure_cost_ticks=None,
                failure_cost_scope="this wrapper does not infer complete measured failure cost; native W and declared setup fee remain in planning_records or the committed value",
                automatic_reexecution=False)
            raise
        finally:
            try:
                row.update(wall_ns=time.perf_counter_ns()-started,codec_after=codec_metrics())
                if self.planner is not None:
                    import copy
                    row["planning_records"]=copy.deepcopy(self.planner.records)
            except BaseException as secondary:
                row.update(complete=False,retention_error_type=type(secondary).__name__)
                if primary is None:raise

    def setup(self):return self._run("setup",dispatch.setup,"three.setup")
    def step(self):
        return self._run("slot",dispatch.step,"three.slot."+str(self.joint.control["slot"]))
    def finish(self):
        result=[]
        if self.joint.control["phase"]=="READY":result.append(self._run("cleanup",dispatch.cleanup,"three.cleanup"))
        if self.joint.control["phase"]=="CLEANED":result.append(self._run("close",dispatch.close,"three.close"))
        if self.joint.control["phase"]!="TERMINAL":raise Unsupported("successful terminal state")
        return tuple(result)
    def value(self):
        text=self.joint.control["value_json"]
        return None if text is None else read_value(text)
    def native_history(self):return [] if self.planner is None else list(self.planner.records)

    def verify_models_unchanged(self):
        self.registry.pool.verify_unchanged()
        if source_identity()!=self.joint.control["source_generation"]:
            raise Unsupported("no source/model update inside this task")
    def observation(self):
        import copy
        return copy.deepcopy(dict(owner=self.owner.inspect(self.run_id),bindings=self.bindings,
            controller=self.joint.control,codec_metrics=codec_metrics(),records=self.records,
            native_history=self.native_history(),raw_attempts=self.registry.raw_attempts,
            raw_returns=self.registry.raw_returns,
            image_host_history=self.joint.members["image"].adapter.host_history,
            video_host_history=self.joint.members["video"].adapter.host_history,
            logical_neural_calls={k:m.adapter.physical_calls for k,m in self.joint.members.items()},
            model_loading_not_erased=True,external_delivery_acknowledged=False))
