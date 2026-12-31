"""The new execution identity is separate from its unchanged decoder family."""
from dataclasses import asdict,dataclass,replace
import hashlib
from pathlib import Path
from durable_state_v1.budget_types import Binding
from shared_capture_copy_catalog_v1.copy_native import BINARY_PIN
from shared_capture_compute_choice_v1.pending_context import STORAGE_GENERATION
from .three_contract import (MEMBERS,FULL_LIMITS,PRICE_SPEC,PROFILE,CONTROL_PROFILE,WIRE,
    POLICIES,FIXED_SETUP_TICKS,MAX_RETAINED,Unsupported,digest,sha,catalog_identity)

EXECUTABLES=("bounded_codec.py","controller_dispatch.py","execution_guard.py","host_events.py","identity.py","native_value.py","paid_query.py","prefix_bounds.py","producer_guard.py","retained_bounds.py","setup_planner.py","setup_scope.py","three_bridge.py","three_contract.py","three_graph.py","three_image.py","three_session.py","three_video.py","typed_wire.py","value_state.py","wire_contract.py",)

def source_identity():
    root=Path(__file__).resolve().parent
    return digest(dict(schema="hepta.copy-three-source.v1",files=[
        dict(path=n,sha256=hashlib.sha256((root/n).read_bytes()).hexdigest()) for n in EXECUTABLES]))

def objective(family,bank_digest):
    for x in (family,bank_digest):sha(x,"fixed decoder family and train bank")
    return dict(schema="hepta.copy-three-objective.v1",original_decoder_family=family,
        bank_canonical_digest=bank_digest,source_generation=source_identity(),
        storage_basis_generation=STORAGE_GENERATION,storage_v2_three_member_qualified=False,
        catalog_identity=catalog_identity(),profile_f64=list(PROFILE),
        control_candidates=list(POLICIES),horizon=8,setup_outer_layers=1,
        fixed_setup_ticks=FIXED_SETUP_TICKS,native_tick_price=1,maximum_native_calls=1,
        native_binary=BINARY_PIN,hard_limits=list(FULL_LIMITS),maximum_operations=32,
        maximum_retained_bytes=MAX_RETAINED,
        setup_flat_host_fee_ticks=1000000,owner_fee_per_operation_ticks=100000,
        host_price_semantics="declared-flat-not-measured-CPU",complete_host_cost_ticks=None,
        host_scope="hash/query/proof/bank/serialization measured; native W is a different counter",
        failure_continuation_value=None,true_conditional_model_error=None,
        optimal_stopping_claim=False,authority="DENY_ALL")

def resource_record(original_digest):
    sha(original_digest,"original producer resource identity")
    return dict(schema="hepta.copy-three-resource.v1",original_resource_digest=original_digest,
        source_generation=source_identity(),wire=WIRE,profile=CONTROL_PROFILE,
        members=list(MEMBERS),limits=list(FULL_LIMITS),maximum_operations=32,
        maximum_retained_bytes=MAX_RETAINED,prices=PRICE_SPEC)

def wrap_binding(binding):
    if type(binding) is not Binding:raise Unsupported("original nominal Binding")
    return replace(binding,resource_profile_digest=digest(resource_record(binding.resource_profile_digest)))

@dataclass(frozen=True)
class BindingScope:
    original:tuple
    def __post_init__(self):
        if (type(self.original) is not tuple or tuple(k for k,_ in self.original)!=MEMBERS
                or any(type(b) is not Binding for _,b in self.original)
                or len({b.objective_digest for _,b in self.original})!=1):
            raise Unsupported("exactly three fully bound members")
    def bound(self):return {k:wrap_binding(b) for k,b in self.original}
    def as_record(self):
        return dict(original={k:asdict(b) for k,b in self.original},
            bound={k:asdict(b) for k,b in self.bound().items()},
            source_generation=source_identity(),authority="DENY_ALL")
