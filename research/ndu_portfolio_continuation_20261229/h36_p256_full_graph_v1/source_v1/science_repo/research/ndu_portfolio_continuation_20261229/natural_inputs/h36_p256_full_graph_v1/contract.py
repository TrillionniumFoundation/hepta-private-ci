"""Initial full-graph bounds for one frozen, successful H36 model."""
from dataclasses import dataclass

SCHEMA = "hepta.h36-is-p256-full-graph.v1"
MAX_NODES = 2478
MAX_EDGES = 7844
HORIZON = 36


@dataclass(frozen=True)
class Edge:
    action: str
    child: int
    fee_ticks: int
    fee: object = None


@dataclass(frozen=True)
class Node:
    index: int
    layer: int
    progress: tuple
    terminal_ticks: int
    wait_ticks: int
    edges: tuple
    terminal: object = None
    wait_fee: object = None


@dataclass(frozen=True)
class Tables:
    a_minus: object
    a_plus: object
    q_minus: object
    q_plus: object
    minus: tuple
    plus: tuple


@dataclass(frozen=True)
class Action:
    label: str
    child: object
    fee_ticks: int
    fee: object
    raw_lower: object
    raw_upper: object
    value: object
    child_version: object
    wait_slots: int


@dataclass(frozen=True)
class NodeValue:
    index: int
    value: object
    actions: tuple
    selected: object
    policy_raw: bytes
    policy_version: str


@dataclass(frozen=True)
class FullGraphEvidence:
    snapshot: object
    source_generation: str
    value: object
    current_actions: tuple
    current_policy: object
    graph_policy_digest: str
    originals: tuple
    work_snapshot: dict
    execution_permission: str = "DENY_ALL"
    purpose: str = "OFFLINE_REPLAY_SUPERVISION_ONLY"
    actual_owner_policy_feasibility_proved: bool = False
    natural_calibration_error: object = None
    full_online_net_value: object = None
