"""SOURCE_ONLY: explicit tariffs and complete same-event cost placement.

The model-MAC tariff is a declared objective, not a measurement of total hardware
expense. Missing energy/host/backward costs stay explicit; zero extra fee is not
evidence that the physical work is free. No work is executed here.
"""
from dataclasses import dataclass
from fractions import Fraction
from composite_refinement import MACS

GATE_DENSE_MACS = 324 * 6
SCALAR_ITERATIONS_PER_BACKUP = 80
MASKS = ((0, 0), (1, 0), (0, 1), (1, 1))


def _nonnegative_fraction(value):
    if type(value) is not Fraction or value < 0:
        raise ValueError("an explicitly frozen nonnegative rational fee")
    return value


@dataclass(frozen=True)
class CostContract:
    include_planner_charge: bool
    dense_mac_price: Fraction
    scalar_iteration_price: Fraction
    extra_setup_fee: Fraction
    extra_mask_fees: tuple
    external_cost_scope: str

    def __post_init__(self):
        if type(self.include_planner_charge) is not bool:
            raise ValueError("separate deployment and planning-inclusive targets")
        for value in (self.dense_mac_price, self.scalar_iteration_price,
                      self.extra_setup_fee):
            _nonnegative_fraction(value)
        if type(self.extra_mask_fees) is not tuple or len(self.extra_mask_fees) != 4:
            raise ValueError("one explicit fee for each joint execution mask")
        for value in self.extra_mask_fees:
            _nonnegative_fraction(value)
        if self.external_cost_scope not in (
                "MODEL_MAC_PROXY_UNPRICED_WORK_REMAINS",
                "EXTERNAL_FIXED_INVOICE_NOT_VALIDATED_BY_THIS_MODULE"):
            raise ValueError("never infer complete physical cost from a tariff")

    @classmethod
    def declared_mac_proxy(cls, include_planner_charge=True):
        return cls(
            include_planner_charge, Fraction(1, 1 << 22), Fraction(0),
            Fraction(0), (Fraction(0),) * 4,
            "MODEL_MAC_PROXY_UNPRICED_WORK_REMAINS",
        )

    def mask_cost(self, mask, gate_evaluated=True):
        if type(gate_evaluated) is not bool:
            raise ValueError("explicit actual gate-call mode")
        if type(mask) is not tuple or mask not in MASKS:
            raise ValueError("one complete two-modality joint event")
        model_macs = sum(
            flag * (MACS[kind]["advance"] + MACS[kind]["decode"])
            for flag, kind in zip(mask, ("image", "speech"))
        )
        # A live continue tick evaluates one six-logit gate, even for mask 00.
        return ((model_macs + int(gate_evaluated) * GATE_DENSE_MACS) * self.dense_mac_price
                + self.extra_mask_fees[MASKS.index(mask)])

    def setup_cost(self, table_model_macs, planning_gate_calls, backup_calls):
        if any(type(v) is not int or v < 0 for v in
               (table_model_macs, planning_gate_calls, backup_calls)):
            raise ValueError("retained completed work counts")
        fresh_live_encode = sum(MACS[k]["encode"] for k in ("image", "speech"))
        charged_planning_macs = (
            table_model_macs + GATE_DENSE_MACS * planning_gate_calls
            if self.include_planner_charge else 0
        )
        charged_scalar_iterations = (
            SCALAR_ITERATIONS_PER_BACKUP * backup_calls
            if self.include_planner_charge else 0
        )
        amount = ((fresh_live_encode + charged_planning_macs) * self.dense_mac_price
                  + charged_scalar_iterations * self.scalar_iteration_price
                  + self.extra_setup_fee)
        return amount, {
            "fresh_live_encode_macs": fresh_live_encode,
            "table_model_macs_completed": table_model_macs,
            "planning_gate_calls": planning_gate_calls,
            "planning_gate_macs": GATE_DENSE_MACS * planning_gate_calls,
            "declared_backup_calls": backup_calls,
            "declared_scalar_iterations": SCALAR_ITERATIONS_PER_BACKUP * backup_calls,
            "planner_charge_enabled": self.include_planner_charge,
            "external_cost_scope": self.external_cost_scope,
            "complete_physical_cost_established": False,
            "model_backward_cost_measured": False,
            "kernel_walltime_energy_memory_io_cost_measured": False,
            "fee": amount,
        }
