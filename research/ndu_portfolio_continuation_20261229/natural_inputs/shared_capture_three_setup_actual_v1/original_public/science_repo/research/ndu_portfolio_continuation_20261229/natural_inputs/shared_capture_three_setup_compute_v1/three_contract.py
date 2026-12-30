"""A distinct three-member, first-setup query and truthful 1,100,000-tick tariff."""
from dataclasses import asdict,dataclass
import copy
from shared_capture_copy_catalog_v1.copy_catalog import (
    AXES,FULL_LIMITS,HORIZON,PROFILE,PRICE_SPEC as OLD_PRICE,all_plans as original_plans,action_cost)
from shared_capture_conditional_selector_v1.return_contract import (
    canonical,digest,sha,integer,validate_features)
from shared_capture_compute_choice_v1.choice_contract import exact_profile,Unsupported

SCALE=10_000_000_000
MEMBERS=("controller","image","video")
CONTROL_PROFILE="hepta.copy-three-paid-setup.v1"
VALUE_SCHEMA="hepta.copy-three-compute-value.v1"
WIRE="hepta.copy-three-f32-tree-wire.v1"
MAX_RETAINED=4194304
MAX_OWNER_OPERATIONS=32
FIXED_SETUP_TICKS=1100000
MAX_NATIVE_WORK=10000000
MAX_VALUE_BYTES=65536
MAX_PROOF_BYTES=16384
POLICIES=("fixed_direct_copy4","prefix_bounds_then_one_native")
PRICE_SPEC=dict(OLD_PRICE,schema="hepta.copy-three-prices.v1",selector_reservations=0,
    setup_coordinator_operations=1,
    setup_scope="one actual pending controller setup contains the paid decision")

@dataclass(frozen=True)
class SetupQuery:
    run_id:str
    capture_id:str
    past_rgb_sha256:str
    features:dict
    model_family_generation:str
    objective_digest:str
    binding_set_digest:str
    admitted_batch_digest:str
    owner_anchor_digest:str
    storage_scope_digest:str
    remaining:tuple
    used_operations_post_admit:int
    maximum_operations:int
    future_targets_exposed:bool=False
    def __post_init__(self):
        if not all(type(v) is str and 1<=len(v)<=96 for v in (self.run_id,self.capture_id)):
            raise Unsupported("fixed run and capture identifiers")
        for k in ("past_rgb_sha256","model_family_generation","objective_digest",
                  "binding_set_digest","admitted_batch_digest","owner_anchor_digest","storage_scope_digest"):
            sha(getattr(self,k),"actual three-member setup query")
        validate_features(self.features)
        if type(self.remaining) is not tuple or self.remaining!=FULL_LIMITS:
            raise Unsupported("the frozen full-capacity starting profile only")
        for x in self.remaining:integer(x,(1<<63)-1,"remaining axis")
        if (type(self.used_operations_post_admit) is not int or self.used_operations_post_admit!=1
                or type(self.maximum_operations) is not int or self.maximum_operations!=32
                or self.future_targets_exposed is not False):
            raise Unsupported("one actual setup ticket; never the old used=3 query")
    def identity(self):return digest(asdict(self))

def all_plans():
    """Same executable slots/physical work; no nonexistent decision-stop charge."""
    exact_profile()
    if (OLD_PRICE["owner_operation_ticks"]!=100000 or OLD_PRICE["selector_fixed_ticks"]!=1000000
            or tuple(OLD_PRICE["resource_ticks_per_unit"])!=(10,1000000,10000,10)
            or OLD_PRICE["native_tick_price"]!=1):
        raise Unsupported("unchanged economic price units")
    plans=copy.deepcopy(original_plans())
    for plan in plans:
        plan["cleanup_owner_operations"]-=1
        plan["steps"][-1]["fee_rate_ticks"]-=100000
        if (plan["cleanup_owner_operations"]!=1+int(plan["image_mode"]=="absent")+int(plan["video"]<4)
                or 1+plan["generation_owner_operations"]+plan["cleanup_owner_operations"]+1>32):
            raise Unsupported("actual three-member cleanup and owner quota")
        for step in plan["steps"]:
            if not 0<=step["fee_rate_ticks"]<=312500000:
                raise Unsupported("same closed rate domain")
    return plans

def catalog(query):
    if type(query) is not SetupQuery:raise Unsupported("distinct nominal SetupQuery")
    plans=all_plans()
    if any(any(c>b for c,b in zip(p["physical_cost"],query.remaining)) for p in plans):
        raise Unsupported("all fifteen plans must be physically feasible")
    return plans

def catalog_identity():
    return digest(dict(schema="hepta.copy-three-catalog.v1",profile_f64=list(PROFILE),
        horizon=8,setup_outer_layers=1,prices=PRICE_SPEC,limits=list(FULL_LIMITS),
        members=list(MEMBERS),maximum_operations=32,plans=all_plans()))
