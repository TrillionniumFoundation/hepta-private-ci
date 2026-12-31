"""Authored programs, two explicit repair facts, and frozen trajectory generators.

Randomness occurs only in test interleavings, never in source construction or
weights. The task oracle is separate, handwritten state semantics. Test-only
partition/seed/template labels must never be passed to a numerical consumer.
"""
from dataclasses import dataclass
import random

from .symbolic_reference import (EVENT_NAMES, INITIAL_STATE, OPERATIONS,
    OUTPUT_NAMES, STATE_NAMES, TASKS, VARIANT_REPAIRS, event_index)


SOURCE_SCHEMA = "hepta.program-cell.source.v1"
RULE_IDS = tuple(task+"_"+op.lower() for task in TASKS for op in OPERATIONS)
EDIT_RULE_IDS = ("A_cancel", "B_cancel")
PROTECTED_RULE_IDS = tuple(name for name in RULE_IDS if name not in EDIT_RULE_IDS)


def _job_rules(task, repaired):
    p, c, i, d = (task+"_"+name for name in ("pending", "confirmed", "inflight", "done"))
    def rule(op, when, assignments, emits=()):
        return dict(id=task+"_"+op.lower(), event=task+"_"+op,
                    when=when, set=assignments, emit=[task+"_"+name for name in emits])
    cancel = {c: False, i: False, d: False}
    if repaired:
        cancel[p] = False
    return [
        rule("BEGIN", {p: False, i: False}, {p: True, c: False, i: False, d: False}, ("REQUEST",)),
        rule("CONFIRM", {p: True, i: False}, {c: True}),
        rule("SEND", {p: True, c: True, i: False}, {c: False, i: True}, ("EXECUTE",)),
        rule("ACK_OK", {p: True, i: True}, {p: False, c: False, i: False, d: True}, ("COMPLETE",)),
        rule("ACK_FAIL", {p: True, i: True}, {c: False, i: False, d: False}, ("REQUEST",)),
        rule("CANCEL", {p: True}, cancel, ("ABORT",)),
        rule("RESET", {}, {p: False, c: False, i: False, d: False}),
    ]


def source_program(variant="parent"):
    if type(variant) is not str or variant not in VARIANT_REPAIRS:
        raise ValueError("unknown source variant")
    repaired = VARIANT_REPAIRS[variant]
    rules = []
    for task in TASKS:
        rules.extend(_job_rules(task, task in repaired))
    return dict(schema=SOURCE_SCHEMA, state=list(STATE_NAMES), events=list(EVENT_NAMES),
                outputs=list(OUTPUT_NAMES), initial=list(INITIAL_STATE), rules=rules)


@dataclass(frozen=True)
class Feedback:
    name: str
    state: tuple
    event: int
    next_state: tuple
    output: tuple

    def to_dict(self):
        return dict(name=self.name, state=list(self.state), event=self.event,
                    next_state=list(self.next_state), output=list(self.output))


def feedback_rows():
    """Two supplied knowledge facts, not outputs inferred from held-out traces."""
    return (
        Feedback("cancel_A_clears_pending", (1,1,0,0,0,0,0,0), event_index("A_CANCEL"),
                 (0,0,0,0,0,0,0,0), (0,0,0,1,0,0,0,0)),
        Feedback("cancel_B_clears_pending", (0,0,0,0,1,1,0,0), event_index("B_CANCEL"),
                 (0,0,0,0,0,0,0,0), (0,0,0,0,0,0,0,1)),
    )


def negative_feedback_rows():
    """Explicit non-repairable constraints; they are never used to tune a model."""
    a, _ = feedback_rows()
    conflict = Feedback("contradictory_cancel_A", a.state, a.event,
                        (1,0,0,0,0,0,0,0), a.output)
    no_active = Feedback("tick_cannot_create_action", INITIAL_STATE, event_index("TICK"),
                         INITIAL_STATE, (1,0,0,0,0,0,0,0))
    protected = Feedback("protected_ack_must_not_emit_abort", (1,0,1,0,0,0,0,0),
                         event_index("A_ACK_OK"), (0,0,0,1,0,0,0,0), (0,0,0,1,0,0,0,0))
    return dict(conflict=(a, conflict), no_active=(no_active,), protected=(protected,))


def protected_columns(variant="merged"):
    """All columns except the task cancellations that this edit may repair."""
    if variant not in VARIANT_REPAIRS:
        raise ValueError("unknown edit variant")
    allowed = {task+"_cancel" for task in VARIANT_REPAIRS[variant]}
    return tuple(i for i, rule_id in enumerate(RULE_IDS) if rule_id not in allowed)


# Every held-out CANCEL is reached with confirmed=0 in the independent gold
# semantics. Both supplied repair facts instead use confirmed=1.
SCRIPTS = {
    "success_duplicates": ("BEGIN","CONFIRM","SEND","SEND","ACK_OK","ACK_OK","SEND","CONFIRM","SEND"),
    "retry_requires_reconfirm": ("BEGIN","CONFIRM","SEND","ACK_FAIL","SEND","CONFIRM","SEND","ACK_OK"),
    "unconfirmed_send": ("BEGIN","SEND","SEND","CONFIRM","SEND","ACK_OK"),
    "reset_inflight": ("BEGIN","CONFIRM","SEND","RESET","ACK_OK","SEND"),
    "cancel_before_confirm": ("BEGIN","CANCEL","CONFIRM","SEND","ACK_OK"),
    "cancel_inflight": ("BEGIN","CONFIRM","SEND","CANCEL","ACK_OK","CONFIRM","SEND","ACK_OK"),
    "cancel_after_retry": ("BEGIN","CONFIRM","SEND","ACK_FAIL","CANCEL","CONFIRM","SEND","ACK_OK"),
}
PROTECTED_SCRIPTS = ("success_duplicates", "retry_requires_reconfirm", "unconfirmed_send", "reset_inflight")
CANCEL_SCRIPTS = ("cancel_before_confirm", "cancel_inflight", "cancel_after_retry")


@dataclass(frozen=True)
class Scenario:
    name: str
    events: tuple
    partition: str
    category: str
    group: str
    seed: object = None
    templates: tuple = ()
    cycles: int = 0

    def to_dict(self):
        return dict(name=self.name, events=list(self.events), event_names=[EVENT_NAMES[e] for e in self.events],
                    partition=self.partition, category=self.category, group=self.group,
                    seed=self.seed, templates=list(self.templates), cycles=self.cycles)


def _script(task, name):
    return [event_index(task+"_"+op) for op in SCRIPTS[name]]


def _interleave(left, right, rng):
    """Preserve each task's causal event order, varying cross-task order."""
    indexes = [0, 0]
    streams = (left, right)
    result = []
    while indexes[0] < len(left) or indexes[1] < len(right):
        available = [j for j in (0, 1) if indexes[j] < len(streams[j])]
        selected = available[rng.randrange(len(available))]
        result.append(streams[selected][indexes[selected]])
        indexes[selected] += 1
        if sum(indexes) % 4 == 0:
            result.append(event_index("TICK"))
    return tuple(result)


def swap_tasks(events):
    return tuple((event+7 if event < 7 else event-7) if event < 14 else event for event in events)


def development_scenarios():
    result = []
    for task in TASKS:
        for name, ops in (("success", ("BEGIN","CONFIRM","SEND","ACK_OK")),
                          ("known_cancel", ("BEGIN","CONFIRM","CANCEL"))):
            result.append(Scenario("development_"+task+"_"+name,
                tuple(event_index(task+"_"+op) for op in ops), "development", name,
                "development_"+task+"_"+name, templates=(name,)))
    return tuple(result)


def heldout_scenarios():
    """64 traces in 32 shared-seed mirror groups; not 64 independent trials."""
    result = []
    categories = ("repair_a", "repair_b", "both_repairs", "protected")
    for seed in range(32):
        rng = random.Random(271828+seed)
        category = categories[seed % 4]
        affected = {"A"} if category == "repair_a" else {"B"} if category == "repair_b" else set(TASKS) if category == "both_repairs" else set()
        streams, labels = [], []
        for task in TASKS:
            names = []
            if task in affected:
                names.append(CANCEL_SCRIPTS[rng.randrange(len(CANCEL_SCRIPTS))])
            else:
                names.append(PROTECTED_SCRIPTS[rng.randrange(len(PROTECTED_SCRIPTS))])
            names.append(PROTECTED_SCRIPTS[rng.randrange(len(PROTECTED_SCRIPTS))])
            stream = []
            for name in names:
                stream.append(event_index(task+"_RESET"))
                stream.extend(_script(task, name))
                labels.append(task+":"+name)
            streams.append(stream)
        events = _interleave(streams[0], streams[1], rng)
        group = "heldout_seed_"+str(seed)
        result.append(Scenario(group+"_direct", events, "heldout_composition", category, group,
                               seed=seed, templates=tuple(labels)))
        mirrored_category = {"repair_a":"repair_b", "repair_b":"repair_a"}.get(category, category)
        mirrored_labels = tuple(("B" if x[0] == "A" else "A")+x[1:] for x in labels)
        result.append(Scenario(group+"_mirror", swap_tasks(events), "heldout_composition", mirrored_category,
                               group, seed=seed, templates=mirrored_labels))
    return tuple(result)


def long_scenarios():
    """Sixteen fixed long-loop controls; no per-cycle hidden-state erasure."""
    result = []
    for category_number, category in enumerate(("protected", "repair_a", "repair_b", "both_repairs")):
        for cycles in (1, 4, 16, 64):
            name_a = "cancel_inflight" if category in ("repair_a", "both_repairs") else "retry_requires_reconfirm"
            name_b = "cancel_after_retry" if category in ("repair_b", "both_repairs") else "success_duplicates"
            events = _interleave(_script("A", name_a)*cycles, _script("B", name_b)*cycles,
                                 random.Random(314159+100*category_number+cycles))
            result.append(Scenario("long_"+category+"_"+str(cycles), events, "long_loop", category,
                "long_"+category, templates=("A:"+name_a,"B:"+name_b), cycles=cycles))
    return tuple(result)


def all_scenarios():
    return development_scenarios()+heldout_scenarios()+long_scenarios()


def priority_probe_source():
    """A separate overlapping-guard fixture; it is not part of the task panel."""
    return dict(schema=SOURCE_SCHEMA, state=["flag"], events=["E"], outputs=["FIRST","SECOND"],
        initial=[0], rules=[
            dict(id="specific", event="E", when={"flag":True}, set={}, emit=["FIRST"]),
            dict(id="fallback", event="E", when={}, set={"flag":True}, emit=["SECOND"]),
        ])
