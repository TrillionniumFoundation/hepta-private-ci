"""An evidence facade; all decisions and transitions call the new production core."""
from dataclasses import asdict
import torch
from state_codec import tree_digest
from shared_capture_three_setup_compute_v1.three_session import ThreeSetupSession
from shared_capture_three_setup_compute_v1.three_contract import PRICE_SPEC,FULL_LIMITS,AXES
from shared_capture_conditional_data_v1.bank_contract import score_rule
from .tq_io import deep,canonical,identity

def model_flags(pool):
    return {k:dict(training={n:m.training for n,m in model.named_modules()},
        requires_grad={n:p.requires_grad for n,p in model.named_parameters()})
        for k,model in pool.models.items()}

class Session(ThreeSetupSession):
    batch_prefix="three"
    def __init__(self,pool,bank,request,directory,policy,arguments):
        super().__init__(pool,bank,request,directory,policy=policy,**arguments)
        self.before_parameters=pool.parameter_digests()
        self.before_flags=model_flags(pool)
        r=self.registry.request
        self.problem=dict(schema="hepta.copy-three-common-problem.v1",
            request_id=r["request_id"],capture_id=r["capture_id"],past_sha256=r["past_sha256"],
            model_family_generation=self.registry.generation,input_tensor_digests=r["input_tensor_digests"],
            hard_limits=dict(zip(AXES,FULL_LIMITS)),maximum_operations=32,
            maximum_retained_bytes=4194304,prices=PRICE_SPEC,score_rule=score_rule(),
            horizon=8,known_image_delivery_slot=1,current_future_supplied=False,
            complete_measured_host_cost_ticks=None)
    def view(self):
        j=self.joint
        return deep(dict(owner=self.owner.inspect(self.run_id),controller=j.control,
            frontiers={"controller":asdict(j.frontier),**{k:asdict(m.frontier) for k,m in j.members.items()}},
            members={k:dict(phase=m.payload["phase"],action_index=m.payload["action_index"],
                digest=tree_digest(m.payload),history_count=len(m.payload.get("history",[])))
                for k,m in j.members.items()},failed=j.failed,
            pending=None if j.pending is None else [j.pending[0],[asdict(t) for t in j.pending[1]]],
            raw_attempts=self.registry.raw_attempts,raw_returns=self.registry.raw_returns))
    def check_model_unchanged(self):
        self.verify_models_unchanged()
        if model_flags(self.registry.pool)!=self.before_flags:
            raise ValueError("unchanged inference flags")
    def pure_observation(self,meter=None):
        return deep(dict(view=self.view(),native=self.native_history(),
            meter=None if meter is None else meter.totals(),
            parameters=self.registry.parameter_digests(),flags=model_flags(self.registry.pool),
            rng_sha256=identity(bytes(torch.get_rng_state().tolist()))["sha256"]))
