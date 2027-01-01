"""Independent task semantics, expressed as ordinary state-machine branches.

This module does not import the compiler, numerical consumer, source rules, or
weight artifacts. Names are the shared interface, not a table of transitions.
The parent intentionally retains pending after cancellation; repaired variants
change that one assignment for the specified task. All other semantics agree.
"""
from dataclasses import dataclass


TASKS = ("A", "B")
FIELDS = ("pending", "confirmed", "inflight", "done")
OPERATIONS = ("BEGIN", "CONFIRM", "SEND", "ACK_OK", "ACK_FAIL", "CANCEL", "RESET")
OUTPUT_KINDS = ("REQUEST", "EXECUTE", "COMPLETE", "ABORT")
STATE_NAMES = tuple(task+"_"+field for task in TASKS for field in FIELDS)
EVENT_NAMES = tuple(task+"_"+operation for task in TASKS for operation in OPERATIONS)+("TICK",)
OUTPUT_NAMES = tuple(task+"_"+kind for task in TASKS for kind in OUTPUT_KINDS)
INITIAL_STATE = (0,)*8
VARIANT_REPAIRS = {"parent": (), "child_a": ("A",), "child_b": ("B",), "merged": TASKS}


@dataclass(frozen=True)
class ReferenceStep:
    state: tuple
    output: tuple
    rule_id: object
    rule_index: object


def validate_state(state):
    if not isinstance(state, (tuple, list)) or len(state) != 8:
        raise ValueError("reference requires eight binary state coordinates")
    if any(type(bit) is not int or bit not in (0, 1) for bit in state):
        raise ValueError("reference state must contain integers zero or one")
    return tuple(state)


def event_index(name):
    if type(name) is not str or name not in EVENT_NAMES:
        raise ValueError("unknown task event")
    return EVENT_NAMES.index(name)


def step_reference(state, event, *, variant="merged"):
    """Total transition on the 256 binary states and 15 declared events.

Unreachable-looking binary states are deliberately not silently repaired. The
same explicit guards determine their transitions, allowing complete domain
comparison. No event/label/variant is inferred from a numerical model output.
"""
    state = validate_state(state)
    if type(event) is not int or not 0 <= event < 15:
        raise ValueError("reference event outside finite interface")
    if type(variant) is not str or variant not in VARIANT_REPAIRS:
        raise ValueError("unknown reference variant")
    if event == 14:
        return ReferenceStep(state, (0,)*8, None, None)
    task_number, operation_number = divmod(event, 7)
    task = TASKS[task_number]
    operation = OPERATIONS[operation_number]
    offset = 4*task_number
    pending, confirmed, inflight, done = state[offset:offset+4]
    result, output = list(state), [0]*8
    matched = False
    if operation == "BEGIN" and not pending and not inflight:
        result[offset:offset+4] = [1, 0, 0, 0]
        output[offset] = 1
        matched = True
    elif operation == "CONFIRM" and pending and not inflight:
        result[offset+1] = 1
        matched = True
    elif operation == "SEND" and pending and confirmed and not inflight:
        result[offset+1], result[offset+2] = 0, 1
        output[offset+1] = 1
        matched = True
    elif operation == "ACK_OK" and pending and inflight:
        result[offset:offset+4] = [0, 0, 0, 1]
        output[offset+2] = 1
        matched = True
    elif operation == "ACK_FAIL" and pending and inflight:
        result[offset+1:offset+4] = [0, 0, 0]
        output[offset] = 1
        matched = True
    elif operation == "CANCEL" and pending:
        if task in VARIANT_REPAIRS[variant]:
            result[offset] = 0
        result[offset+1:offset+4] = [0, 0, 0]
        output[offset+3] = 1
        matched = True
    elif operation == "RESET":
        result[offset:offset+4] = [0, 0, 0, 0]
        matched = True
    rule_id = task+"_"+operation.lower() if matched else None
    rule_index = event if matched else None
    return ReferenceStep(tuple(result), tuple(output), rule_id, rule_index)


def run_reference(events, *, variant="merged", initial=None):
    state = INITIAL_STATE if initial is None else validate_state(initial)
    receipts = []
    for event in events:
        receipt = step_reference(state, event, variant=variant)
        receipts.append(receipt)
        state = receipt.state
    return tuple(receipts)


def observable_trace(receipts):
    """Keep both next state and emitted action; terminal-only scoring is weaker."""
    return tuple((receipt.state, receipt.output) for receipt in receipts)
