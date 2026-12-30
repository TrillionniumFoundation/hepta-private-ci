"""Explicit common finite problem and a checked identity correspondence."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
from pathlib import Path

from durable_state_v1.budget_types import Binding, action_set_digest
from joint_state_v1.joint_owner import CONTROL_ACTIONS
from four_modal_joint_v1 import four_contract as contract
from four_modal_ndu_joint_v1 import portfolio
from four_modal_ndu_joint_v1.controller_state import need

PROFILE = "hepta.four-modal-fixed-baseline.v1"
SOURCE_FILES = ("__init__.py", "problem_contract.py", "baseline_policy.py",
                "baseline_state.py", "baseline_controller.py")
KINDS = ("text", "image", "speech", "video")
MAXIMUM = (32, 2, 2, 8)
LIMITS = (4726272, 28, 619, 68688)
PRICES = (100, 1000000, 100000, 100)
LOSSES = (6000000000, 3000000000, 4000000000, 5000000000)
WORDS = ("3ff0000000000000", "3f947ae147ae147b", "3f747ae147ae147b",
         "3fb999999999999a", "4010000000000000", "3f947ae147ae147b")
COSTS = {
    "text.initialize": (1048576, 1, 64, 0), "text.advance": (16384, 1, 1, 0),
    "text.readout": (0, 0, 0, 1), "image.initialize": (254464, 1, 28, 0),
    "image.readout": (58368, 1, 0, 3136), "speech.initialize": (655360, 1, 64, 0),
    "speech.readout": (270336, 1, 0, 16384), "video.initialize": (729088, 1, 256, 0),
    "video.advance": (182272, 1, 64, 0), "video.readout": (229376, 1, 0, 12288),
    "wait": (0, 0, 0, 0)}


def sources():
    return {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in SOURCE_FILES}


def local_action(kind, progress):
    if progress == MAXIMUM[KINDS.index(kind)]:
        return None
    return kind+"."+("initialize" if progress == 0 else
        "advance" if kind in ("text", "video") and progress % 2 == 0 else "readout")


def price(label):
    return sum(a*b for a,b in zip(COSTS[label], PRICES))


def formula_tables():
    rho = Fraction.from_float(0.02)
    result = {}
    for kind,maximum in zip(KINDS,MAXIMUM):
        running, drops = [(0,0,0,0)], []
        for j in range(maximum):
            label = local_action(kind,j)
            running.append(tuple(a+b for a,b in zip(running[-1],COSTS[label])))
            value = rho*price(label)
            drops.append(-(-value.numerator//value.denominator)+256)
        result[kind] = dict(cumulative=running, holding=[sum(drops[j:]) for j in range(maximum+1)])
    return result


def explicit_node(p, slot, tail, tables):
    spent = tuple(sum(tables[k]["cumulative"][x][a] for k,x in zip(KINDS,p)) for a in range(4))
    holding = sum(tables[k]["holding"][x] for k,x in zip(KINDS,p))
    remaining = tuple(a-b for a,b in zip(LIMITS,spent))
    unfinished = sum(x < m for x,m in zip(p,MAXIMUM))
    terminal = sum(loss for x,m,loss in zip(p,MAXIMUM,LOSSES) if x < m)+1000000*(unfinished+1)
    quota = 80-1-slot-sum(p)
    need(min(remaining) >= 0 and quota >= 36-slot+(unfinished+2 if unfinished else 1),
         "explicit physical and final-operation feasibility")
    legal = []
    if slot < 36 and not tail:
        for i,kind in enumerate(KINDS):
            label = local_action(kind,p[i])
            if label is None or any(a>b for a,b in zip(COSTS[label],remaining)):
                continue
            after = list(p); after[i] += 1
            left = sum(x<m for x,m in zip(after,MAXIMUM))
            if quota-2 >= 35-slot+(left+2 if left else 1):
                legal.append((label,tuple(after)))
    if slot < 36:
        legal.append(("wait",tuple(p)))
    return dict(spent=spent, remaining=remaining, holding=holding, terminal=terminal, legal=tuple(legal))


def verify_common(registry, original, graph, ids):
    need(contract.KINDS == KINDS and contract.MAX_PROGRESS == MAXIMUM
         and contract.FULL_PHYSICAL_COST == LIMITS and contract.NDU_HORIZON == 36
         and contract.SCALE == 10000000000 and contract.RESOURCE_PRICE_TICKS == PRICES
         and contract.COMPLETION_LOSS_TICKS == LOSSES and contract.NEXT_COST == COSTS
         and contract.MAXIMUM_OWNER_OPERATIONS == 80 and contract.MAXIMUM_RETAINED_BYTES == 67108864
         and contract.DISPATCH_TICKS == contract.CLEANUP_TICKS == 1000000
         and contract.SETUP_TICKS == 10000000 and contract.NATIVE_WORK_PRICE_TICKS == 1
         and contract.HOLDING_MARGIN_TICKS == 256 and tuple(contract.profile_words()) == WORDS,
         "explicit common declarations differ from frozen shared functions")
    fields = dict(horizon=36, hard_limits=dict(zip(contract.AXES,LIMITS)),
        resource_manifest=contract.resource_manifest(), ticks_per_cu=10000000000,
        resource_price_ticks=list(PRICES), completion_loss_ticks=list(LOSSES),
        dispatch_ticks=1000000, cleanup_ticks=1000000, setup_base_ticks=10000000,
        native_work_price_ticks=1, holding_margin_ticks=256,
        holding_rule="sum over remaining stages of ceil(exact binary64 rho * stage resource ticks) + 256",
        profile_f64_words=list(WORDS), legal_action_order=[*KINDS,"wait"],
        required_capabilities=list(KINDS), required_completions=[], allow_incomplete=True,
        one_model_action_per_slot=True, macro_is_search_only=True, physical_waits_are_still_admitted=True,
        restore_reuses_plan_and_tail_mode=True, full_setup_optimality_claim=False,
        same_context_multimodal=False, semantic_quality_preference_measured=False,
        conditional_on_successful_execution=True, deterministic_quotient_variance=0,
        registry_generation=registry.generation, input_support=registry.support(),
        actual_resource_digest=registry.resource_digest, actual_resources=registry.resources)
    for key,value in fields.items():
        need(key in original and contract.canonical(original[key]) == contract.canonical(value),
             "explicit shared objective field differs: "+key)
    checks, tables = 0, formula_tables()
    for node in graph["nodes"]:
        p,slot = tuple(node["progress"]), node["layer"]
        need(slot == sum(p) and ids[p] == node["id"], "exact service-prefix quotient")
        row = explicit_node(p,slot,False,tables)
        need(contract.spent(p) == row["spent"] and contract.remaining(p,LIMITS) == row["remaining"]
             and contract.holding(p) == row["holding"] and contract.terminal_loss(p) == row["terminal"]
             and contract.ndu_legal_actions(slot,p,LIMITS) == row["legal"]
             and node["terminal"] == -row["terminal"] and node["wait_fee"] == 1000000+row["holding"],
             "shared transitions, costs, quota or terminal rule differs from explicit formulas")
        services = [(label,after) for label,after in row["legal"] if label != "wait"]
        need(node["actions"] == [dict(label=label, fee=1000000+row["holding"]+price(label), next=ids[after])
                                  for label,after in services], "full graph service correspondence")
        for late_slot in range(slot,37):
            tail = explicit_node(p,late_slot,True,tables)
            need(contract.ndu_legal_actions(late_slot,p,LIMITS,True) == tail["legal"],
                 "actual WAIT-tail quota differs")
        checks += 1
    need(checks == 2478, "complete graph common-problem coverage")
    return dict(schema="hepta.four-modal-common-payoff-feasibility.v1", explicit_fields=fields,
        phase_rule="initialize, then frozen advance/readout order, terminal at maximum progress",
        maximum_progress=list(MAXIMUM), stop_resource_cost=[0,0,0,0],
        cleanup_rule="all unfinished real stops after slot36, then close; terminal fee includes each once",
        identity_scope="separate fresh consistently bound runs; no cross-run restore",
        identity_match_remains_required=True, original_objective=original,
        original_objective_digest=contract.digest(original), original_graph_bindings=graph["bindings"],
        model_parameters=registry.parameter_digests(), checked_graph_states=checks)


def build(registry, pin, original_objective, policy):
    original, graph, ids, original_binding, original_adapters = portfolio.build(registry,pin)
    need(contract.canonical(original) == contract.canonical(original_objective),
         "complete original A objective must be preserved and exactly match frozen sources")
    common = verify_common(registry,original_objective,graph,ids)
    common_digest = contract.digest(common)
    objective = dict(schema=PROFILE, common_problem=common, controller_sources=sources(), policy=policy,
        setup_selector="one admitted complete fixed table", native_deployment_calls=0,
        baseline_native_work=0, host_cost_is_measured_separately=True,
        native_optimal_table_claim=False, original_ndu_objective_digest=contract.digest(original),
        source_identity_is_enforced_by_owner=True)
    digest = contract.digest(objective)
    support = contract.digest(dict(requests=registry.support(), common_problem_digest=common_digest,
                                   controller_sources=sources(), fixed_policy=policy))
    binding = Binding(registry.generation,digest,action_set_digest(CONTROL_ACTIONS),support,registry.resource_digest)
    adapters = registry.adapters(digest)
    for kind in KINDS:
        old,new = asdict(original_adapters[kind][1]), asdict(adapters[kind][1])
        need(all(old[key] == new[key] for key in ("model_generation","legal_actions_digest","support_digest","resource_profile_digest"))
             and old["objective_digest"] == graph["bindings"][2] and new["objective_digest"] == digest
             and original_adapters[kind][0].model is adapters[kind][0].model,
             "separately bound model member changed shared model or structural admission")
    bound_graph = dict(graph, bindings=[graph["bindings"][0],graph["bindings"][1],digest,
        contract.digest(dict(common_problem_digest=common_digest,baseline_objective=digest))])
    correspondence = dict(original_controller_binding=asdict(original_binding),
        baseline_controller_binding=asdict(binding), original_member_bindings={k:asdict(b) for k,(_,b) in original_adapters.items()},
        baseline_member_bindings={k:asdict(b) for k,(_,b) in adapters.items()},
        unchanged_structural_control_actions=CONTROL_ACTIONS, no_ignored_identity_guard=True)
    return objective,bound_graph,ids,binding,adapters,common_digest,correspondence
