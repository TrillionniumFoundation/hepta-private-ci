"""Fixed empirical public-history tree; no policy max or law authentication."""
from dataclasses import asdict, dataclass
import math

import torch

from .evidence import digest

MAX_ROWS = 16
MAX_DEPTH = 16
MAX_NODES = 128
MAX_MEMBERSHIPS = 1024
KINDS = frozenset(("public_signal", "still", "done"))


@dataclass(frozen=True)
class PublicEvent:
    tick: int
    kind: str
    token: str
    ordinal: int = 0
    visibility: str = "public"


@dataclass(frozen=True)
class Sample:
    sample_id: str
    group_id: str
    target: int
    events: tuple[PublicEvent, ...]
    split: str = "fixture"


@dataclass(frozen=True)
class FrozenTraceContract:
    samples: tuple[Sample, ...]
    split: str = "fixture"
    initial_clock: int = 0
    log_growth_rate: float = 1 / 16
    terminal_total_fee: float = 0.0
    law_depends_on_parameters: bool = False
    fee_depends_on_parameters: bool = False
    clock_depends_on_parameters: bool = False
    direct_parameter_term: float = 0.0
    fixed_policy: bool = True


@dataclass(frozen=True)
class Node:
    clock: int
    public_prefix: tuple
    members: tuple[int, ...]
    children: tuple[int, ...]


@dataclass(frozen=True)
class Plan:
    nodes: tuple[Node, ...]
    contract_digest: str
    rows: int
    memberships: int
    log_growth_rate: float
    terminal_total_fee: float


def _text(value):
    return (type(value) is str and 0 < len(value) <= 64
            and value.isascii() and value.isprintable())


def _scalar(value):
    return type(value) in (float, int) and math.isfinite(value)


def build_plan(contract, observe=None):
    """Targets/row/group IDs never enter a public key.

    Public visibility is a declaration, not a host disclosure attestation.
    Original ordered events, including zero-tick events, must be complete.
    """
    if type(contract) is not FrozenTraceContract:
        raise ValueError("contract_type")
    if (contract.law_depends_on_parameters is not False
            or contract.fee_depends_on_parameters is not False
            or contract.clock_depends_on_parameters is not False
            or contract.fixed_policy is not True
            or not _scalar(contract.direct_parameter_term)
            or contract.direct_parameter_term != 0):
        raise ValueError("unsupported_parameter_dependency")
    if (type(contract.samples) is not tuple
            or not 1 <= len(contract.samples) <= MAX_ROWS
            or not _text(contract.split)
            or type(contract.initial_clock) is not int
            or not 0 <= contract.initial_clock <= 16
            or not _scalar(contract.log_growth_rate)
            or not 0 <= contract.log_growth_rate <= math.log(2)
            or not _scalar(contract.terminal_total_fee)
            or not 0 <= contract.terminal_total_fee <= 3.5):
        raise ValueError("contract_bounds")
    ids = set()
    for sample in contract.samples:
        if (type(sample) is not Sample or not _text(sample.sample_id)
                or not _text(sample.group_id) or sample.sample_id in ids
                or sample.split != contract.split
                or type(sample.target) is not int or not 0 <= sample.target < 6
                or type(sample.events) is not tuple
                or not 1 <= len(sample.events) <= MAX_DEPTH):
            raise ValueError("sample_binding")
        ids.add(sample.sample_id)
        previous = contract.initial_clock
        for offset, event in enumerate(sample.events):
            if (type(event) is not PublicEvent or event.visibility != "public"
                    or event.kind not in KINDS or not _text(event.token)
                    or type(event.tick) is not int
                    or not previous <= event.tick <= 16
                    or type(event.ordinal) is not int or event.ordinal != offset):
                raise ValueError("public_event_structure")
            if (event.kind == "done") != (offset == len(sample.events) - 1):
                raise ValueError("complete_trace_required")
            previous = event.tick

    nodes = []
    memberships = 0

    def visit(members, depth, prefix, clock):
        nonlocal memberships
        if len(nodes) >= MAX_NODES:
            raise ValueError("node_cap")
        memberships += len(members)
        if memberships > MAX_MEMBERSHIPS:
            raise ValueError("membership_cap")
        index = len(nodes)
        nodes.append(None)
        ended = [depth == len(contract.samples[i].events) for i in members]
        children = []
        if not all(ended):
            if any(ended):
                raise ValueError("public_prefix_terminal_ambiguity")
            events = [contract.samples[i].events[depth] for i in members]
            if len({(event.tick, event.ordinal) for event in events}) != 1:
                raise ValueError("noncommon_next_instant")
            groups = {}
            for i, event in zip(members, events):
                key = (event.tick, event.ordinal, event.kind, event.token)
                groups.setdefault(key, []).append(i)
            for key, rows in sorted(groups.items()):
                children.append(visit(tuple(rows), depth + 1,
                                      prefix + (key,), key[0]))
        node = Node(clock, prefix, members, tuple(children))
        nodes[index] = node
        if observe is not None:
            observe(index, node)
        return index

    visit(tuple(range(len(contract.samples))), 0, (), contract.initial_clock)
    return Plan(tuple(nodes), digest(asdict(contract)), len(contract.samples),
                memberships, float(contract.log_growth_rate),
                float(contract.terminal_total_fee))


def phi(value, growth):
    if growth == 1:
        return value
    return 4 * growth * value / (4 - (growth - 1) * value)


def value_tree(plan, terminal_values, observe=None, begin=None):
    """Every row occurs once at a leaf. Integer membership counts precede flow."""
    if (terminal_values.shape != (plan.rows,)
            or terminal_values.device.type != "cpu"
            or terminal_values.dtype not in (torch.float32, torch.float64)
            or not bool(torch.isfinite(terminal_values).all())
            or bool((terminal_values < -4).any())
            or bool((terminal_values > 0).any())):
        raise ValueError("terminal_domain")
    values = [None] * len(plan.nodes)
    for index in range(len(plan.nodes) - 1, -1, -1):
        if begin is not None:
            begin(index)
        node = plan.nodes[index]
        growth = 1.0
        if node.children:
            duration = plan.nodes[node.children[0]].clock - node.clock
            if any(plan.nodes[c].clock - node.clock != duration
                   for c in node.children):
                raise ValueError("corrupted_common_instant")
            weighted = [values[c] * len(plan.nodes[c].members)
                        for c in node.children]
            mean = torch.stack(weighted).sum() / len(node.members)
            growth = math.exp(plan.log_growth_rate * duration)
            value = phi(mean, growth)
        else:
            indices = torch.tensor(node.members, dtype=torch.long)
            value = terminal_values.index_select(0, indices).mean()
        values[index] = value
        if observe is not None:
            observe(index, node, value, growth)
        if not bool(torch.isfinite(value)):
            raise ArithmeticError("nonfinite_node")
    return values[0], tuple(values)


def quarter_brier_terminal(logits, targets, fee):
    probabilities = logits.softmax(dim=-1)
    labels = torch.nn.functional.one_hot(targets, num_classes=6).to(logits.dtype)
    loss = (probabilities - labels).square().sum(dim=-1) / 4
    # This is the only fee subtraction in the objective implementation.
    return -loss - fee
