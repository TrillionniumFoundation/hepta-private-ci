"""The remaining three cases have their own before-call aggregate work cap."""
from threading import Lock

from .live_continue_binding import CASE_IDS
from ..records import require


class ContinuationWork:
    def __init__(self):
        self._lock = Lock()
        self._counts = dict(rust_entries=0, host_entries=0)

    def enter(self, kind):
        cap = {"rust_entries":6, "host_entries":5}[kind]
        with self._lock:
            require(self._counts[kind] < cap, "continuation_before_call_cap:"+kind)
            self._counts[kind] += 1

    def snapshot(self):
        with self._lock:
            return dict(self._counts)


def check_continuation(rows, global_work):
    require(tuple(row["case"] for row in rows) == CASE_IDS
            and all(row["passed"] and row["actual"] is not None for row in rows),
            "continuation_exact_remaining_case_set")
    expected = dict(rust_children=6, actual_raw_predictions=6,
        actual_host_pair_requests=5, actual_host_pair_returns=5,
        transition_publications=2, cold_initializations=3,
        closure_publications=0, total_publications=5,
        actual_risk_snapshot_returns=15, fixture_postreturn_checks=6,
        source_implied_internal_artifact_decodes=12)
    result = {key:sum(row["actual"][key] for row in rows) for key in expected}
    require(result == expected and global_work == dict(rust_entries=6, host_entries=5),
            "continuation_exact_registered_actual_work")
    for field in ("requests", "returns"):
        total = sum(value[field] for row in rows for value in row["actual"]["methods"].values())
        require(total == 18, "continuation_actual_API_"+field)
        result["outer_API_"+field] = total
    result.update(head_edit_bound_calls=0, ordinary_execute_calls=0, hia_calls=0,
        new_ledger_creates=0, new_statistical_reservations=0,
        training_updates=0, fixed_point_iterations=0, L01_replays=0, G01_replays=0)
    return result
