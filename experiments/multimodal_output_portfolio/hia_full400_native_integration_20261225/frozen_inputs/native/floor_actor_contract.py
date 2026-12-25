"""Independent arithmetic oracle and strict host contract for the cap40 actor.

No HIA VM, assembler, native emitter, model, tensor package, RNG, or credential
interface is imported. A quote is not evidence that a physical action ran.
"""
PROFILE = "hepta.hia.floor-actor-cap40.p14-1-1.integer-sentinel.v2"
BUDGETS = (3, 21, 39)
INVALID = (1 << 32) - 1


def exact_int(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{name} must be an exact int in [{lo},{hi}]")
    return value


def encode_input(bucket, horizon, remaining_budget, profile=PROFILE):
    if type(profile) is not str or profile != PROFILE:
        raise ValueError("The immutable floor actor profile differs")
    exact_int(bucket, 0, 15, "bucket")
    exact_int(horizon, 0, 2, "horizon")
    exact_int(remaining_budget, 0, 39, "remaining_budget")
    if remaining_budget not in BUDGETS:
        raise ValueError("The remaining budget has no admitted reserve class")
    if remaining_budget < 3 + 18 * horizon:
        raise ValueError("The complete remaining refinement path and Emit are not reserved")
    reserve_class = BUDGETS.index(remaining_budget) + 1
    return bucket + 16 * horizon + 64 * reserve_class


def decode_input(code):
    exact_int(code, 0, 255, "code")
    bucket = code % 16
    horizon = (code // 16) % 4
    reserve_class = code // 64
    if reserve_class == 0 or horizon > 2:
        raise ValueError("Reserved input code")
    budget = BUDGETS[reserve_class - 1]
    if budget < 3 + 18 * horizon:
        raise ValueError("Insufficient complete path reserve")
    return bucket, horizon, budget


def reference_word(code):
    bucket, horizon, budget = decode_input(code)
    action = 0 if horizon == 0 or bucket < 14 else bucket - 13
    done = int(action == 0)
    next_horizon = 0 if done else horizon - 1
    next_budget = budget - (3 if done else 18)
    return action + 4 * next_horizon + 16 * next_budget + 1024 * done


def consume_word(code, word):
    exact_int(word, 0, 2**32 - 1, "returned u32")
    if word == INVALID:
        raise ValueError("The native kernel rejected this input")
    if word != reference_word(code):
        raise ValueError("The actual return violates the frozen transition contract")
    action = word % 4
    return {
        "action": ("Emit", "A", "B")[action],
        "action_code": action,
        "next_horizon": (word // 4) % 4,
        "remaining_budget": (word // 16) % 64,
        "done": bool(word // 1024),
        "charged_units": 3 if action == 0 else 18,
    }


class BudgetSession:
    """One-request host ledger; this adapter neither samples nor runs a model.

    Exactly one pending quote may be consumed once. It is a qualification
    adapter, not a claimed integration into the neural generation runtime.
    """

    def __init__(self, root_budget=40, profile=PROFILE):
        if (type(root_budget) is not int or root_budget != 40
                or type(profile) is not str or profile != PROFILE):
            raise ValueError("The initial cap40 contract differs")
        self.remaining = 39
        self.horizon = 2
        self.charged = 1
        self.done = False
        self.pending = None
        self.calls = 0

    def issue(self, bucket):
        if self.done or self.pending is not None:
            raise ValueError("Completed request or unconsumed quote")
        self.pending = encode_input(bucket, self.horizon, self.remaining)
        return self.pending

    def consume(self, word):
        if self.done or self.pending is None:
            raise ValueError("No outstanding transition can be consumed")
        transition = consume_word(self.pending, word)
        self.charged += transition["charged_units"]
        self.remaining = transition["remaining_budget"]
        self.horizon = transition["next_horizon"]
        self.done = transition["done"]
        self.calls += 1
        self.pending = None
        if self.charged + self.remaining != 40 or self.calls > 3:
            raise AssertionError("Budget or termination invariant violated")
        return transition


def workload():
    cases = []
    for code in range(256):
        try:
            expected = {"status": "returned", "values": [reference_word(code)]}
        except ValueError:
            expected = {"status": "returned", "values": [INVALID]}
        cases.append({"function": "floor_actor", "arguments": [code], "expected": expected})
    return {
        "schema": "hepta.hia.agent.workload.v1",
        "warmup_iterations": 0,
        "repetitions": 1,
        "cases": cases,
    }
