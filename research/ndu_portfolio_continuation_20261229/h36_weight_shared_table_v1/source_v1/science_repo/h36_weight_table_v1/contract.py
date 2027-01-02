"""One privately constructed table for a declared, unauthenticated family."""
from dataclasses import dataclass
from finite_census_interval_v2 import interval_fixed as f
from h36_weight_terminal_v1.common import need, digest
from h36_weight_terminal_v1.contract import require_family
from h36_weight_terminal_v1.topology import check_profile
from h36_p256_table_graph_v1.contract import Grid

VERSION = "hepta.h36-weight-shared-table.v1"
TERMINAL_PACKET = "2e54921a7a4b09a851fb4337feb500dee98d1261"
TERMINAL_GENERATION = "f04ab03db297ebb83ae5eff4c384895d00f7f0c1f811204510c8b220ae30131c"
TABLE_PACKET = "d8ed70a6093fe2e5bbcd1fc6ef8e04f916e675af"
TABLE_GENERATION = "849d9e9691fed064e058b58eb83137d70aecf73ec468c4c51a9a1b73f25e3cf6"
INTENT = "shared_table.intent.json"
PUBLIC_N = 32
_TOKEN = object()


@dataclass(frozen=True, init=False)
class SharedTableSession:
    family: object
    work: object
    work_binding: tuple
    grid: Grid
    raw: bytes
    digest: str
    intent_digest: str
    fee_raw: bytes
    fee_digest: str
    profile: tuple
    construction_delta: tuple
    _token: object

    def __init__(self, *args, **kwargs):
        raise TypeError("use prepare_shared_table; no supplied Grid or owner authority")


def profile():
    check_profile()
    return (tuple(sorted(f.PROFILE_WORDS.items())), f.BITS,
            f.RHO.lo, f.RHO.hi, f.LAMBDA.lo, f.LAMBDA.hi,
            f.RATE.lo, f.RATE.hi, f.M.lo, f.M.hi)


def _issue_session(**fields):
    out = object.__new__(SharedTableSession)
    for key, value in fields.items():
        object.__setattr__(out, key, value)
    object.__setattr__(out, "_token", _TOKEN)
    return out


def require_session(value, work, expected=None):
    need(type(value) is SharedTableSession and value._token is _TOKEN,
         "LOCAL_SHARED_TABLE_SESSION")
    require_family(value.family, work)
    need(value.work is work and value.work_binding == value.family.work_binding,
         "SAME_SESSION_WORK")
    need(type(value.grid) is Grid and value.grid.n == PUBLIC_N
         and value.profile == profile(), "UNCHANGED_SHARED_TABLE_PROFILE")
    rows = [r for r in value.family.journal.rows if r["name"] == INTENT]
    need(len(rows) == 1 and rows[0]["sha256"] == value.intent_digest,
         "RETAINED_UNIQUE_TABLE_INTENT")
    if expected is not None:
        digest(expected)
        need(value.digest == expected, "EXPECTED_SHARED_TABLE_SESSION")
