"""Explicit direct baseline and two forced functional profiles, never NDU selections."""
from dataclasses import asdict
from pathlib import Path
from durable_state_v1.budget_types import Binding,Cost,action_set_digest
from joint_state_v1.joint_owner import JointOwner,CONTROL_ACTIONS
from joint_real_forward_v1.joint_bridge import JointForward
from real_adapters import NeuralAdapter
from video_adapter import VideoAdapter,ALLOWED_ACTIONS
from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
from shared_capture_conditional_selector_v1.known_image_copy import KnownImageCopyAdapter
from shared_capture_conditional_selector_v1.return_contract import digest
from shared_capture_copy_catalog_v1.copy_catalog import all_plans,PRICE_SPEC
from .q_contract import AXES,FULL_LIMITS,FIXED_KEYS,CORE_SOURCE_SHA
from .q_io import canonical,decoded
from .q_session import model_flags,common_problem
from .q_fixed_guard import FixedMember

class FixedSession:
    run_id="copy-fixed"
    batch_prefix="fixed"
    def __init__(self,pool,bank,request_id,directory,key):
        if key not in FIXED_KEYS:raise ValueError("three declared non-NDU profiles")
        self.registry=CaptureRegistry(pool,bank,request_id);self.key=key
        self.directory=Path(directory);self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.mode={"direct_copy_and_video":"copy","functional_learned_and_video":"learned",
                   "functional_absent_and_video":"absent"}[key]
        self.plan=next(p for p in all_plans() if p["image_mode"]==self.mode and p["video"]==4)
        self.problem=common_problem(self.registry)
        generation=digest(dict(base_decoder_family=self.registry.generation,
            core_source=CORE_SOURCE_SHA,qualification_profile=key,NN_update=False))
        objective=digest(dict(schema="hepta.copy-catalog-fixed-reference.v1",common_problem=self.problem,
            fixed_policy=key,no_native_plan=True,forced_functional_only=key.startswith("functional_")))
        resources=digest(dict(original=self.registry.resources,physical_limits=FULL_LIMITS,
            owner_limit=32,prices=PRICE_SPEC,raw_after_admission=True,model_load_not_erased=True))
        def bind(actions,kind):
            return Binding(generation,objective,action_set_digest(actions),
                digest(dict(request=self.registry.support(),fixed_policy=key,kind=kind)),resources)
        image_actions=KnownImageCopyAdapter.allowed_actions if self.mode=="copy" else ("initialize","readout","stop")
        ib=bind(image_actions,"image");vb=bind(ALLOWED_ACTIONS,"video");cb=bind(CONTROL_ACTIONS,"controller")
        typed=self.registry.request["input_tensor_digests"]
        original=(KnownImageCopyAdapter(ib,typed["image"]) if self.mode=="copy" else
            NeuralAdapter("image",self.registry.models["image"],ib,typed["image"]))
        image=FixedMember(original,self,lambda:self.registry.raw_input("image"))
        video=FixedMember(VideoAdapter(self.registry.models["video"],vb,typed["video"]),self,
                          lambda:self.registry.raw_input("video"))
        self.owner=JointOwner.create(self.directory/"owner.sqlite3")
        self.owner.create_run(self.run_id,Cost(**dict(zip(AXES,FULL_LIMITS))),objective,
            maximum_operations=32,maximum_retained_bytes=4*1024*1024)
        control=dict(schema="hepta.joint-controller-state.v1",phase="NEW",fixed_policy=key,
            profile="hepta.copy-catalog-fixed-qualification.v1",forced_functional=key.startswith("functional_"),
            objective_digest=objective,core_source_generation=CORE_SOURCE_SHA)
        self.joint=JointForward.register(self.owner,self.run_id,cb,control,
            dict(image=(image,ib),video=(video,vb)))
        self.bindings=dict(controller=asdict(cb),members={k:asdict(m.binding) for k,m in self.joint.members.items()})
        self.before_flags=model_flags(pool);self.before_parameters=pool.parameter_digests()
        self.factory=None

    def setup(self):
        return self.joint.execute("fixed.setup","setup",(),
            lambda c,s,r:dict(c,phase="READY",fixed_slot=0))

    def step(self):
        j=self.joint;j.verify_local();slot=j.control["fixed_slot"]
        if type(slot) is not int or not 0<=slot<8:raise ValueError("fixed next slot")
        actions=tuple((k,a,None) for k,a in self.plan["steps"][slot]["actions"])
        return j.execute("fixed.slot."+str(slot),"dispatch" if actions else "wait",actions,
            lambda c,s,r:dict(c,fixed_slot=slot+1,fixed_members=s))

    def finish(self):
        j=self.joint;j.verify_local()
        if j.control.get("fixed_slot")!=8:raise ValueError("all fixed slots")
        actions=tuple((k,"stop",None) for k in ("image","video") if j.members[k].payload["phase"]!="TERMINAL")
        a=j.execute("fixed.cleanup","cleanup" if actions else "wait",actions,
            lambda c,s,r:dict(c,phase="CLEANED",fixed_members=s))
        b=j.execute("fixed.close","close",(),lambda c,s,r:dict(c,phase="TERMINAL"))
        return a,b

    def value(self):return None
    def native_history(self):return []
    def check_model_unchanged(self):
        self.registry.pool.verify_unchanged()
        if self.registry.parameter_digests()!=self.before_parameters or model_flags(self.registry.pool)!=self.before_flags:
            raise ValueError("fixed original parameters/flags")

    def view(self):
        j=self.joint
        return decoded(canonical(dict(owner=self.owner.inspect(self.run_id),controller=j.control,
            frontiers=dict(controller=asdict(j.frontier),**{k:asdict(m.frontier) for k,m in j.members.items()}),
            members={k:dict(phase=m.payload["phase"],action_index=m.payload["action_index"],
                outputs=len(m.payload["history"])) for k,m in j.members.items()},
            raw_attempts=self.registry.raw_attempts,raw_returns=self.registry.raw_returns,
            bank_read_log=self.registry.bank.read_log,failed=j.failed,pending=j.pending is not None,
            bindings=self.bindings)))
