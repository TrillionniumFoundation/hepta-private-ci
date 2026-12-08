"""Pre-dispatch service-credit feasibility with an explicit delivery reserve.

One credit is 1e-4 of the historical fixed service tariff. CPU and wall time
are independently measured and priced in net utility; these credits do not
claim an upper bound on physical execution time. Old v1/v2 contracts are intact.
"""

from dataclasses import dataclass
from types import MappingProxyType


UNIT = 0.0001
ACTIONS = ("shared", "image", "audio", "video", "text", "verify", "stop")
FEES = MappingProxyType({"encode": 10, "control_failure": 0, "shared": 40, "image": 25,
                         "audio": 25, "video": 25, "text": 25,
                         "verify": 30, "stop": 5, "delivery": 50})
DELIVERY_RESERVE = FEES["stop"] + FEES["delivery"]
MINIMUM_BUDGET = FEES["encode"] + DELIVERY_RESERVE


class InfeasibleBudget(ValueError):
    """The requested work cannot preserve the declared service completion path."""


@dataclass(frozen=True)
class ServiceBudget:
    """Immutable credits; only charge() advances the execution phase.

    Affordability does not certify an action's semantic validity, device safety,
    or time bound. The model/runtime must also apply their own legal-action mask.
    """

    initial: int
    spent: int = 0
    phase: str = "unencoded"

    def __post_init__(self):
        if (type(self.initial) is not int or type(self.spent) is not int
                or self.initial < 0 or not 0 <= self.spent <= self.initial
                or self.phase not in {"unencoded", "active", "stopped", "delivered"}):
            raise ValueError("Invalid finite integer service budget")
        if self.phase == "unencoded" and self.spent:
            raise ValueError("Unencoded budget cannot already contain charges")
        minimum = {"unencoded": 0, "active": FEES["encode"],
                   "stopped": FEES["encode"] + FEES["stop"], "delivered": MINIMUM_BUDGET}
        if self.spent < minimum[self.phase]:
            raise ValueError("Phase omits a mandatory preceding service charge")
        if self.phase == "active" and self.remaining < DELIVERY_RESERVE:
            raise InfeasibleBudget("Active state has no affordable STOP/delivery path")
        if self.phase == "stopped" and self.remaining < FEES["delivery"]:
            raise InfeasibleBudget("Stopped state has no delivery reserve")

    @property
    def remaining(self):
        return self.initial - self.spent

    def affordable(self, action):
        if action not in FEES:
            raise ValueError("Unknown service action")
        if action == "encode":
            return self.phase == "unencoded" and self.remaining >= MINIMUM_BUDGET
        if action == "delivery":
            return self.phase == "stopped" and self.remaining >= FEES[action]
        if action == "control_failure":
            return self.phase in {"active", "stopped"}
        if self.phase != "active":
            return False
        reserve = FEES["delivery"] if action == "stop" else DELIVERY_RESERVE
        return self.remaining >= FEES[action] + reserve

    def mask(self):
        """Action-order affordability mask; does not dispatch or sample an action."""
        return tuple(self.affordable(action) for action in ACTIONS)

    def charge(self, action):
        """Reserve and charge before dispatch; failure leaves this object unchanged.

        Dispatch failures still consume the service already admitted. Refunds are
        not inferred from an exception, and unused credits cannot become reward.
        """
        if not self.affordable(action):
            raise InfeasibleBudget(f"Cannot admit {action} in phase {self.phase}")
        phase = {"encode": "active", "stop": "stopped", "delivery": "delivered"}.get(action, self.phase)
        return ServiceBudget(self.initial, self.spent + FEES[action], phase)

    def receipt(self):
        return {"initial_service_credits": self.initial, "spent_service_credits": self.spent,
                "remaining_service_credits": self.remaining, "phase": self.phase,
                "credit_tariff_value": UNIT,
                "physical_time_is_hard_bounded_by_this_account": False}
