"""Small evidence facade over the new core; no alternate NDU planner."""
from shared_capture_copy_catalog_v1.copy_session import CopyCatalogSession
from shared_capture_copy_catalog_v1.copy_catalog import AXES, PROFILE_SPEC, PRICE_SPEC
from shared_capture_conditional_data_v1.bank_contract import score_rule
from .q_io import decoded, canonical

def model_flags(pool):
    return {k:dict(training={n:m.training for n,m in model.named_modules()},
        requires_grad={n:p.requires_grad for n,p in model.named_parameters()})
        for k,model in pool.models.items()}

def common_problem(registry):
    r=registry.request
    return dict(schema="hepta.copy-catalog-payoff-feasibility.v1",
        request_id=r["request_id"], capture_id=r["capture_id"],past_sha256=r["past_sha256"],
        input_tensor_digests=r["input_tensor_digests"], model_family_generation=registry.generation,
        hard_limits=dict(zip(AXES,(2506240,10,476,52288))),owner_operation_limit=32,
        dynamics_F64=PROFILE_SPEC["profile_F64"],horizon=8,score_rule=score_rule(),
        unit_prices=PRICE_SPEC,known_image_delivery_slot=1,current_future_supplied=False)

class Session(CopyCatalogSession):
    key="ndu"
    run_id="copy-catalog"
    batch_prefix="copy"
    def __init__(self,pool,bank,request_id,directory,arguments):
        super().__init__(pool,bank,request_id,directory,**arguments)
        self.problem=common_problem(self.registry)
        self.before_flags=model_flags(pool)

    def view(self):
        row=self.observation()
        row["members"]=row.pop("progress")
        return row

    def native_history(self): return self.joint.members["decision"].adapter.history

    def check_model_unchanged(self):
        self.verify_models_unchanged()
        if model_flags(self.registry.pool)!=self.before_flags:raise ValueError("original inference flags")

    def pure_observation(self):
        return decoded(canonical(dict(view=self.view(),native=self.native_history(),
                                      parameters=self.registry.parameter_digests(),
                                      flags=model_flags(self.registry.pool))))
