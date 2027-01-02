"""Version the recorded-quality target; retain original services, quotes and solver."""
from dataclasses import asdict

from .quality_basis import source_generation, verify_basis
from .quality_contract import (PURPOSE, QualityEvidence, begin,
    failed, need, read_evidence, take, terminal_debit_ticks)

PROFILE = "hepta.h36-is-content-offline-replay.v1"


def build(registry, native_identity, quality, work, trace, adapter_history):
    begin(work, trace, (registry, native_identity, quality))
    try:
        from four_modal_joint_v1 import four_contract as old
        from four_modal_joint_v1.four_registry import FourRegistry, INPUT_DIGESTS
        from four_modal_ndu_joint_v1 import portfolio as old_portfolio
        from four_modal_ndu_joint_v1.native import NativeIdentity
        from durable_state_v1.budget_types import Binding, action_set_digest
        from joint_state_v1.joint_owner import CONTROL_ACTIONS
        from state_codec import tree_digest
        from .quality_adapter import RecordedOutputAdapter
        need(type(registry) is FourRegistry and type(native_identity) is NativeIdentity
             and type(quality) is QualityEvidence, "NOMINAL_REPLAY_INPUTS")
        need(type(adapter_history) is list and not adapter_history, "FRESH_ADAPTER_HISTORY")
        trace["quality_readback"] = {}
        checked = read_evidence(quality.raw, work=work, trace=trace["quality_readback"])
        need(checked.digest == quality.digest and all(checked.loss(k) == quality.loss(k)
             for k in ("image", "speech")), "QUALITY_IMMUTABLE")
        document, scope = checked.document(), checked.document()["scope"]
        generation, basis = source_generation(work, trace), verify_basis(work, trace)
        need(scope["purpose"] == PURPOSE and scope["source_generation"] == generation
             and scope["basis_generation"] == basis, "OFFLINE_SOURCE_SCOPE")
        take(work, trace, "original_graph_build")
        previous, graph, ids, _, historical_adapters = old_portfolio.build(registry, native_identity)
        trace["partial_graph"] = graph
        trace["completed_terminal_nodes"] = 0
        work.check()
        need(scope["registry_generation"] == registry.generation
             and scope["source_objective"] == old.digest(previous)
             and scope["resource_digest"] == registry.resource_digest
             and scope["request_support_digest"] == old.digest(registry.support())
             and scope["native_identity"] == asdict(native_identity), "SAME_FROZEN_TASK_INPUTS")
        take(work, trace, "current_parameters")
        need(registry.parameter_digests() == scope["parameter_digests"], "SAME_RECORDED_PARAMETERS")
        for kind in ("image", "speech"):
            need(document["records"][kind]["source_binding"] == asdict(historical_adapters[kind][1])
                 and document["records"][kind]["target_tree_digest"] == INPUT_DIGESTS[kind],
                 "SAME_RECONSTRUCTION_INPUT")
        objective = dict(previous, schema=PROFILE,
            purpose=PURPOSE, original_h36_objective=scope["source_objective"],
            quality_record_digest=checked.digest, replay_source_generation=generation,
            original_basis_generation=basis, content_quality_terms_present=True,
            no_output_quality_training=True, actual_training_updates=0,
            terminal_quality_definition=dict(
                image="completed original F32 output squared error / 784; otherwise 1",
                speech="completed valid-prefix original F32 squared error / (4*n); otherwise 1",
                text_video="original completion losses only",
                coefficients="original 0.6,0.3,0.4,0.5; original cleanup",
                arithmetic="exact F32 dyadics; floor utility to original integer ticks"),
            equivalence_scope="declared fixed recorded I/S output model; offline replay only",
            observed_source_cost_rebased=False, prepaid_online_supported=False,
            scoring_and_validation_host_work_is_free=False,
            extra_host_work_in_original_four_axis_tariff=False,
            full_online_net_value=None, true_natural_conditional_calibration=None,
            new_policy_dispatch_authority_from_numeric_result=False)
        original_bindings = list(graph["bindings"])
        for node in graph["nodes"]:
            take(work, trace, "terminal_node")
            node["terminal"] = -terminal_debit_ticks(node["progress"], checked)
            need(-18005000000 <= node["terminal"] <= 0, "TERMINAL_BOX")
            trace["completed_terminal_nodes"] += 1
        objective_digest = old.digest(objective)
        graph["name"] = "h36_is_content_offline_replay"
        context = dict(schema=PROFILE, original_graph_bindings=original_bindings,
            objective_digest=objective_digest, source_generation=generation,
            quality_record_digest=checked.digest, nodes=graph["nodes"],
            profile_words=old.profile_words(), action_order=old.KINDS+("wait",),
            continuation_scope="complete original progress/absorbing-WAIT policy family")
        graph["bindings"] = [registry.generation, original_bindings[1],
                             objective_digest, old.digest(context)]
        binding = Binding(registry.generation, objective_digest,
            action_set_digest(CONTROL_ACTIONS),
            old.digest(dict(requests=registry.support(), graph_bindings=graph["bindings"],
                            quality_record_digest=checked.digest, source_generation=generation)),
            registry.resource_digest)
        adapters = registry.adapters(objective_digest)
        for kind in ("image", "speech"):
            adapter, member_binding = adapters[kind]
            adapters[kind] = (RecordedOutputAdapter(adapter, checked, work, adapter_history), member_binding)
        initial = {kind:tree_digest(adapter.initial_payload()) for kind, (adapter, _) in adapters.items()}
        result = dict(objective=objective, graph=graph, ids=ids, binding=binding,
            adapters=adapters, quality=checked, generation=generation, initial_digests=initial)
        trace["provisional"] = dict(objective_digest=objective_digest,
            quality_record_digest=checked.digest, graph_bindings=graph["bindings"],
            native_calls=0, model_calls=0)
        take(work, trace, "graph_return")
        trace["returned"] = True
        return result
    except BaseException as error:
        failed(trace, error)
        raise
