"""Bind a finite registered policy to the unchanged recursive joint objective.

Calling evaluation executes the original scalar/model path; this file itself is
SOURCE_ONLY. It creates no model, checkpoint, random state or optimizer.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import torch
from composite_costs import CostContract
from composite_refinement import CompositePrefixTable, FixedMask
from composite_training import JointGate, PROFILE, TICK_RATE
from composite_training import fixed_policy_value, differentiate_context
from training_models import tensor_identity
from control_event_join import capture_prefix_identities
from frozen_actor_controls import (
    ControlRefusal, FrozenStateActor, PrepaidSelectionInvoice,
    canonical, digest, label, need, wire,
)

ORIGINAL_PUBLIC_BLOB = "4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd"
ORIGINAL_PUBLIC_SHA256 = "b8101c170e251e834e8107ca787a178bda88776df7f7c67728e97d84a9d5de22"


def error_record(error):
    return {"type": type(error).__name__, "message": str(error)[:2048]}


def metadata_bytes(metadata):
    raw = json.dumps(metadata, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode()
    need(len(raw) <= 262144, "bounded complete original context identity")
    return raw


def gate_bytes(gate):
    need(type(gate) is JointGate, "the original shared 324-to-6 actor type")
    need(all(not module.training for module in gate.modules()), "frozen eval gate")
    parameters = dict(gate.named_parameters())
    need(set(parameters) == {"linear.weight", "linear.bias"}, "complete original gate")
    need(not dict(gate.named_buffers()), "no undeclared gate state")
    for value in parameters.values():
        need(value.dtype == torch.float64 and value.device.type == "cpu"
             and bool(torch.isfinite(value).all()) and value.grad is None,
             "unchanged finite CPU-f64 gate with no gradient buffers")
    return canonical({
        name: {"tensor": tensor_identity(value), "requires_grad": value.requires_grad}
        for name, value in parameters.items()
    })


def cost_manifest(costs):
    need(type(costs) is CostContract, "the original complete cost contract")
    return asdict(costs)


def charged_costs(base_costs, invoice):
    need(type(invoice) is PrepaidSelectionInvoice, "one frozen setup invoice")
    need(type(base_costs) is CostContract, "the original complete cost contract")
    return CostContract(
        base_costs.include_planner_charge, base_costs.dense_mac_price,
        base_costs.scalar_iteration_price,
        base_costs.extra_setup_fee + invoice.total,
        base_costs.extra_mask_fees, base_costs.external_cost_scope,
    )


def old_policy(actor):
    need(type(actor) is FrozenStateActor, "one exact frozen state actor")
    result = {}
    for state, control_id in actor.rows:
        control = actor.registry.resolve(control_id).at_state(state)
        if control.semantics == "STOP":
            result[state] = "STOP"
        elif control.semantics == "FIXED_MASK":
            result[state] = FixedMask(*control.payload)
        else:
            result[state] = control.payload
    return result


@dataclass(frozen=True)
class BoundControlTarget:
    episode_id: str
    actor: FrozenStateActor
    invoice: PrepaidSelectionInvoice
    base_costs: CostContract
    costs: CostContract
    context: bytes
    gate: bytes

    def manifest(self):
        return {
            "schema": "hepta.bound-joint-control-target.v1",
            "episode_id": self.episode_id,
            "actor_id": self.actor.identity,
            "registry_id": self.actor.registry.identity,
            "context_sha256": hashlib.sha256(self.context).hexdigest(),
            "gate_sha256": hashlib.sha256(self.gate).hexdigest(),
            "original_public_blob": ORIGINAL_PUBLIC_BLOB,
            "original_public_sha256": ORIGINAL_PUBLIC_SHA256,
            "profile_binary64_words": {k: v.hex() for k, v in asdict(PROFILE).items()},
            "tick_rate_binary64": TICK_RATE.hex(),
            "base_costs": cost_manifest(self.base_costs),
            "charged_costs": cost_manifest(self.costs),
            "selection_invoice": self.invoice.manifest(),
            "conditional_target": "ORIGINAL_FIXED_POLICY_RECURSIVE_NDU",
            "selector_derivative_or_shared_NN_fit_established": False,
            "physical_u_implemented": False,
            "machine_numeric_or_strict_band_bridge_established": False,
        }

    @property
    def identity(self):
        return digest(self.manifest())

    def check(self, table_or_admission, gate):
        table_or_admission.fence.check(content=True)
        need(metadata_bytes(table_or_admission.metadata) == self.context,
             "same context, full body/head generation, inputs and checkpoint")
        need(gate_bytes(gate) == self.gate, "same complete shared-actor tensor point")
        need(cost_manifest(self.costs) ==
             cost_manifest(charged_costs(self.base_costs, self.invoice)),
             "selector invoice remains in the original setup consumer")
        old_policy(self.actor)


    def __post_init__(self):
        label(self.episode_id)
        need(type(self.actor) is FrozenStateActor
             and type(self.invoice) is PrepaidSelectionInvoice,
             "exact frozen actor and prepaid invoice")
        need(type(self.context) is bytes and 0 < len(self.context) <= 262144
             and type(self.gate) is bytes and 0 < len(self.gate) <= 16384,
             "complete bounded context/gate snapshots")
        need(cost_manifest(self.costs) ==
             cost_manifest(charged_costs(self.base_costs, self.invoice)),
             "same original costs plus explicit once-per-episode reserve")


def bind_control_target(table, gate, actor, base_costs, invoice, episode_id, journal):
    need(type(journal) is dict and not journal, "fresh binding journal")
    journal.update(status="STARTED", first_error=None, model_calls=0,
                   H_calls=0, parameter_updates=0)
    try:
        need(type(table) is CompositePrefixTable
             and table.journal["status"] == "COMPLETE",
             "the complete original attached prefix table")
        need(type(actor) is FrozenStateActor, "no implicit selector construction")
        table.fence.check(content=True)
        point = BoundControlTarget(
            episode_id, actor, invoice, base_costs, charged_costs(base_costs, invoice),
            metadata_bytes(table.metadata), gate_bytes(gate),
        )
        point.check(table, gate)
        journal.update(status="COMPLETE", binding=wire(point.manifest()),
                       binding_id=point.identity, actor=wire(actor.manifest()),
                       registry=wire(actor.registry.manifest()),
                       old_bands_inherited=False, physical_u_implemented=False)
        return point
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED", first_error=error_record(error))
        raise


def evaluate_bound_policy(point, table, gate, trace, backward, journal):
    """One old-policy evaluation, optionally its original complete fixed-policy VJP.

    A different registered decision map is a different policy. The lookup/argmax
    that selected the map is not differentiated by this function.
    """
    need(type(journal) is dict and not journal, "fresh evaluation journal")
    journal.update(status="STARTED", first_error=None, integrity_errors=[],
                   original_call_entered=False, original_call_returned=False,
                   graph=None, gradient_identities=None, value=None,
                   full_per_context_gradient_retained=False,
                   selection_invoice_consumed_in_setup=False,
                   parameter_updates=0, selector_training_performed=False,
                   H_inverse_interval_proof=False)
    primary = None
    returned = None
    admitted = False
    try:
        need(type(point) is BoundControlTarget and type(backward) is bool,
             "bound target and explicit original-backward choice")
        need(type(table) is CompositePrefixTable
             and table.journal["status"] == "COMPLETE",
             "baselines/oracle must finish before this table is consumed")
        from training_implicit_ndu import Trace
        need(type(trace) is Trace and not trace.records,
             "fresh original scalar trace for this policy")
        point.check(table, gate)
        admitted = True
        journal["prefix_identities"] = capture_prefix_identities(table)
        journal.update(binding_id=point.identity, trace=trace.records,
                       actor_id=point.actor.identity,
                       objective_setup_invoice=wire(point.invoice.manifest()))
        policy = old_policy(point.actor)
        journal["original_call_entered"] = True
        if backward:
            value, gradients, graph = differentiate_context(
                table, gate, policy, trace, point.costs)
        else:
            with torch.no_grad():
                value, graph = fixed_policy_value(
                    table, gate, policy, trace, point.costs)
            gradients = None
        journal.update(original_call_returned=True, value=value, graph=graph)
        if gradients is not None:
            journal["gradient_identities"] = {}
            for name, gradient in gradients.items():
                journal["gradient_identities"][name] = tensor_identity(gradient)
        ledger = graph["cost_ledger"]
        expected_setup, expected_ledger = point.costs.setup_cost(
            ledger["table_model_macs_completed"], ledger["planning_gate_calls"],
            ledger["declared_backup_calls"])
        need(expected_setup == graph["setup_cost"] and ledger == expected_ledger,
             "original backup consumed the complete new setup contract")
        need(expected_setup >= point.costs.extra_setup_fee,
             "full selector/replanning reserve is present even for STOP")
        point.check(table, gate)
        journal.update(
            selection_invoice_consumed_in_setup=True,
            original_setup_cost=expected_setup,
            original_cost_ledger=ledger,
            fixed_mask_waives_only_original_gate=True,
            strict_value_band_established=False,
            normalized_word_law_machine_risk_equivalence_established=False,
        )
        returned = (value, gradients, graph)
    except BaseException as error:
        primary = error
        journal["first_error"] = error_record(error)
    finally:
        if admitted:
            try:
                point.check(table, gate)
            except BaseException as error:
                journal["integrity_errors"].append(error_record(error))
        journal["unknown_partial_original_work"] = (
            journal["original_call_entered"] and not journal["original_call_returned"])
    if primary is not None or journal["integrity_errors"]:
        journal["status"] = "FAILED_OR_REFUSED"
        if primary is not None:
            raise primary
        raise ControlRefusal("final body/gate/context identity check failed")
    journal["status"] = "COMPLETE"
    journal["full_gradient_returned_for_owner_aggregation"] = backward
    return returned
