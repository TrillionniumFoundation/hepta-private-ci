"""Four new predeclared calls; no prior28 fixture is changed."""
from dataclasses import dataclass
from unsmoothed_head_probability_bridge_v1 import quantize_rows


@dataclass(frozen=True)
class BatchCase:
    name: str
    rows: tuple
    expected_exception: str | None = None
    expected_code: str | None = None
    checkpoint_mode: str = "normal"
    operation_limit: int | None = None


class PlannedBatchStop(TimeoutError):
    """Actual injected final-callback failure, not an observed wall-clock timeout."""


def cases():
    full = ("3ff0000000000000",) * 256
    bad = ("7ff8000000000000", "3ff0000000000000")
    return (
        BatchCase("P29_full_batch64", (full,) * 64),
        BatchCase("R30_second_row_domain", (full, bad), "BridgeError", "WORD_DOMAIN"),
        BatchCase("R31_batch_budget", (full, full), "BridgeBudget", "WORK_LIMIT",
                  "normal", 4398),
        BatchCase("R32_batch_final_callback", (full, full), "PlannedBatchStop", None,
                  "batch_final"),
    )


def invoke(case, *, work, checkpoint):
    if type(case) is not BatchCase:
        raise TypeError("fixed BatchCase required")
    def callback():
        checkpoint()
        if case.checkpoint_mode == "batch_final" and work.get("stage") == "batch_final":
            raise PlannedBatchStop("PREDECLARED_BATCH_FINAL")
    return quantize_rows(case.rows, work=work, checkpoint=callback,
                         operation_limit=case.operation_limit)
