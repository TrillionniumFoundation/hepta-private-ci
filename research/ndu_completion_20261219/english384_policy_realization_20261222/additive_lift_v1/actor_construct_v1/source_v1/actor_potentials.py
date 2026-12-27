"""Fixed deterministic additive multiclass margin-perceptron; no model lookup."""
from english_pair_math import need

PASSES = 4096
UPDATES = 100000


def scores(tables, ids):
    return [tables[0][ids[0]][a] + tables[1][ids[1]][a]
            + tables[2][ids[2]][a] for a in range(4)]


def construct(rows, tick, journal, out):
    need(len(rows) == 240 and not out, "fresh fixed construction")
    tables = [[[0] * 4 for _ in range(n)] for n in (48, 48, 5)]
    out.update(complete=False, converged=False, passes=[], tables=tables,
               updates=0, row_visits=0, score_additions=0, parameter_increments=0,
               final_validation_rows=0, stop_reason=None)
    stopped = False
    for epoch in range(PASSES):
        start_updates = out["updates"]
        completed = 0
        for index, row in enumerate(rows):
            tick()
            out["row_visits"] += 1
            values = scores(tables, row["ids"])
            out["score_additions"] += 8
            target = row["target"]
            legal = [a for a in range(4) if row["legal"][a] and a != target]
            need(legal, "a legal competitor exists")
            competitor = min(legal, key=lambda a: (-values[a], a))
            if values[target] - values[competitor] < 1:
                if out["updates"] == UPDATES:
                    out["stop_reason"] = "update_limit"
                    stopped = True
                    break
                record = [epoch, index, target, competitor,
                          values[target], values[competitor]]
                # Intent is written before changing parameters and fsynced every 256.
                # A crash can leave an unapplied/unfsynced tail; returned counts commit.
                journal(record)
                for table, identity in zip(tables, row["ids"]):
                    table[identity][target] += 1
                    table[identity][competitor] -= 1
                out["updates"] += 1
                out["parameter_increments"] += 6
            completed += 1
        out["passes"].append({"pass": epoch, "completed_rows": completed,
                              "updates": out["updates"] - start_updates})
        if stopped:
            break
        if out["updates"] == start_updates:
            out["stop_reason"] = "zero_update_full_pass"
            break
    else:
        out["stop_reason"] = "pass_limit"
    margins = []
    for row in rows:
        tick()
        values = scores(tables, row["ids"])
        out["score_additions"] += 8
        target = row["target"]
        margin = values[target] - max(values[a] for a in range(4)
                                     if row["legal"][a] and a != target)
        margins.append(margin)
        out["final_validation_rows"] += 1
    out["final_margins"] = margins
    out["final_margin_gate"] = min(margins) >= 1
    out["converged"] = out["final_margin_gate"] and out["stop_reason"] == "zero_update_full_pass"
    out["complete"] = True
    need(out["row_visits"] <= PASSES * 240 and out["updates"] <= UPDATES,
         "fixed training arithmetic budget")
    return tables
