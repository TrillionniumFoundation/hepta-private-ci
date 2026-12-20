"""Retain completed prefixes and separate bounded incomplete calls."""

from learning_core import Ledger, prepare_batch
from reg_io import add
from study_data import make_panel


def generate_panel(p, case, role, task, batch, rows, costs, scope, **kwargs):
    add(costs, scope, {"panel_calls_started": 1})
    try:
        value = make_panel(p, case, role, task, batch, rows, **kwargs)
    except Exception:
        add(
            costs,
            scope,
            {"incomplete_panel_calls": 1, "incomplete_labels_upper_bound": rows},
        )
        raise
    add(
        costs,
        scope,
        {"panel_calls_completed": 1, "generated_labels": len(value["labels"])},
    )
    return value


def prepare(episodes, labels, mass, costs):
    ledger = Ledger()
    add(costs, "preprocessing", {"calls_started": 1})
    try:
        value = prepare_batch(episodes, labels, mass, ledger=ledger)
    except Exception:
        add(
            costs,
            "preprocessing",
            {
                "incomplete_calls": 1,
                "incomplete_source_rows_upper_bound": len(episodes),
            },
        )
        raise
    else:
        add(costs, "preprocessing", {"calls_completed": 1})
        return value
    finally:
        add(costs, "preprocessing", ledger.totals())


def absorb_failure(costs, error, scope):
    receipt = getattr(error, "receipt", None)
    if receipt is None:
        return None
    add(costs, scope, receipt["costs"])
    return {
        "receipt": receipt,
        "included_in_enclosing_costs": True,
        "cost_scope": scope,
    }
