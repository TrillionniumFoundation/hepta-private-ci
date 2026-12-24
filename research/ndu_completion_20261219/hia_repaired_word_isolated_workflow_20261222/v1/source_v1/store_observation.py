"""Read the new closed local journal; never mutate a request, slot or budget."""
from pathlib import Path
import json
import sqlite3

from entry_common import need


def observe(root, previous, command_count, deadline):
    from byte_inputs import file_identity
    path = Path(root) / "state.sqlite3"
    for suffix in ("-wal", "-journal"):
        sidecar = Path(str(path) + suffix)
        need(not sidecar.exists() or sidecar.stat().st_size == 0,
             "closed_checkpointed_journal_required")
    before = file_identity(path, deadline)
    connection = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        costs = [dict(row) for row in connection.execute(
            "SELECT * FROM costs ORDER BY sequence LIMIT 10001")]
        requests = [dict(row) for row in connection.execute(
            "SELECT * FROM requests ORDER BY started_ns,key LIMIT 10001")]
        budgets = [dict(row) for row in connection.execute(
            "SELECT * FROM execution_budgets ORDER BY context_id LIMIT 10001")]
        counts = {table: connection.execute("SELECT count(*) FROM " + table).fetchone()[0]
                  for table in ("contexts", "slots", "versions", "leases", "artifacts")}
    finally:
        connection.close()
    need(file_identity(path, deadline) == before, "closed_journal_bytes_unchanged")
    need(len(costs) == command_count - 1 and len(costs) <= 10000, "all_tool_cost_rows")
    need(len(requests) == 36 and all(row["state"] == "completed" for row in requests),
         "all_new_requests_terminal")
    need(counts["contexts"] == 5 and counts["slots"] == counts["versions"] == counts["leases"] == 0,
         "no_slot_or_lease_effect")
    indexed = {row["context_id"]: row for row in budgets}
    need(len(indexed) == len(budgets) == 5 and all(row["owner"] is None for row in budgets),
         "five_closed_context_budgets")
    negative_ids = []
    for name in ("negative_u64", "above_u64_max", "floating_number", "boolean_as_integer"):
        identifier = previous[name + ".context"]["result"]["context"]["id"]
        need(indexed[identifier]["used_native_ns"] == "0", "negative_before_native_budget")
        negative_ids.append(identifier)
    for row in costs:
        row["details"] = json.loads(row["details"])
    for row in requests:
        row["response"] = json.loads(row["response"])
    return {"schema": "ndu.hia.closed-isolated-journal-observation.v1",
            "journal": before, "costs": costs, "requests": requests, "budgets": budgets,
            "counts": counts, "negative_context_ids": negative_ids,
            "interpretation": "zero negative native budget plus exact pinned admission code; not a generic process-execution monitor",
            "full_search_cost_complete": False, "net_optimization_benefit_proved": False}
