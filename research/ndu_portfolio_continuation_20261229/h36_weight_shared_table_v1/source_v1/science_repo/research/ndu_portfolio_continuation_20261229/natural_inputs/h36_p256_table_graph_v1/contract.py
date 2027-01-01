"""Private fixed-table data and the explicit offline result."""
from dataclasses import dataclass

PUBLIC_N = 32
MAX_H1_CALLS = 33
MAX_QUERIES = 45848
PAIR_BYTES = 66
QUERY_BYTES = 3 * 1024 * 1024
MAX_INDEX_BYTES = 65536


@dataclass(frozen=True)
class Grid:
    n: int
    shift: int
    step: int
    lower: tuple
    upper: tuple
    error: int
    eta: int
    max_jump: int
    raw: bytes
    digest: str
    calls_digest: str


@dataclass(frozen=True)
class TableGraphEvidence:
    snapshot: object
    source_generation: str
    table_digest: str
    grid_n: int
    value: object
    current_actions: tuple
    current_policy: object
    graph_policy_digest: str
    originals: tuple
    work_snapshot: dict
    execution_permission: str = "DENY_ALL"
    purpose: str = "OFFLINE_REPLAY_SUPERVISION_ONLY"
    actual_owner_policy_feasibility_proved: bool = False
    true_policy_regret: object = None
    natural_calibration_error: object = None
    full_online_net_value: object = None
