"""Reuse A's sealed original artifacts without restoring or rerunning its owner."""
from dataclasses import asdict
import hashlib
import io

import torch

from four_modal_joint_v1 import four_contract as contract
from four_modal_ndu_joint_v1 import portfolio
from four_modal_ndu_joint_v1.controller_state import audit_control, need
from four_modal_ndu_joint_v1.native import NativeIdentity
from four_modal_ndu_joint_v1.qualified_tail_codec import encode, decode
from four_modal_ndu_joint_v1.qualification_common import semantic_control
from four_modal_joint_v1.qualification_common import totals
from state_codec import clone_tree, tree_digest

from .inputs import MACRO_PIN
from .trajectory import document


def load_original(paths, identities, parsed, registry):
    report,normal = parsed["a_qualification"],parsed["a_normal"]
    pin = NativeIdentity(**MACRO_PIN)
    obj,graph,ids,binding,adapters = portfolio.build(registry,pin)
    need(report["model_generation"] == registry.generation and report["resource_digest"] == registry.resource_digest
         and contract.canonical(report["objective"]) == contract.canonical(obj),
         "actual A belongs to these exact frozen models, inputs and complete objective")
    raw_input,raw_output = paths["a_native_input"].read_bytes(),paths["a_native_output"].read_bytes()
    need(raw_input == encode(graph), "A original native graph bytes, not a reconstructed missing result")
    plan = decode(raw_output,graph,raw_input)
    need(plan["precision"] and plan["gap"] <= 1e-8, "A complete original policy enclosure")
    actual = clone_tree(torch.load(io.BytesIO(paths["a_states"].read_bytes()),weights_only=True,map_location="cpu"))
    need(type(actual) is dict and set(actual) == {"payloads","controller","emissions"}
         and set(actual["payloads"]) == set(contract.KINDS), "complete original private A evidence")
    state = actual["controller"]
    need(state["plan_tsv"].encode("ascii") == raw_output
         and state["input_digest"] == hashlib.sha256(raw_input).hexdigest()
         and state["plan_digest"] == hashlib.sha256(raw_output).hexdigest(), "A persisted original table and input")
    initial = {k:tree_digest(adapter.initial_payload()) for k,(adapter,_) in adapters.items()}
    slot,p,phase = audit_control(state,registry,pin,graph,ids,plan,initial)
    need((slot,phase) == (36,"TERMINAL") and semantic_control(state) == normal["controller"],
         "private A terminal controller matches its original public actual report")
    owner = normal["owner"]; members = {x["process_id"]:x for x in owner["processes"]}
    need(set(members) == {"controller",*contract.KINDS}
         and members["controller"]["binding"] == asdict(binding)
         and members["controller"]["state_digest"] == tree_digest(state), "original A controller binding and state")
    for kind,(adapter,member_binding) in adapters.items():
        adapter.validate(actual["payloads"][kind])
        digest = tree_digest(actual["payloads"][kind])
        need(members[kind]["binding"] == asdict(member_binding)
             and members[kind]["state_digest"] == digest == normal["model_state_digests"][kind]
             and adapter.physical_calls == 0, "original A model artifact identity without a new forward")
    physical = dict(zip(contract.AXES,contract.spent(p)))
    need(normal["physical_work"] == physical and normal["planning_work"] == plan["work"]
         and normal["generation_interval"] == plan["policy"] and normal["generation_gap"] == plan["gap"]
         and totals(normal["meter"]) == {k:physical[k] for k in contract.AXES[:3]},
         "A original physical hooks, native work and numeric interval")
    logical = sum(x["value"].numel()*x["value"].element_size() for x in actual["emissions"])
    need(logical == physical["output_bytes"] == normal["logical_output_bytes"],
         "A preserved actual emissions equal logical committed output cost")
    source_ids = {k:identities[k] for k in ("a_qualification","a_normal","a_states","a_native_input","a_native_output",
                                           "a_entry","a_source_freeze","a_dependency_inputs","a_environment")}
    trajectory = document("ndu",state,owner,physical,source_ids,10000000+plan["work"])
    metadata = dict(original_generation_interval=plan["policy"],original_generation_gap=plan["gap"],
        original_native_work=plan["work"],original_plan_sha256=state["plan_digest"],
        original_objective=obj,original_graph_bindings=graph["bindings"],
        original_tail_recovery_observed=report["tail_recovery_observed"],
        original_tail_recovery_coverage_missing=report["tail_recovery_coverage_missing"],
        original_coverage_complete=report["coverage_complete"],new_model_calls=0,new_native_calls=0,
        reuse_scope="original completed A only; no original owner mutation or retry")
    return pin,actual,trajectory,metadata
