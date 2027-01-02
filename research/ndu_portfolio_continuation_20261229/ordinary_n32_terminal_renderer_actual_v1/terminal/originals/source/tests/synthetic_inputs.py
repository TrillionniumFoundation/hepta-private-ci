"""Synthetic saved-word fixtures only; no model, native, owner or provider."""
from fractions import Fraction
from time import monotonic_ns
import json

from four_modal_joint_v1 import four_contract as old
from h36_p256_fixed_family_v1.inherited_work import Work, OptimizationDeadline
from h36_weight_terminal_v1.common import canonical, sha
from h36_weight_terminal_v1.contract import VERSION, PARENT_GENERATION
from h36_weight_terminal_v1.topology import fee_clock_record

D = sha(b"synthetic-arithmetic-ordinary-not-an-actual-record")


def work():
    return Work(100_000_000, monotonic_ns()+300_000_000_000)


class StopAfterReservation(Work):
    def __init__(self):
        super().__init__(100_000_000, monotonic_ns()+300_000_000_000)
        self.stop_kind = None
        self.armed = False

    def take(self, kind, units=1):
        super().take(kind, units)
        if kind == self.stop_kind:
            self.armed = True

    def check(self):
        if self.armed:
            self.expired = True
            raise OptimizationDeadline("ordinary: local return already exists")
        super().check()


def quality(member):
    scope = dict(purpose="OFFLINE_REPLAY_SUPERVISION_ONLY",
        source_run_id="synthetic-bank", registry_generation=D, source_objective=D,
        resource_digest=D, request_support_digest=D,
        parameter_digests={k: D for k in old.KINDS},
        native_identity=dict(binary_sha256=D, binary_bytes=1,
            source_freeze_sha256=D, qualification_sha256=D, native_seal_sha256=D),
        source_generation=D, basis_generation=D,
        target_visibility="ORIGINAL_OBSERVED_RECONSTRUCTION_INPUTS",
        historical_not_live_snapshot=True, upstream_cost_rebased=False)
    records = {}
    for kind, count, slot in (("image", 784, 4), ("speech", 4096, 2)):
        batch = "four-ndu-slot-"+str(slot).zfill(2)
        operation = batch+":"+kind
        target = "0000003f" if kind == "image" else "00000000"
        output = ("00000000" if kind == "image" else "000080bf") if member == 0 else "0000803f"
        records[kind] = dict(operation_id=operation, batch_id=batch,
            source_binding=dict(model_generation=D, objective_digest=D,
                legal_actions_digest=D, support_digest=D, resource_profile_digest=D),
            ticket=dict(frontier=dict(run_id="synthetic-bank", process_id=kind,
                epoch=0, revision=1, state_digest=D), operation_id=operation,
                action="readout", cost=dict(zip(old.AXES, old.NEXT_COST[kind+".readout"]))),
            state_digest=D, encoded_emission_digest=D, emission_tree_digest=D,
            target_tree_digest=D, target_f32_le=target*count,
            output_f32_le=output*count, valid_count=count,
            loss=dict(numerator=1, denominator=4))
    return canonical(dict(schema="hepta.h36-is-recorded-quality.v1",
                          scope=scope, records=records))


def binding(members, paid=(True, True), epsilon=Fraction(0)):
    first = json.loads(members[0])
    targets = [[kind, {k: first["records"][kind][k] for k in
                ("target_tree_digest", "target_f32_le", "valid_count")}]
               for kind in ("image", "speech")]
    value = dict(schema=VERSION, purpose="RECORDED_OUTPUT_ARITHMETIC_ONLY",
        evidence_kind="SYNTHETIC_ORDINARY", family_id="synthetic-family",
        parent_generation=PARENT_GENERATION, source_generation=D, task_digest=D,
        owner_snapshot_digest=D, execution_budget_digest=D, objective_version_digest=D,
        law_digest=D, fee_clock_digest=sha(canonical(fee_clock_record())),
        base_graph_digest=D, target_tuple_digest=sha(canonical(targets)),
        owner_run_id="synthetic-owner-declaration-only", owner_epoch=0, owner_revision=0,
        slot=35, progress=[0, 2, 2, 0], tail_mode=True,
        members=[dict(id="component-"+str(i), sha256=sha(raw))
                 for i, raw in enumerate(members)],
        paid=list(paid), epsilon=dict(numerator=epsilon.numerator,
                                     denominator=epsilon.denominator))
    return canonical(value)


def inputs():
    members = (quality(0), quality(1))
    return binding(members), members


def prepare(w):
    from h36_weight_terminal_v1 import prepare_recorded_family
    raw, members = inputs()
    trace = {}
    family = prepare_recorded_family(raw, members, expected_binding_sha256=sha(raw),
                                     work=w, trace=trace)
    return family, trace
