"""One complete row or at most64 rows with an actually shared counter."""
from .work import Meter, BridgeError
from .row import quantize_row


def quantize_words(words, *, work, checkpoint, operation_limit=None):
    """The caller supplies a shared, persistent, nonmutating deadline callback.

    This function normalizes the exact F64 word masses; it does not certify the
    producer, repair an invalid floor, acquire predictions, or grant execution.
    A first exception is re-raised unchanged. The caller retains its traceback.
    """
    meter = Meter(work, checkpoint, batch=False, operation_limit=operation_limit)
    try:
        result = quantize_row(words, meter, 0)
        meter.return_ready = True
        meter.stage = "return"
        meter.sync()
        return result
    except BaseException as exc:
        meter.fail(exc)
        raise


def quantize_rows(rows, *, work, checkpoint, operation_limit=None):
    """A complete ordered row collection; axis mapping belongs to the caller.

    One private Meter charges all rows, including the failed row. A failure
    returns no partial table. Previously completed rows remain in caller work.
    All model/modality/context rows still require the solver's own full-axis
    admission; this collection alone does not authenticate their mapping.
    """
    meter = Meter(work, checkpoint, batch=True, operation_limit=operation_limit)
    try:
        meter.check("batch_first", row=False)
        if type(rows) is not tuple or not 1 <= len(rows) <= 64:
            raise BridgeError("ROW_COLLECTION")
        results = []
        for index, words in enumerate(rows):
            results.append(quantize_row(words, meter, index))
        meter.check("batch_final", row=False)
        meter.return_ready = True
        meter.stage = "return"
        meter.sync()
        return tuple(results)
    except BaseException as exc:
        meter.fail(exc)
        raise
