"""Refusals against saved production values; no fake owner authority or native execution."""
from dataclasses import replace
from pathlib import Path
from shared_capture_three_setup_compute_v1.three_contract import canonical,Unsupported
from shared_capture_three_setup_compute_v1.value_state import read_value,validate_control,query_from_mapping
from shared_capture_three_setup_compute_v1.execution_guard import check_anchor
from shared_capture_three_setup_compute_v1 import controller_dispatch
from .tq_evidence import Evidence
from .tq_io import deep,write

def run_values(session,meter,directory,deadline):
    evidence=Evidence(Path(directory)/"value_checks",deadline)
    value=session.value();text=session.joint.control["value_json"]
    def observe():return session.pure_observation(meter)
    def changed(**fields):return canonical(dict(deep(value),**fields)).decode()
    cases=[
        ("authority",lambda:read_value(changed(authority="ALLOW"))),
        ("old-schema",lambda:read_value(changed(schema="hepta.old-value.v1"))),
        ("source",lambda:read_value(changed(source_generation="f"*64))),
        ("catalog",lambda:read_value(changed(catalog_identity="f"*64))),
        ("plan-body",lambda:read_value(changed(selected_plan=dict(value["selected_plan"],key="other")))),
        ("setup-price",lambda:read_value(changed(setup_fee_ticks=value["setup_fee_ticks"]+1))),
        ("unknown-cost-zero",lambda:read_value(changed(complete_host_cost_ticks=0))),
        ("unknown-net-zero",lambda:read_value(changed(net_value_in_measured_cost_units=0))),
        ("unknown-model-error-zero",lambda:read_value(changed(true_conditional_model_error_bound=0))),
        ("false-optimal-stopping",lambda:read_value(changed(optimal_stopping_claim=True))),
        ("free-host-price",lambda:read_value(changed(host_price_semantics="free"))),
        ("extra-value-field",lambda:read_value(changed(extra=True))),
        ("missing-value-field",lambda:read_value(canonical({k:v for k,v in value.items() if k!="route"}).decode())),
        ("overlong-value",lambda:read_value(" "*65537)),
        ("missing-proof",lambda:validate_control(dict(deep(session.joint.control),storage_proof_json=None))),
        ("wrong-proof-digest",lambda:validate_control(dict(deep(session.joint.control),storage_proof_digest="f"*64))),
        ("extra-control",lambda:validate_control(dict(deep(session.joint.control),extra=None))),
        ("repeat-paid-setup",lambda:controller_dispatch.setup(session.joint,"never-admitted-repeat")),
    ]
    q=deep(value["query"])
    cases += [
        ("old-used-three",lambda:query_from_mapping(dict(q,used_operations_post_admit=3))),
        ("budget-reduced",lambda:query_from_mapping(dict(q,remaining=[q["remaining"][0]-1,*q["remaining"][1:]]))),
        ("owner-quota",lambda:query_from_mapping(dict(q,maximum_operations=31))),
        ("future-visible",lambda:query_from_mapping(dict(q,future_targets_exposed=True))),
        ("invalid-owner-digest",lambda:query_from_mapping(dict(q,owner_anchor_digest="not-a-digest"))),
    ]
    def stale_epoch():
        original=session.joint.frontier
        try:
            session.joint.frontier=replace(original,epoch=original.epoch+1)
            check_anchor(session.joint,value)
        finally:session.joint.frontier=original
    cases.append(("stale-epoch-same-revision",stale_epoch))
    cases.append(("raw-free-restore-before-initializers",lambda:session._pre_restore(
        session.binding_scope.bound(),{k:(m.adapter,m.binding) for k,m in session.joint.members.items()},
        session.joint.control["planner_identity"])))
    if len(cases)!=25:raise AssertionError("fixed twenty-five value/query/real-anchor refusals")
    for name,action in cases:evidence.reject("value-reject:"+name,action,(ValueError,),observe)
    result=evidence.summary();write(Path(directory)/"VALUE_REJECTIONS.json",result);return result
