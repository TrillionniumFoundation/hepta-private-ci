"""Additive SOURCE_ONLY controls for the unchanged two-modality live process.

No tensor, model, risk, H, RNG, checkpoint loading or filesystem operation occurs
in this module. A frozen lookup is not a newly trained neural selector.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

NONFORCED_STATES = (
    (0, 0, 2, 2), (0, 0, 2, 1), (1, 0, 1, 1), (0, 1, 1, 1),
)
SEMANTICS = ("STOP", "FIXED_MASK", "SHARED_GATE_MASK_LAW")
ORIGINS = ("DECLARED_TARGET_FREE_POLICY", "RETROSPECTIVE_TARGET_ORACLE")
MAX_CONTROLS = 64


class ControlRefusal(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise ControlRefusal(message)


def label(value):
    need(type(value) is str and 1 <= len(value) <= 128
         and value.isascii()
         and all(c.isalnum() or c in "_.:-/" for c in value),
         "bounded explicit ASCII identifier")
    return value


def rational(value, nonnegative=True):
    need(type(value) is Fraction and value.numerator.bit_length() <= 2048
         and value.denominator.bit_length() <= 2048,
         "bounded exact rational")
    need(not nonnegative or value >= 0, "nonnegative declared amount")
    return value


def wire(value):
    if type(value) is Fraction:
        return str(value.numerator) + "/" + str(value.denominator)
    if type(value) in (tuple, list):
        return [wire(item) for item in value]
    if type(value) is dict:
        need(all(type(key) is str for key in value), "string-keyed identity")
        return {key: wire(item) for key, item in value.items()}
    need(value is None or type(value) in (str, int, bool), "exact identity field")
    return value


def canonical(value):
    data = json.dumps(wire(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()
    need(len(data) <= 262144, "bounded complete identity")
    return data


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def state_key(value):
    need(type(value) is tuple and len(value) == 4
         and all(type(v) is int and 0 <= v <= 2 for v in value),
         "original four-integer physical state")
    i, s, budget, ticks = value
    need(i + s + budget == 2 and max(i, s) <= 2 - ticks,
         "original prefix/budget/clock invariant")
    return value


@dataclass(frozen=True)
class ExecutableControl:
    control_id: str
    semantics: str
    payload: object

    def __post_init__(self):
        label(self.control_id)
        if self.semantics == "PHYSICAL_CONTROL":
            raise ControlRefusal(
                "PHYSICAL_CONTROL has no qualified plant port; u is not a score or allocation")
        need(self.semantics in SEMANTICS, "explicit implemented control semantics")
        if self.semantics == "STOP":
            need(self.payload is None, "STOP has no continuation payload")
        elif self.semantics == "FIXED_MASK":
            need(type(self.payload) is tuple and len(self.payload) == 2
                 and all(type(v) is int and v in (0, 1) for v in self.payload),
                 "exact two-bit execution mask")
        else:
            need(type(self.payload) is tuple and len(self.payload) == 2,
                 "two exact allocation coordinates")
            for value in self.payload:
                rational(value)
            need(sum(self.payload) == 1, "allocation simplex")
            # The unchanged live/kernel guards still decide machine admissibility.

    def manifest(self):
        return {"control_id": self.control_id, "semantics": self.semantics,
                "payload": self.payload}

    def at_state(self, state):
        i, s, budget, ticks = state_key(state)
        need(budget > 0 and ticks > 0, "selector is not called at forced STOP")
        if self.semantics == "FIXED_MASK":
            a, b = self.payload
            need(a + b <= budget and i + a <= 2 and s + b <= 2,
                 "registered fixed mask is feasible at this physical state")
        return self


@dataclass(frozen=True)
class ControlRegistry:
    controls: tuple

    def __post_init__(self):
        need(type(self.controls) is tuple and 1 <= len(self.controls) <= MAX_CONTROLS
             and all(type(c) is ExecutableControl for c in self.controls),
             "bounded immutable executable-control registry")
        ids = tuple(c.control_id for c in self.controls)
        need(ids == tuple(sorted(set(ids))), "unique canonically ordered control IDs")

    def resolve(self, control_id):
        label(control_id)
        for control in self.controls:
            if control.control_id == control_id:
                return control
        raise ControlRefusal("control ID has no actual executable registration")

    def manifest(self):
        return tuple(c.manifest() for c in self.controls)

    @property
    def identity(self):
        return digest(self.manifest())


@dataclass(frozen=True)
class FrozenStateActor:
    registry: ControlRegistry
    rows: tuple
    origin: str
    policy_source_id: str

    def __post_init__(self):
        need(type(self.registry) is ControlRegistry, "exact registry type")
        label(self.policy_source_id)
        need(self.origin in ORIGINS, "target-use provenance is explicit")
        need(type(self.rows) is tuple and len(self.rows) == len(NONFORCED_STATES),
             "all four nonforced states are declared before valuation")
        need(all(type(row) is tuple and len(row) == 2 for row in self.rows),
             "state/control-ID row")
        need(tuple(row[0] for row in self.rows) == NONFORCED_STATES,
             "original complete nonforced-state order")
        for state, control_id in self.rows:
            self.registry.resolve(control_id).at_state(state)
        # Forced states use direct STOP; no lookup or gate is executed there.

    def manifest(self):
        return {"schema": "hepta.frozen-state-control-actor.v1",
                "registry_id": self.registry.identity, "rows": self.rows,
                "origin": self.origin, "policy_source_id": self.policy_source_id,
                "neural_selector_trained": False,
                "continuous_physical_control_implemented": False}

    @property
    def identity(self):
        return digest(self.manifest())

    def select(self, state, journal):
        need(type(journal) is dict and not journal, "fresh retained selection attempt")
        journal.update(status="STARTED", state=state, control_id=None,
                       selector_kind="FROZEN_STATE_LOOKUP", model_calls=0,
                       selector_dense_macs=0, host_work_is_not_free=True)
        try:
            state = state_key(state)
            for key, control_id in self.rows:
                if key == state:
                    control = self.registry.resolve(control_id).at_state(state)
                    journal.update(status="COMPLETE", control_id=control_id,
                                   control=control.manifest(), actor_id=self.identity)
                    return control
            raise ControlRefusal("no actor call at forced or undeclared state")
        except BaseException as error:
            journal.update(status="FAILED_OR_REFUSED", first_error={
                "type": type(error).__name__, "message": str(error)[:2048]})
            raise


@dataclass(frozen=True)
class PrepaidSelectionInvoice:
    invoice_id: str
    selector_setup_fee: Fraction
    replanning_setup_fee: Fraction
    provenance_id: str

    def __post_init__(self):
        label(self.invoice_id)
        label(self.provenance_id)
        rational(self.selector_setup_fee)
        rational(self.replanning_setup_fee)
        rational(self.total)
        # Both fees are fixed tariffs for one initial episode, never event samples.

    @property
    def total(self):
        return self.selector_setup_fee + self.replanning_setup_fee

    def manifest(self):
        return {"schema": "hepta.prepaid-control-selection-invoice.v1",
                "invoice_id": self.invoice_id,
                "selector_setup_fee": self.selector_setup_fee,
                "replanning_setup_fee": self.replanning_setup_fee,
                "total": self.total, "provenance_id": self.provenance_id,
                "placement": "ONE_MANDATORY_INITIAL_SETUP_BACKUP",
                "max_live_lookup_calls": 2, "live_replanning_supported": False,
                "unused_reserve_refunded": False,
                "physical_cost_measurement_established": False}
